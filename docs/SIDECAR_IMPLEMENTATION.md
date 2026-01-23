# Sidecar Bundling Implementation

This document describes how the Tambourine Python server is bundled and run as a sidecar with the Tauri desktop app.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Tauri App (Rust + React)                 │
│                                                             │
│  ┌─────────────────┐    ┌─────────────────────────────────┐ │
│  │  Frontend       │    │  Rust Backend                   │ │
│  │  (React)        │◄──►│  - SidecarManager               │ │
│  │                 │    │  - Env var collection           │ │
│  └────────┬────────┘    │  - Process lifecycle            │ │
│           │             └──────────────┬──────────────────┘ │
└───────────┼────────────────────────────┼────────────────────┘
            │ WebRTC                     │ spawn/stdin
            ▼                            ▼
┌─────────────────────────────────────────────────────────────┐
│              Bundled Python Server (PyInstaller)            │
│                                                             │
│  binaries/tambourine-server-{target}/                       │
│  ├── tambourine-server-{target}   (executable)              │
│  └── _internal/                   (Python + dependencies)   │
│                                                             │
│  - FastAPI + Pipecat + SmallWebRTC                          │
│  - STT: Groq, Whisper MLX*, Deepgram, etc.                  │
│  - LLM: Bedrock, Groq, Ollama, etc.                         │
└─────────────────────────────────────────────────────────────┘

* Whisper MLX has bundling issues - use Groq STT for now
```

## Key Files

| File | Purpose |
|------|---------|
| `server/tambourine.spec` | PyInstaller spec file |
| `server/scripts/build-sidecar.sh` | Build script for sidecar |
| `app/src-tauri/src/sidecar.rs` | Sidecar process management |
| `app/src-tauri/src/lib.rs` | Env var collection, lifecycle |
| `app/src-tauri/tauri.conf.json` | Resource bundling config |
| `app/src-tauri/capabilities/default.json` | Shell permissions |

## Building the Sidecar

### Prerequisites

```bash
cd server
uv sync  # Install Python dependencies
```

### Build Command

```bash
cd server
./scripts/build-sidecar.sh --clean
```

This creates:
```
app/src-tauri/binaries/
└── tambourine-server-aarch64-apple-darwin/
    ├── tambourine-server-aarch64-apple-darwin  (executable, ~50MB)
    └── _internal/                               (~1.6GB of dependencies)
```

### Build Options

```bash
# Clean build (removes previous artifacts)
./scripts/build-sidecar.sh --clean

# Quick rebuild (keeps _internal if unchanged)
./scripts/build-sidecar.sh

# Verbose output
./scripts/build-sidecar.sh --verbose
```

## Running the App

### Development Mode

```bash
cd app
pnpm tauri dev
```

The app will:
1. Detect sidecar binaries in `src-tauri/binaries/`
2. Spawn the sidecar on port 8765
3. Wait for health check (up to 30s)
4. Emit `sidecar-ready` event to frontend

### Debug Logging

```bash
RUST_LOG=debug pnpm tauri dev
```

Key log messages:
- `Collected X env vars from settings` - Settings loaded
- `Passing X env vars to sidecar` - Env vars being passed
- `Sidecar server is healthy` - Server ready
- `Available STT providers: [...]` - Detected providers

### Production Build

```bash
cd app
pnpm tauri build
```

Output: `app/src-tauri/target/release/bundle/macos/Tambourine.app`

## Environment Variables

Settings from `settings.json` are passed to the sidecar as environment variables:

| Setting Key | Env Variable | Purpose |
|-------------|--------------|---------|
| `groq_api_key` | `GROQ_API_KEY` | Groq STT/LLM |
| `openai_api_key` | `OPENAI_API_KEY` | OpenAI |
| `anthropic_api_key` | `ANTHROPIC_API_KEY` | Anthropic |
| `bedrock_model` | `BEDROCK_MODEL` | AWS Bedrock model ID |
| `aws_region` | `AWS_REGION` | AWS region |
| `whisper_mlx_enabled` | `WHISPER_MLX_ENABLED` | Enable local Whisper |
| `whisper_model` | `WHISPER_MODEL` | Whisper model name |

### AWS Credential Chain

AWS credentials are inherited from the parent environment:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_SESSION_TOKEN`
- `AWS_PROFILE`
- `HOME` (for boto3 to find `~/.aws/credentials`)

This means if you have AWS CLI configured, Bedrock will work automatically.

## Process Lifecycle

### Startup

1. Tauri `setup()` detects sidecar binaries
2. `SidecarManager` spawns process with env vars
3. Health check polls `http://127.0.0.1:8765/health`
4. On success, emits `sidecar-ready` event

### Shutdown

1. User closes app (Cmd+Q or window close)
2. `RunEvent::ExitRequested` handler triggered
3. Sends `shutdown\n` via stdin to sidecar
4. Waits up to 5s for graceful shutdown
5. Force kills if timeout
6. Ports are freed

### Port Cleanup

The app uses port 8765 for the sidecar server. On proper shutdown, the port is freed automatically.

If you encounter "port already in use" errors:
```bash
# Find and kill process on port 8765
lsof -ti:8765 | xargs kill -9
```

## Known Limitations

### Whisper MLX Not Working in Bundle

**Error:** `Encountered an error while initializing the extension`

**Cause:** MLX Metal extensions don't bundle correctly with PyInstaller.

**Workaround:** Use Groq STT instead:
1. Settings → Providers → Speech-to-Text → Select "Groq"
2. Or edit `settings.json`: `"stt_provider": "groq"`

### Azure Speech SDK Excluded

Azure Speech SDK has native library bundling issues. It's excluded from the bundle and will show:
```
WARNING: Azure Speech SDK not available
```

This is expected and doesn't affect other providers.

### Bundle Size

The bundled sidecar is ~1.6GB due to ML dependencies (PyTorch, MLX, etc.). This is normal for ML applications.

## Troubleshooting

### Sidecar Won't Start

1. Check if port is in use:
   ```bash
   lsof -i:8765
   ```

2. Check sidecar path exists:
   ```bash
   ls -la app/src-tauri/binaries/tambourine-server-*/
   ```

3. Test sidecar manually:
   ```bash
   ./app/src-tauri/binaries/tambourine-server-aarch64-apple-darwin/tambourine-server-aarch64-apple-darwin --port 8765 --sidecar
   ```

### No Providers Detected

1. Check settings.json has API keys
2. Run with debug logging to see env vars passed
3. Verify AWS credentials if using Bedrock:
   ```bash
   aws sts get-caller-identity
   ```

### Recording Not Working

1. Check STT provider is set correctly (use `groq`, not `whisper_mlx`)
2. Check browser devtools for WebRTC errors
3. Verify microphone permissions

## Development vs Production

| Aspect | Development (`pnpm tauri dev`) | Production (`pnpm tauri build`) |
|--------|-------------------------------|--------------------------------|
| Sidecar path | `src-tauri/binaries/` | Bundled in `.app/Contents/Resources/` |
| Hot reload | Yes (frontend only) | No |
| Debug logs | Full | Minimal |
| Settings | `~/Library/Application Support/com.kingstonkuan.tambourine/` | Same |

## CI/CD Integration

For automated builds, the sidecar must be built before `pnpm tauri build`:

```yaml
- name: Build sidecar
  run: |
    cd server
    uv sync
    ./scripts/build-sidecar.sh --clean

- name: Build Tauri app
  run: |
    cd app
    pnpm install
    pnpm tauri build
```

See `.github/workflows/build-release.yml` for the full workflow.
