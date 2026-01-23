//! Sidecar management for the bundled Python server.
//!
//! This module handles spawning, health checking, and graceful shutdown
//! of the bundled Python server when running in production mode.
//!
//! In development mode (no sidecar binaries), the app expects the server
//! to be started manually with `uv run python main.py`.

use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::Duration;
use tauri::async_runtime::JoinHandle;
use tauri::path::BaseDirectory;
use tauri::AppHandle;
use tauri::Manager;
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;
use tokio::sync::Mutex;

/// Default port for the sidecar server
const DEFAULT_PORT: u16 = 8765;

/// Maximum time to wait for server to become healthy (in seconds)
const HEALTH_CHECK_TIMEOUT_SECS: u64 = 60;

/// Interval between health check attempts (in milliseconds)
const HEALTH_CHECK_INTERVAL_MS: u64 = 500;

/// Time to wait for graceful shutdown before force kill (in seconds)
const SHUTDOWN_TIMEOUT_SECS: u64 = 5;

/// Get the target triple for the current platform
fn get_target_triple() -> &'static str {
    #[cfg(all(target_arch = "aarch64", target_os = "macos"))]
    {
        "aarch64-apple-darwin"
    }
    #[cfg(all(target_arch = "x86_64", target_os = "macos"))]
    {
        "x86_64-apple-darwin"
    }
    #[cfg(all(target_arch = "x86_64", target_os = "linux"))]
    {
        "x86_64-unknown-linux-gnu"
    }
    #[cfg(all(target_arch = "x86_64", target_os = "windows"))]
    {
        "x86_64-pc-windows-msvc"
    }
}

/// Get the executable name for the current platform
fn get_executable_name() -> String {
    let target = get_target_triple();
    #[cfg(target_os = "windows")]
    {
        format!("tambourine-server-{}.exe", target)
    }
    #[cfg(not(target_os = "windows"))]
    {
        format!("tambourine-server-{}", target)
    }
}

/// Manages the Python server sidecar lifecycle.
///
/// Handles:
/// - Spawning the sidecar process with environment variables
/// - Monitoring stdout/stderr for logging and health detection
/// - HTTP health check polling
/// - Graceful shutdown via stdin command
/// - Force kill as fallback
pub struct SidecarManager {
    /// Handle to the spawned sidecar process
    child: Mutex<Option<CommandChild>>,
    /// Handle to the stdout/stderr monitoring task
    monitor_handle: Mutex<Option<JoinHandle<()>>>,
    /// Flag indicating if server is healthy and ready for connections
    is_healthy: AtomicBool,
    /// Port the server is running on
    port: u16,
}

impl SidecarManager {
    /// Create a new sidecar manager.
    ///
    /// # Arguments
    /// * `port` - Port for the server to listen on. Defaults to 8765.
    pub fn new(port: Option<u16>) -> Self {
        Self {
            child: Mutex::new(None),
            monitor_handle: Mutex::new(None),
            is_healthy: AtomicBool::new(false),
            port: port.unwrap_or(DEFAULT_PORT),
        }
    }

    /// Check if the server is currently healthy and ready for connections.
    pub fn is_healthy(&self) -> bool {
        self.is_healthy.load(Ordering::SeqCst)
    }

    /// Get the server URL for client connections.
    pub fn server_url(&self) -> String {
        format!("http://127.0.0.1:{}", self.port)
    }

