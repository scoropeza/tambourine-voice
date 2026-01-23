# Tambourine Bundling Research: Server + Tauri App

**Last Updated**: January 2025

## Executive Summary

This document explores options for bundling the Tambourine Python server with the Tauri desktop app into a single, user-friendly package. Currently, users must run the server separately (`uv run python main.py`) before launching the app—a friction point for non-technical users.

---

## 2024-2025 Tool Landscape Summary

| Tool | Latest Version | Best For | Bundle Size (PyTorch) | Startup | Recommendation |
|------|---------------|----------|----------------------|---------|----------------|
| **PyInstaller** | 6.18.0 (Jan 2025) | Production ML apps | 500MB-2GB+ | Medium | **Best overall** |
| **Nuitka** | 2.7.x | Performance-critical | Similar | Faster | Good alternative |
| **cx_Freeze** | 8.5.3 | Simple apps | Similar | Medium | Not for ML |
| **Briefcase** | 0.3.26 (Dec 2024) | Cross-platform GUI | Large | Medium | Not for servers |
| **PyApp** | Active | Auto-updating apps | Small initial | Slow first | Not for offline |
| **Shiv** | 1.0.8 (Nov 2024) | Pure Python only | Small | Fast | C extensions break |
| **PyOxidizer** | 0.24.0 (Dec 2022) | Rust integration | Medium | Fast | **Maintenance mode** |

---

## Current Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Tauri App (app/)                       │
│  - Rust backend + React frontend                            │
│  - Connects to server via WebRTC on localhost:8765          │
└─────────────────────────────┬───────────────────────────────┘
                              │ WebRTC
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  Python Server (server/)                    │
│  - FastAPI + Pipecat + SmallWebRTC                          │
│  - STT providers (Whisper, Deepgram, etc.)                  │
│  - LLM providers (Bedrock, OpenAI, etc.)                    │
│  - ~170 Python dependencies (via uv)                        │
└─────────────────────────────────────────────────────────────┘
```

**Key Challenges:**
1. Python server has heavy dependencies (~170 packages including PyTorch, MLX)
2. WebRTC requires specific networking (ICE, STUN)
3. Cross-platform support (macOS, Windows, Linux)
4. Graceful process lifecycle management

---

## Option 1: Tauri Sidecar with PyInstaller (Recommended)

### Overview
Bundle the Python server as a standalone executable using PyInstaller, then embed it as a Tauri "sidecar" that launches automatically with the app.

### PyInstaller 6.x Improvements (2024-2025)

**v6.18.0 (January 2025)** - Latest stable release

Key improvements relevant to ML applications:
- **v6.12.0**: Extended `module_collection_mode` for frameworks like PyTorch that perform "aggressive recursive introspection down to standard library modules"
- **v6.8.0**: Major bootloader refactor and cleanup, improving startup reliability
- **v6.6.0**: Explicit bytecode optimization level control (reduces bundle size)
- **v6.3.0**: Optimized binary-vs-data classification, significantly faster builds for large projects

**ML Framework Support via pyinstaller-hooks-contrib:**
- `torch` (PyTorch) - full support including CUDA
- `tensorflow` - hooks for TF 2.x
- `transformers` (HuggingFace) - data file collection
- `sklearn`, `scipy`, `numpy` - optimized hooks
- `onnx`, `llama_cpp`, `litellm` - LLM support

### One-File vs One-Dir Mode (Critical Decision)

| Mode | Startup Time | Distribution | Updates | Recommendation |
|------|-------------|--------------|---------|----------------|
| `--onefile` | **10-30 seconds** (extracts to temp) | Single file | Full redistribution | **Not recommended for ML** |
| `--onedir` | **2-5 seconds** (direct loading) | Folder | Partial updates possible | **Recommended for Tauri** |

**Important**: Use `--onedir` for ML applications. The startup penalty of `--onefile` is severe for large dependencies like PyTorch.

### How It Works
1. **Build Phase:** PyInstaller compiles Python code + dependencies into a folder
2. **Bundle Phase:** Tauri includes the folder in `externalBin`
3. **Runtime:** Tauri spawns the sidecar on app launch, kills it on exit

### Implementation

**1. Create PyInstaller spec for the server (onedir mode):**
```python
# server/tambourine.spec
a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'pipecat',
        'uvicorn',
        'uvicorn.logging',
        'uvicorn.loops.auto',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan.on',
        'fastapi',
        # ... all pipecat service imports
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        'torch.distributed',  # Save ~50MB if not using distributed
        'torch.testing',
        'torch.utils.tensorboard',
    ],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    name='tambourine-server',
    console=True,  # Keep console for debugging
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name='tambourine-server',
)
```

**2. Add build script (platform-aware):**
```bash
#!/bin/bash
# build-sidecar.sh

