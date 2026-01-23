# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file for Tambourine server sidecar.

Build with: uv run pyinstaller tambourine.spec
Output: dist/tambourine-server-{target}/ (folder with executable + dependencies)

This uses --onedir mode for fast startup (2-5s vs 10-30s with --onefile).
"""
import platform
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

# Determine target triple for Tauri sidecar naming convention
machine = platform.machine().lower()
system = platform.system().lower()

if system == "darwin":
    target_triple = "aarch64-apple-darwin" if machine == "arm64" else "x86_64-apple-darwin"
elif system == "linux":
    target_triple = "x86_64-unknown-linux-gnu"
elif system == "windows":
    target_triple = "x86_64-pc-windows-msvc"
else:
    target_triple = f"{machine}-unknown-{system}"

# Hidden imports for dynamic imports in pipecat and providers
# PyInstaller can't detect these from static analysis
hidden_imports = [
    # === Uvicorn internals ===
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",

    # === FastAPI/Starlette ===
    "fastapi",
    "fastapi.routing",
    "fastapi.middleware",
    "fastapi.middleware.cors",
    "starlette",
    "starlette.routing",
    "starlette.middleware",
    "starlette.responses",

    # === Pipecat core ===
    *collect_submodules("pipecat"),

    # === Provider SDKs (cloud services) ===
    "anthropic",
    "openai",
    "google.generativeai",
    "groq",
    "cerebras.cloud.sdk",
    "deepgram",
    "assemblyai",
    "speechmatics",

    # === AWS (Bedrock + Transcribe) ===
    "boto3",
    "botocore",
    "botocore.config",
    "botocore.credentials",
    "botocore.session",
    "botocore.regions",
    "botocore.loaders",
    "botocore.parsers",
    "botocore.serialize",
    "botocore.handlers",
    "botocore.hooks",
    "botocore.retryhandler",
    "botocore.endpoint",
    "botocore.httpsession",
    "botocore.auth",
    "botocore.signers",
    "botocore.awsrequest",
    "botocore.response",
    "botocore.paginate",
    "botocore.waiter",

    # === Azure (Speech Services) ===
    # NOTE: Excluded - native library doesn't bundle properly with PyInstaller
    # Azure provider is conditionally imported at runtime
    # "azure.cognitiveservices.speech",

    # === ML frameworks (local inference) ===
    "torch",
    "torchaudio",
    "whisper",
    "faster_whisper",
    "mlx",
    "mlx.core",
    "mlx_whisper",

    # === WebRTC ===
    "aiortc",
    "aioice",
    "av",

    # === Silero VAD ===
    "silero_vad",

    # === Pydantic ===
    "pydantic",
    "pydantic_settings",
    "pydantic.fields",
    "pydantic_core",

    # === Async ===
    "anyio",
    "anyio._backends",
    "anyio._backends._asyncio",

    # === HTTP clients ===
    "httpx",
    "httpcore",
    "h11",
    "h2",
    "hpack",
    "hyperframe",

    # === Our application modules ===
    "api",
    "api.config_server",
    "config",
    "config.settings",
    "services",
    "services.providers",
    "services.provider_registry",
    "services.nvidia_stt",
    "processors",
    "processors.client_manager",
    "processors.configuration",
    "processors.context_manager",
    "processors.turn_controller",
    "processors.llm",
    "utils",
    "utils.logger",
    "utils.observers",

    # === Logging ===
    "loguru",

    # === CLI ===
    "typer",
    "click",

    # === Image processing (required by pipecat llm_context) ===
    "PIL",
    "PIL.Image",
]

# Exclude packages to reduce bundle size
excludes = [
    # Dev/test dependencies
    "pytest",
    "pytest_asyncio",
    "ruff",
    "ty",
    "yamllint",

    # Unnecessary torch components (large savings)
    "torch.distributed",
    "torch.testing",
    "torch.utils.tensorboard",
    "torch.utils.bottleneck",
    "torch.cuda",  # Not needed on macOS

    # IPython/Jupyter (pulled in by some deps)
    "IPython",
    "jupyter",
    "jupyter_client",
    "jupyter_core",
    "notebook",
    "ipykernel",

    # Other unnecessary
    "matplotlib",
    "tkinter",
    # Note: PIL/Pillow is needed by pipecat's llm_context

    # Azure Speech SDK - native library doesn't bundle with PyInstaller
    # The provider is conditionally imported at runtime in provider_registry.py
    "azure.cognitiveservices.speech",
    "pipecat.services.azure",
]

# Collect data files (models, configs, etc.)
datas = []

# Package metadata - required for packages that use importlib.metadata.version()
# pipecat checks its version at startup
datas += copy_metadata("pipecat-ai")
datas += copy_metadata("pydantic")
datas += copy_metadata("pydantic-settings")
datas += copy_metadata("fastapi")
datas += copy_metadata("uvicorn")

# Pipecat may have data files
try:
    datas += collect_data_files("pipecat")
except Exception:
    pass

# Silero VAD models
try:
    datas += collect_data_files("silero_vad")
except Exception:
    pass

# Whisper models info (not the actual models - those are downloaded)
try:
    datas += collect_data_files("whisper")
except Exception:
    pass

# Analysis
a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

# Create PYZ archive
pyz = PYZ(a.pure, a.zipped_data)

# Executable
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # Required for COLLECT (onedir mode)
    name=f"tambourine-server-{target_triple}",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,  # Don't strip - can cause issues with some libs
    upx=False,    # Don't use UPX - can cause issues with ML libs and antivirus
    console=True,  # Keep console for logging output
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# Collect all files into a folder (onedir mode)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=f"tambourine-server-{target_triple}",
)