    /// Spawn the sidecar server process.
    ///
    /// # Arguments
    /// * `app` - Tauri app handle for accessing the shell plugin
    /// * `env_vars` - Environment variables to pass to the server (API keys, etc.)
    ///
    /// # Returns
    /// * `Ok(())` if spawned successfully
    /// * `Err(String)` with error message if spawn failed
    pub async fn spawn(
        &self,
        app: &AppHandle,
        env_vars: Vec<(String, String)>,
    ) -> Result<(), String> {
        let mut child_guard = self.child.lock().await;

        if child_guard.is_some() {
            return Err("Sidecar already running".to_string());
        }

        // Resolve path to sidecar executable in resources
        let sidecar_path = get_sidecar_path(app)?;

        log::info!("Sidecar path: {:?}", sidecar_path);

        // Build command using the shell plugin with absolute path
        let mut command = app
            .shell()
            .command(&sidecar_path)
            .args(["--port", &self.port.to_string(), "--sidecar"])
            // Set working directory to the sidecar folder so it can find _internal
            .current_dir(
                sidecar_path
                    .parent()
                    .ok_or("Failed to get sidecar parent directory")?,
            );

        // Add environment variables (API keys, AWS credentials, etc.)
        log::info!(
            "Passing {} env vars to sidecar: {:?}",
            env_vars.len(),
            env_vars.iter().map(|(k, _)| k.as_str()).collect::<Vec<_>>()
        );
        for (key, value) in env_vars {
            command = command.env(&key, &value);
        }

        log::info!("Spawning sidecar on port {}...", self.port);

        // Spawn the process
        let (mut rx, child) = command
            .spawn()
            .map_err(|e| format!("Failed to spawn sidecar: {}", e))?;

        *child_guard = Some(child);
        drop(child_guard);

        // Start monitoring stdout/stderr in background
        // The monitor task will set this when it detects "Server Ready" message
        let monitor_is_healthy = Arc::new(AtomicBool::new(false));
        let monitor_is_healthy_clone = monitor_is_healthy.clone();

        let monitor_handle = tauri::async_runtime::spawn(async move {
            while let Some(event) = rx.recv().await {
                match event {
                    CommandEvent::Stdout(line) => {
                        let text = String::from_utf8_lossy(&line);
                        let trimmed = text.trim();
                        if !trimmed.is_empty() {
                            log::debug!("[sidecar] {}", trimmed);

                            // Detect server ready message from loguru output
                            if trimmed.contains("Tambourine Server Ready") {
                                log::info!("Sidecar server reported ready");
                                monitor_is_healthy_clone.store(true, Ordering::SeqCst);
                            }
                        }
                    }
                    CommandEvent::Stderr(line) => {
                        let text = String::from_utf8_lossy(&line);
                        let trimmed = text.trim();
                        if !trimmed.is_empty() {
                            log::warn!("[sidecar stderr] {}", trimmed);
                        }
                    }
                    CommandEvent::Error(err) => {
                        log::error!("[sidecar error] {}", err);
                        monitor_is_healthy_clone.store(false, Ordering::SeqCst);
                    }
                    CommandEvent::Terminated(status) => {
                        log::info!("[sidecar] Process terminated with status: {:?}", status);
                        monitor_is_healthy_clone.store(false, Ordering::SeqCst);
                        break;
                    }
                    _ => {}
                }
            }
        });

        let mut monitor_guard = self.monitor_handle.lock().await;
        *monitor_guard = Some(monitor_handle);

        log::info!("Sidecar process spawned successfully");
        Ok(())
    }

    /// Wait for server to become healthy via HTTP health check.
    ///
    /// Polls the /health endpoint until it returns 200 OK or timeout.
    ///
    /// # Returns
    /// * `Ok(())` if server became healthy
    /// * `Err(String)` if timeout exceeded
    pub async fn wait_for_healthy(&self) -> Result<(), String> {
        let url = format!("{}/health", self.server_url());

        log::info!("Waiting for sidecar health check at {}...", url);

        let client = reqwest::Client::builder()
            .timeout(Duration::from_secs(2))
            .build()
            .map_err(|e| format!("Failed to create HTTP client: {}", e))?;

        let start = std::time::Instant::now();
        let timeout = Duration::from_secs(HEALTH_CHECK_TIMEOUT_SECS);

        while start.elapsed() < timeout {
            match client.get(&url).send().await {
                Ok(response) if response.status().is_success() => {
                    self.is_healthy.store(true, Ordering::SeqCst);
                    log::info!(
                        "Sidecar server is healthy (took {:.1}s)",
                        start.elapsed().as_secs_f32()
                    );
                    return Ok(());
                }
                Ok(response) => {
                    log::debug!("Health check returned status: {}", response.status());
                }
                Err(e) => {
                    log::debug!("Health check failed: {}", e);
                }
            }

            tokio::time::sleep(Duration::from_millis(HEALTH_CHECK_INTERVAL_MS)).await;
        }

        Err(format!(
            "Server failed to become healthy within {} seconds",
            HEALTH_CHECK_TIMEOUT_SECS
        ))
    }