# Platform detection
case "$(uname -s)" in
    Darwin)
        if [ "$(uname -m)" = "arm64" ]; then
            TARGET="aarch64-apple-darwin"
        else
            TARGET="x86_64-apple-darwin"
        fi
        ;;
    Linux)
        TARGET="x86_64-unknown-linux-gnu"
        ;;
    MINGW*|CYGWIN*)
        TARGET="x86_64-pc-windows-msvc"
        ;;
esac

# Build with PyInstaller (onedir mode)
pyinstaller \
    --name "tambourine-server-${TARGET}" \
    --distpath app/src-tauri/binaries \
    --workpath build/pyinstaller \
    --specpath build \
    tambourine.spec
```

**3. Configure Tauri:**
```json
// app/src-tauri/tauri.conf.json
{
  "bundle": {
    "externalBin": ["binaries/tambourine-server"]
  }
}
```

**4. Spawn sidecar in Rust:**
```rust
// app/src-tauri/src/lib.rs
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandChild;
use std::sync::{Arc, Mutex};

fn spawn_server(app: &tauri::AppHandle) -> Result<CommandChild, String> {
    let sidecar = app.shell()
        .sidecar("tambourine-server")
        .map_err(|e| e.to_string())?
        .args(["--port", "8765"]);

    let (mut rx, child) = sidecar.spawn().map_err(|e| e.to_string())?;

    // Monitor stdout/stderr
    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            // Log or emit to frontend
        }
    });

    Ok(child)
}

// On app exit, send shutdown command via stdin
fn shutdown_server(child: &mut CommandChild) {
    let _ = child.write(b"shutdown\n");
}
```

### Pros
- Single app bundle users can download and run
- No Python installation required
- Proven pattern (example-tauri-v2-python-server-sidecar has 105 stars)
- Works on all platforms
- Server can be updated independently
- **NEW**: PyInstaller 6.x has much better ML framework support

### Cons
- Large bundle size (~500MB+ with PyTorch/MLX)
- Build complexity (need to build for each platform)
- **Mitigated**: Use onedir mode to avoid startup time issues

### Estimated Bundle Size
| Configuration | Size |
|---------------|------|
| PyTorch + CUDA | 1.5-2.5 GB |
| PyTorch CPU-only | 400-800 MB |
| MLX (Apple Silicon) | 200-400 MB |
| FastAPI + deps (no ML) | 50-100 MB |
| Tauri app | ~15 MB |

**Optimization tip**: Use CPU-only PyTorch if GPU acceleration isn't needed:
```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
# Saves ~400MB+
```

---

## Option 2: Nuitka Compilation

### Overview
Nuitka compiles Python to C, then to native binaries. Produces faster executables than PyInstaller with potentially smaller Python runtime overhead.

**Current Version**: 2.7.x (2024-2025)
**Python Support**: 3.4-3.13

### Recent ML-Focused Improvements (2024-2025)

**v2.7** (Latest):
- Enhanced support for `scipy`, `mediapipe`, `onnx`, `paddleocr`
- Improved extension module loading for Python 3.12+
- Better `numpy`, `scikit-learn`, `jax` configuration (reduces bloat)
- Recognition of `uv`-downloaded Python distributions

**v2.6**:
- **Fixed asyncio** - "first time asyncio should be working perfect with Nuitka" (critical for FastAPI)
- Added support for `torch._dynamo.polyfills`
- Enhanced `transformers` package compatibility
- New support for `llama_cpp` and `litellm` (LLM libraries)
- Fixed reference leaks in generator objects

### Implementation
```bash
nuitka \
    --standalone \
    --onefile \
    --include-package=pipecat \
    --include-package=fastapi \
    --include-package=uvicorn \
    --include-data-dir=./models=models \
    --enable-plugin=numpy \
    --enable-plugin=torch \
    --follow-imports \
    main.py
