# Tambourine Production Setup Guide

This guide covers how to set up Tambourine for daily use as a native macOS application.

## Overview

Tambourine consists of two parts:
1. **Tauri App** - The native macOS application (frontend)
2. **Python Server** - The voice processing backend

After setup, you'll have:
- A native app in your Applications folder
- A server that starts automatically when you log in

---

## Prerequisites

- [Python 3.13+](https://www.python.org/) installed
- [uv](https://docs.astral.sh/uv/) (Python package manager) installed
- [Node.js](https://nodejs.org/) and [pnpm](https://pnpm.io/) installed
- [Rust](https://rustup.rs/) installed (for building the Tauri app)

---

## Part 1: Server Setup

### Option A: LaunchAgent (Recommended for macOS)

LaunchAgent runs the server natively on macOS with auto-start on login. This is the recommended approach for local development and daily use.

#### Why LaunchAgent over Docker?

Docker Desktop on macOS runs inside a Linux VM, which causes WebRTC connectivity issues:
- `network_mode: host` doesn't work on macOS (only gives access to the VM's network)
- WebRTC ICE negotiation fails because containers can't discover the correct network path
- UDP packets for media streams can't traverse the VM boundary properly

LaunchAgent runs the server natively, avoiding all these networking issues.

#### 1.1 Configure Environment Variables

```bash
cd server
cp .env.example .env
```

Edit `.env` and add your API keys. At minimum you need:
- One STT provider (e.g., `WHISPER_ENABLED=true` for local, or an API key)
- One LLM provider (e.g., `BEDROCK_MODEL` with AWS credentials, or another provider)

**Example for Whisper + Bedrock:**
```bash
# Local Whisper for STT
WHISPER_ENABLED=true

# Enable Bedrock LLM (uses AWS credential chain - see below)
BEDROCK_MODEL=amazon.nova-lite-v1:0

# Increase timeout for Whisper (processes audio after recording stops)
STT_TIMEOUT=6.0
```

---

## AWS Credentials Setup (for Bedrock)

Tambourine uses the **AWS default credential chain**, so you don't need to put AWS credentials in your `.env` file. This is more secure and supports temporary credentials automatically.

### Option A: AWS CLI Profile (Recommended)

If you have the AWS CLI installed:

```bash
# For IAM user credentials
aws configure

# For SSO/Identity Center
aws sso login --profile your-profile
```

Tambourine will automatically use credentials from `~/.aws/credentials` or your SSO session.

### Option B: Environment Variables

Export credentials in your shell (useful for CI/CD or containers):

```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_REGION=us-west-2

# For temporary credentials (STS)
export AWS_SESSION_TOKEN=your_session_token
```

### Option C: IAM Role (EC2/ECS/Lambda)

When running on AWS infrastructure, credentials are provided automatically via instance metadata. No configuration needed.

### Verifying AWS Credentials

Test that your credentials work:

```bash
aws sts get-caller-identity
```

If this returns your account info, Tambourine will be able to use Bedrock.

---

#### 1.2 Install Dependencies

```bash
cd server
uv sync
```

#### 1.3 Test the Server Manually

Before setting up auto-start, verify the server works:

```bash
cd server
uv run python main.py
```

You should see "Tambourine Server Ready!" - press `Ctrl+C` to stop.

#### 1.4 Running in Development Mode

For development or debugging, run the server manually with logs saved to a file:

```bash
cd server
uv run python main.py 2>&1 | tee server.log
```

This shows logs in the terminal AND saves them to `server.log` for later review.

For verbose logging, set the log level:
```bash
LOG_LEVEL=DEBUG uv run python main.py 2>&1 | tee server.log
```

#### 1.5 Create the LaunchAgent

Create the file `~/Library/LaunchAgents/com.tambourine.server.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.tambourine.server</string>
    
    <key>ProgramArguments</key>
    <array>
        <string>/Users/YOUR_USERNAME/.local/bin/uv</string>
        <string>run</string>
        <string>python</string>
        <string>main.py</string>
    </array>
    
    <key>WorkingDirectory</key>
    <string>/Users/YOUR_USERNAME/path/to/tambourine-voice/server</string>
    
    <key>RunAtLoad</key>
    <true/>
    
    <key>KeepAlive</key>
    <true/>
    
    <key>StandardOutPath</key>
    <string>/tmp/tambourine-server.log</string>
    
    <key>StandardErrorPath</key>
    <string>/tmp/tambourine-server.log</string>
    
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/Users/YOUR_USERNAME/.local/bin</string>
    </dict>
</dict>
</plist>
```

**Important:** Replace `YOUR_USERNAME` with your actual macOS username and update the paths.

To find your `uv` path:
```bash
which uv
```

#### 1.6 Load the LaunchAgent

```bash
launchctl load ~/Library/LaunchAgents/com.tambourine.server.plist
```

#### 1.7 Verify It's Running

```bash
launchctl list | grep tambourine
```

You should see `com.tambourine.server` with a PID number.

#### 1.8 View Logs

```bash
tail -f /tmp/tambourine-server.log
```

#### LaunchAgent Management Commands

| Command | Description |
|---------|-------------|
| `launchctl load ~/Library/LaunchAgents/com.tambourine.server.plist` | Enable and start |
| `launchctl unload ~/Library/LaunchAgents/com.tambourine.server.plist` | Disable and stop |
| `launchctl stop com.tambourine.server` | Stop (auto-restarts due to KeepAlive) |
| `launchctl start com.tambourine.server` | Start manually |
| `tail -f /tmp/tambourine-server.log` | View logs |

---

### Option B: Docker (Linux Servers / Cloud Only)

Docker deployment works well on Linux servers but **not on macOS** due to WebRTC networking limitations (see explanation above).

Use this option for:
- Production deployment on Linux servers (EC2, etc.)
- Cloud hosting
- CI/CD pipelines

#### Docker Setup

```bash
cd server
cp .env.example .env
# Edit .env with your API keys

docker compose up --build -d
```

#### Docker Management Commands

| Command | Description |
|---------|-------------|
| `docker compose up -d` | Start server |
| `docker compose down` | Stop server |
| `docker compose restart` | Restart server |
| `docker compose logs -f` | View live logs |
| `docker compose ps` | Check status |
| `docker compose up --build -d` | Rebuild and start |

---

### Option C: Cloud Deployment (Future)

For a fully managed experience, consider deploying the server to the cloud:

**AWS EC2 / ECS:**
- Deploy Docker container to a Linux EC2 instance or ECS
- WebRTC works properly on Linux
- Update the Tauri app to connect to your server's public URL

**Hosted Service:**
- The project README mentions a hosted service coming soon
- This would eliminate the need to run any server locally

---

## Part 2: Tauri App Setup

### 2.1 Build the Native App

```bash
cd app
pnpm install
pnpm build
```

This takes a few minutes (compiles Rust code and bundles the app).

### 2.2 Install to Applications

After the build completes, the app is at:
```
app/src-tauri/target/release/bundle/macos/Tambourine.app
```

Copy it to your Applications folder:
```bash
cp -r src-tauri/target/release/bundle/macos/Tambourine.app /Applications/
```

Or drag the `.app` file to your Applications folder in Finder.

### 2.3 Grant Permissions (First Run)

On first launch, macOS will ask for permissions:

1. **Microphone Access** - Required for voice recording
2. **Accessibility Access** - Required for typing text at cursor position
   - Go to System Settings → Privacy & Security → Accessibility
   - Add and enable "Tambourine"

---

## Part 3: Daily Usage

### Starting Everything

With LaunchAgent configured:
1. **Server** starts automatically when you log in
2. **Launch Tambourine.app** from Applications or Spotlight

### Using Tambourine

| Shortcut | Action |
|----------|--------|
| `Ctrl+Alt+Space` | Toggle recording (press to start, press to stop) |
| `Ctrl+Alt+`` ` | Hold to record (release to stop) |
| `Ctrl+Alt+.` | Paste last transcription |

### Checking Server Status

```bash
launchctl list | grep tambourine
tail -f /tmp/tambourine-server.log
```

---

## Part 4: Updating Tambourine

### Update Server

```bash
cd server
git pull
uv sync

# Restart the LaunchAgent
launchctl stop com.tambourine.server
# It will auto-restart due to KeepAlive
```

### Update App

```bash
cd app
git pull
pnpm install
pnpm build
cp -r src-tauri/target/release/bundle/macos/Tambourine.app /Applications/
```

---

## Troubleshooting

### Server won't start

1. Check if port 8765 is in use:
   ```bash
   lsof -i:8765
   ```
2. Kill any existing process:
   ```bash
   lsof -ti:8765 | xargs kill -9
   ```
3. Check LaunchAgent logs:
   ```bash
   tail -50 /tmp/tambourine-server.log
   ```

### App can't connect to server

1. Verify server is running:
   ```bash
   launchctl list | grep tambourine
   ```
2. Check server endpoint: http://127.0.0.1:8765/health
3. Check logs for errors:
   ```bash
   tail -f /tmp/tambourine-server.log
   ```

### Transcriptions not appearing

1. Check server logs for errors
2. If using Whisper, increase `STT_TIMEOUT` in `.env` (try 6.0 or higher)
3. Restart server:
   ```bash
   launchctl stop com.tambourine.server
   ```

### "Transcription while idle" warnings

The STT provider is returning results after the timeout. Increase `STT_TIMEOUT` in your `.env`:
```bash
STT_TIMEOUT=6.0
```
Then restart the server.

### AWS Transcribe causing issues

If you have AWS credentials but don't want AWS Transcribe STT, make sure you haven't set:
```bash
AWS_TRANSCRIBE_ENABLED=true
```
Only set this if you specifically want to use AWS Transcribe for speech-to-text.

### Server hangs on Ctrl+C (when running manually)

This is a known issue with the signal handling. Force kill with:
```bash
lsof -ti:8765 | xargs kill -9
```

---

## Configuration Reference

### STT Providers

| Provider | Enable with |
|----------|-------------|
| Whisper (local) | `WHISPER_ENABLED=true` |
| AWS Transcribe | `AWS_TRANSCRIBE_ENABLED=true` + AWS credentials |
| Deepgram | `DEEPGRAM_API_KEY=xxx` |
| Cartesia | `CARTESIA_API_KEY=xxx` |
| Groq | `GROQ_API_KEY=xxx` |

### LLM Providers

| Provider | Enable with |
|----------|-------------|
| Amazon Bedrock | `BEDROCK_MODEL=xxx` + AWS credentials |
| OpenAI | `OPENAI_API_KEY=xxx` |
| Anthropic | `ANTHROPIC_API_KEY=xxx` |
| Cerebras | `CEREBRAS_API_KEY=xxx` |
| Ollama (local) | `OLLAMA_BASE_URL=xxx` + `OLLAMA_MODEL=xxx` |

### Server Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `HOST` | `127.0.0.1` | Server bind address |
| `PORT` | `8765` | Server port |
| `STT_TIMEOUT` | `3.0` | Seconds to wait for STT after recording stops. Increase for Whisper (try 6.0). |
| `LOG_LEVEL` | `INFO` | Logging verbosity (DEBUG, INFO, WARNING, ERROR) |

See `.env.example` for the complete list of supported providers and settings.