    /// Gracefully shutdown the sidecar server.
    ///
    /// Sends "shutdown" command via stdin, waits for graceful exit,
    /// then force kills if necessary.
    pub async fn shutdown(&self) -> Result<(), String> {
        let mut child_guard = self.child.lock().await;

        if let Some(mut child) = child_guard.take() {
            log::info!("Sending shutdown command to sidecar...");

            // Send shutdown command via stdin
            if let Err(e) = child.write(b"shutdown\n") {
                log::warn!("Failed to send shutdown command via stdin: {}", e);
                // Continue anyway - we'll try to kill the process
            }

            // Wait for graceful shutdown
            let shutdown_start = std::time::Instant::now();
            let timeout = Duration::from_secs(SHUTDOWN_TIMEOUT_SECS);

            // Poll health to detect when server stops
            let url = format!("{}/health", self.server_url());
            let client = reqwest::Client::builder()
                .timeout(Duration::from_millis(500))
                .build()
                .ok();

            let mut shutdown_successful = false;
            while shutdown_start.elapsed() < timeout {
                // Check if server is still responding
                if let Some(ref client) = client {
                    if client.get(&url).send().await.is_err() {
                        // Server stopped responding - shutdown succeeded
                        log::info!("Sidecar shut down gracefully");
                        shutdown_successful = true;
                        break;
                    }
                }
                tokio::time::sleep(Duration::from_millis(100)).await;
            }

            // Timeout - force kill
            if !shutdown_successful {
                log::warn!(
                    "Sidecar did not shut down within {}s, force killing...",
                    SHUTDOWN_TIMEOUT_SECS
                );
                if let Err(e) = child.kill() {
                    log::error!("Failed to kill sidecar: {}", e);
                }
            }
        }

        self.is_healthy.store(false, Ordering::SeqCst);

        // Abort monitor task
        let mut monitor_guard = self.monitor_handle.lock().await;
        if let Some(handle) = monitor_guard.take() {
            handle.abort();
        }

        Ok(())
    }

    /// Check if sidecar process is still running.
    pub async fn is_running(&self) -> bool {
        self.child.lock().await.is_some()
    }
}

impl Drop for SidecarManager {
    fn drop(&mut self) {
        // Best-effort cleanup - can't do async in Drop
        // The shutdown() method should be called explicitly before app exit
        self.is_healthy.store(false, Ordering::SeqCst);
        log::debug!("SidecarManager dropped");
    }
}

/// Get the path to the sidecar executable in the bundled resources.
///
/// In development mode, looks in src-tauri/binaries/
/// In production mode, looks in the app's resource directory
fn get_sidecar_path(app: &AppHandle) -> Result<PathBuf, String> {
    let target = get_target_triple();
    let exe_name = get_executable_name();
    let folder_name = format!("tambourine-server-{}", target);

    // Try production path first (bundled resources)
    // Resources are bundled at: $RESOURCE/tambourine-server-{target}/
    if let Ok(resource_dir) = app.path().resolve(&folder_name, BaseDirectory::Resource) {
        let production_path = resource_dir.join(&exe_name);
        if production_path.exists() {
            log::info!("Found sidecar in production resources: {:?}", production_path);
            return Ok(production_path);
        }
        log::debug!("Production path does not exist: {:?}", production_path);
    }

    // Fall back to development path
    let dev_path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("binaries")
        .join(&folder_name)
        .join(&exe_name);

    if dev_path.exists() {
        log::info!("Found sidecar in development path: {:?}", dev_path);
        return Ok(dev_path);
    }

    Err(format!(
        "Sidecar executable not found. Checked:\n  - Production: <resource_dir>/{}/{}\n  - Development: {:?}",
        folder_name, exe_name, dev_path
    ))
}

/// Check if sidecar binaries are bundled (production mode) or available in dev.
///
/// Returns true if the sidecar executable can be found.
pub fn is_sidecar_available(app: &AppHandle) -> bool {
    get_sidecar_path(app).is_ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_sidecar_manager_new() {
        let manager = SidecarManager::new(None);
        assert_eq!(manager.port, DEFAULT_PORT);
        assert!(!manager.is_healthy());

        let manager = SidecarManager::new(Some(9999));
        assert_eq!(manager.port, 9999);
    }

    #[test]
    fn test_server_url() {
        let manager = SidecarManager::new(Some(8765));
        assert_eq!(manager.server_url(), "http://127.0.0.1:8765");
    }

    #[test]
    fn test_get_target_triple() {
        let triple = get_target_triple();
        assert!(!triple.is_empty());
        // Should match current platform
        #[cfg(all(target_arch = "aarch64", target_os = "macos"))]
        assert_eq!(triple, "aarch64-apple-darwin");
    }

    #[test]
    fn test_get_executable_name() {
        let name = get_executable_name();
        assert!(name.starts_with("tambourine-server-"));
        #[cfg(target_os = "windows")]
        assert!(name.ends_with(".exe"));
    }
}