```

### Pros
- Faster startup than PyInstaller (compiled code, no extraction)
- Better runtime performance (10-30% faster for CPU-bound code)
- Better code protection (compiled to C, harder to reverse-engineer)
- Can produce truly static binaries on Linux
- **NEW**: First-class asyncio support in v2.6+ (critical for FastAPI)
- **NEW**: Better ML framework plugins

### Cons
- **Longer build times** (30+ minutes for large ML apps - compilation overhead)
- More complex troubleshooting (C compiler errors)
- Less community adoption than PyInstaller
- Some edge cases with dynamic imports
- Bundle size for native dependencies (PyTorch, etc.) remains the same

### When to Choose Nuitka over PyInstaller
- Startup time is critical (e.g., CLI tools)
- Need code obfuscation
- CPU-bound performance matters
- Willing to invest in build pipeline complexity

---

## Option 3: PyOxidizer (Rust + Python) - NOT RECOMMENDED

### Overview
PyOxidizer embeds a Python interpreter directly into a Rust binary. Since Tauri is already Rust, this could integrate more tightly.

**Latest Version**: 0.24.0 (December 2022)
**Status**: **MAINTENANCE MODE** - Last release over 2 years ago

### Implementation
```python
# pyoxidizer.bzl
def make_exe():
    dist = default_python_distribution()
    policy = dist.make_python_packaging_policy()

    python_config = dist.make_python_interpreter_config()
    python_config.run_module = "main"

    exe = dist.to_python_executable(
        name="tambourine-server",
        packaging_policy=policy,
        config=python_config,
    )
    exe.add_python_resources(exe.pip_install(["."]))
    return exe
```

### Pros
- Single static binary possible
- Rust-native (good fit for Tauri)
- Can embed Python in Tauri's Rust code directly
- Still functional for simple applications

### Cons
- **PROJECT STALE** - No updates since December 2022
- Complex setup
- Not all packages work (C extensions can be problematic)
- Pipecat's many dependencies may cause issues
- **No Python 3.12+ support** (likely)
- PyInstaller and Nuitka are actively developed alternatives

### Verdict
**Do not use for new projects.** While PyOxidizer still has 6.1k stars and 156 dependent projects, the lack of active development makes it risky for production ML applications that need modern Python and framework support.

---

## Option 4: Hosted Server (Cloud)

### Overview
Instead of bundling, run the server in the cloud and have the app connect remotely.

### Architecture
```
┌─────────────────┐         ┌─────────────────────────────┐
│   Tauri App     │ WebRTC  │   Cloud Server (EC2/ECS)    │
│   (Desktop)     │◄───────►│   - Python + Pipecat        │
└─────────────────┘         │   - Auto-scaling            │
                            └─────────────────────────────┘
