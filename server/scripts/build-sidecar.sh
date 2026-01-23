#!/bin/bash
set -euo pipefail

# Build script for Tambourine server sidecar
#
# Usage:
#   ./scripts/build-sidecar.sh              # Build for current platform
#   ./scripts/build-sidecar.sh --clean      # Clean previous builds first
#   ./scripts/build-sidecar.sh --output-dir PATH  # Custom output directory
#
# Output: ../app/src-tauri/binaries/tambourine-server-{target}/

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER_DIR="$(dirname "$SCRIPT_DIR")"
DEFAULT_OUTPUT_DIR="${SERVER_DIR}/../app/src-tauri/binaries"

# Parse arguments
CLEAN=false
OUTPUT_DIR="$DEFAULT_OUTPUT_DIR"

while [[ $# -gt 0 ]]; do
    case $1 in
        --clean)
            CLEAN=true
            shift
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [--clean] [--output-dir PATH]"
            echo ""
            echo "Options:"
            echo "  --clean        Clean previous builds before building"
            echo "  --output-dir   Output directory (default: ../app/src-tauri/binaries)"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Platform detection (matches Rust target triples for Tauri)
case "$(uname -s)" in
    Darwin)
        if [[ "$(uname -m)" == "arm64" ]]; then
            TARGET="aarch64-apple-darwin"
        else
            TARGET="x86_64-apple-darwin"
        fi
        ;;
    Linux)
        TARGET="x86_64-unknown-linux-gnu"
        ;;
    MINGW*|CYGWIN*|MSYS*)
        TARGET="x86_64-pc-windows-msvc"
        ;;
    *)
        echo "Error: Unsupported platform: $(uname -s)"
        exit 1
        ;;
esac

echo "========================================"
echo "Tambourine Server Sidecar Builder"
echo "========================================"
echo "Target:  $TARGET"
echo "Output:  $OUTPUT_DIR"
echo ""

cd "$SERVER_DIR"

# Clean previous builds if requested
if [[ "$CLEAN" == true ]]; then
    echo "Cleaning previous builds..."
    rm -rf build dist
    rm -rf "$OUTPUT_DIR/tambourine-server-$TARGET"
    echo ""
fi

# Ensure output directory exists
mkdir -p "$OUTPUT_DIR"

# Check if uv is available
if ! command -v uv &> /dev/null; then
    echo "Error: uv is not installed. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

# Install PyInstaller if not present
echo "Checking PyInstaller installation..."
if ! uv run python -c "import PyInstaller" 2>/dev/null; then
    echo "Installing PyInstaller..."
    uv pip install pyinstaller pyinstaller-hooks-contrib
fi

# Verify spec file exists
if [[ ! -f "tambourine.spec" ]]; then
    echo "Error: tambourine.spec not found in $SERVER_DIR"
    exit 1
fi

# Build with PyInstaller
echo ""
echo "Running PyInstaller..."
echo "This may take several minutes for the first build."
echo ""

uv run pyinstaller \
    --distpath "$OUTPUT_DIR" \
    --workpath build/pyinstaller \
    --clean \
    --noconfirm \
    tambourine.spec

# Verify build succeeded
BINARY_PATH="$OUTPUT_DIR/tambourine-server-$TARGET/tambourine-server-$TARGET"
if [[ ! -f "$BINARY_PATH" ]]; then
    echo ""
    echo "Error: Build failed - binary not found at $BINARY_PATH"
    exit 1
fi

# Make executable (should already be, but ensure)
chmod +x "$BINARY_PATH"

echo ""
echo "========================================"
echo "Build Complete!"
echo "========================================"
echo ""
echo "Sidecar directory:"
echo "  $OUTPUT_DIR/tambourine-server-$TARGET/"
echo ""
echo "Main executable:"
echo "  $BINARY_PATH"
echo ""
echo "Directory contents:"
ls -lh "$OUTPUT_DIR/tambourine-server-$TARGET/" | head -20
echo ""
echo "Total size:"
du -sh "$OUTPUT_DIR/tambourine-server-$TARGET/"
echo ""
echo "To test the sidecar:"
echo "  $BINARY_PATH --port 8765 --sidecar"
echo ""