```

### Pros
- ✅ Tiny app bundle (~15 MB)
- ✅ No local Python/dependencies
- ✅ Centralized updates
- ✅ Works on low-powered devices

### Cons
- ❌ Requires internet connection
- ❌ Latency for voice (WebRTC helps but still adds ~50-100ms)
- ❌ Ongoing server costs
- ❌ Privacy concerns (audio goes to cloud)
- ❌ User needs account/authentication

### Note
The README mentions "Hosted Service Coming Soon!" - this could be offered as an alternative to self-hosted.

---

## Option 5: Hybrid Approach

### Overview
Offer both options:
1. **Lite version:** App only, connects to hosted service (or user's own server)
2. **Full version:** App + bundled server sidecar

### Implementation
- Build two variants in CI/CD
- Lite: Standard Tauri build
- Full: Tauri + PyInstaller sidecar

### Pros
- ✅ Users choose based on their needs
- ✅ Lite version for quick trial
- ✅ Full version for privacy-conscious users

### Cons
- ❌ Two builds to maintain
- ❌ More complex CI/CD

---

## Other Tools Evaluated (2024-2025)

### cx_Freeze

**Version**: 8.5.3 (2024)
**Python Support**: 3.10-3.14 (including free-threading)

**Recent Changes**:
- v8.5: Split into `cx_Freeze` and `freeze-core` packages
- Better platform-specific handling
- PSF license (permissive)

**Comparison with PyInstaller**:
| Feature | cx_Freeze | PyInstaller |
|---------|-----------|-------------|
| Community size | Smaller | Larger |
| ML framework hooks | Basic | Extensive |
| Documentation | Good | Excellent |
| Single-file mode | No | Yes |
| Active development | Active | Very active |

**Verdict**: Not recommended for ML applications. PyInstaller has better hooks and community support for PyTorch/transformers.

---

### Briefcase (BeeWare)

**Version**: 0.3.26 (December 2024)
**Python Support**: 3.9-3.14

**Platform Support**:
| Platform | Output Format |
|----------|---------------|
| macOS | .app bundles, .pkg installers |
| Windows | MSI installers |
| Linux | Native packages |
| iOS | Xcode projects |
| Android | Gradle projects |
| Web | Static sites (PyScript) |

**Recent Updates (2024)**:
- v0.3.26: Debug options, Windows MSI improvements
- v0.3.25: Python 3.14 support, Android port forwarding
- v0.3.24: macOS `.pkg` installer format

**Verdict**: Designed for GUI apps, not headless servers. Overkill for Tauri sidecar use case.

---

### PyApp

**Status**: Active development (Rust-based, integrates with Hatch)
**License**: Apache-2.0 or MIT

**How It Works**:
1. User runs the executable
2. PyApp downloads Python + dependencies at first launch
3. App runs from cached environment

**Features**:
- Small initial download (just the wrapper)
- Self-update capability built-in
- Cross-platform from single config
- Written in Rust (fast, reliable)

**Pros**:
- Smallest initial download
- Easy updates (just update PyPI package)
- No need to bundle Python

**Cons**:
- **Requires internet for first run**
- **Slow first launch** (downloads everything)
- Less control over exact versions
- Not suitable for offline deployment

**Verdict**: Not recommended for Tauri sidecar. The runtime download model conflicts with self-contained distribution goals.

---

### Shiv / Zipapp

**Version**: 1.0.8 (November 2024)
**Python**: 3.8+

**How It Works**:
Creates a `.pyz` file (ZIP with Python shebang) containing application code and pure Python dependencies.

```bash
shiv -c server -o server.pyz fastapi uvicorn
```

**Critical Limitation**:
> "Zipapps with C extension dependencies may not be cross-platform compatible"

This means:
- No PyTorch (C++ extensions)
- No numpy (C extensions)
- No MLX (Metal extensions)
- No pipecat audio (likely C extensions)

**Verdict**: **Not suitable** for ML applications. Only works for pure Python.

---

### UV (Astral)

UV is a fast Python package manager but does **not** provide bundling. Useful for:
- Fast dependency resolution during build
- Creating reproducible environments for PyInstaller input

```bash
# Use UV to create clean environment, then PyInstaller
uv pip install -r requirements.txt
pyinstaller server.py
```

**Verdict**: Complementary tool, not a bundling solution.

---

## Recommendation

### Short-term: Option 1 (PyInstaller Sidecar)

**Why:**
1. Proven pattern with working examples
2. Tauri has first-class sidecar support
3. Can be implemented incrementally
4. Users get single-download experience

**Implementation Steps:**
1. Create PyInstaller spec for server
2. Add build scripts for each platform (macOS, Windows, Linux)
3. Modify Tauri to spawn/manage sidecar
4. Handle graceful shutdown (stdin command or signal)
5. Add health check (wait for server ready before enabling UI)
6. Update CI/CD to build sidecars

### Long-term: Option 5 (Hybrid)

Once the hosted service is ready, offer both:
- **Tambourine Lite:** Cloud-connected, small download
- **Tambourine Full:** Self-contained with bundled server

---

## Technical Considerations

### Process Lifecycle Management

**Problem:** PyInstaller one-file mode creates a "bootloader" that extracts and spawns the real process. Tauri only knows about the bootloader PID.

**Solution:** Use stdin/stdout communication for shutdown:
```python
# server/main.py
import sys
import threading

def stdin_listener():
    for line in sys.stdin:
        if line.strip() == "shutdown":
            # Graceful shutdown
            asyncio.get_event_loop().stop()
            sys.exit(0)

threading.Thread(target=stdin_listener, daemon=True).start()
```

### Server Readiness

**Problem:** App may try to connect before server is ready.

**Solution:** Health check endpoint + retry logic:
```rust
// Wait for server to be ready
async fn wait_for_server() {
    for _ in 0..30 {
        if reqwest::get("http://127.0.0.1:8765/health").await.is_ok() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(500)).await;
    }
    panic!("Server failed to start");
}
```

### Environment Variables / Config

**Problem:** How does bundled server get API keys?

**Solutions:**
1. **Settings UI:** Store in Tauri's secure store, pass to sidecar via args/env
2. **Config file:** Server reads from `~/.tambourine/config.toml`
3. **AWS credential chain:** Already implemented for Bedrock

### Platform-Specific Builds

Need separate sidecar binaries for each platform:
- `tambourine-server-x86_64-apple-darwin` (Intel Mac)
- `tambourine-server-aarch64-apple-darwin` (Apple Silicon)
- `tambourine-server-x86_64-pc-windows-msvc.exe` (Windows)
- `tambourine-server-x86_64-unknown-linux-gnu` (Linux)

CI/CD can build these in parallel using GitHub Actions matrix.

---

## Bundle Size Optimization

### Strategies

1. **Exclude unused providers:**
   - Build without PyTorch if not using local Whisper
   - Build without MLX if not targeting Apple Silicon
   
2. **Use PyInstaller folder mode:**
   - Faster startup (no extraction)
   - Can share common libraries
   - Slightly more complex distribution

3. **Lazy loading:**
   - Only load heavy dependencies when needed
   - Pipecat already does this for providers

4. **UPX compression:**
   - Can reduce binary size 30-50%
   - May trigger antivirus false positives on Windows

### Estimated Sizes (Optimized)

| Variant | Size |
|---------|------|
| Full (all providers) | ~500 MB |
| Cloud-only (no local STT) | ~100 MB |
| Lite (no server) | ~15 MB |

---

## Next Steps

1. **Prototype:** Create PyInstaller build for server
2. **Test:** Verify all providers work in bundled form
3. **Integrate:** Add sidecar spawning to Tauri
4. **CI/CD:** Set up cross-platform builds
5. **Document:** Update installation instructions

---

## Known Issues & Pitfalls

### PyInstaller + PyTorch

1. **2GB binary limit** (Issue #3939): Very large ML applications can exceed this
2. **CUDA initialization warnings**: Can occur when CUDA libs are bundled but no GPU present
3. **macOS code signing**: Requires additional steps for notarization with bundled binaries

### General ML Bundling Challenges

1. **Bundle size is dominated by ML frameworks** - Python runtime overhead is minimal compared to PyTorch/CUDA
2. **Cross-compilation not possible** - Must build on each target platform
3. **Dynamic imports** - ML frameworks often use dynamic imports that require explicit `--hidden-import` flags
4. **Model files** - Need to be bundled separately with `--add-data` or loaded from user directory

---

## References

- [Tauri Sidecar Documentation](https://tauri.app/develop/sidecar/)
- [example-tauri-v2-python-server-sidecar](https://github.com/dieharders/example-tauri-v2-python-server-sidecar)
- [PyInstaller 6.18.0 Documentation](https://pyinstaller.org/en/v6.18.0/)
- [PyInstaller Hooks Contrib](https://github.com/pyinstaller/pyinstaller-hooks-contrib)
- [Nuitka 2.7 Documentation](https://nuitka.net/)
- [cx_Freeze 8.5 Documentation](https://cx-freeze.readthedocs.io/)
- [Briefcase 0.3.26 Documentation](https://briefcase.beeware.org/)
- [PyApp Documentation](https://github.com/ofek/pyapp)
- [Shiv Documentation](https://pypi.org/project/shiv/)
