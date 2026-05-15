#!/bin/bash
set -e

echo "=== hypragent setup ==="
echo ""

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

cd "$REPO_DIR"

echo "[1/4] Installing Python dependencies for MCP server..."
pip3 install -r mcp/cachyos-state/requirements.txt

echo ""
echo "[2/4] Initializing git submodules (skills)..."
git submodule update --init --recursive

echo ""
echo "[3/4] Checking prerequisites..."
MISSING=0

if ! command -v opencode &> /dev/null; then
    echo "WARNING: 'opencode' not found. Install it from https://opencode.ai"
    MISSING=1
fi

if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 is required but not found."
    MISSING=1
fi

if ! command -v hyprctl &> /dev/null; then
    echo "NOTE: 'hyprctl' not found. MCP server will run in degraded mode."
    echo "      This is expected if you're not on a Hyprland machine yet."
fi

echo ""
echo "[4/4] Verifying MCP server loads..."
python3 -c "from mcp.server import Server; print('  MCP SDK OK')" 2>/dev/null || {
    echo "ERROR: MCP Python SDK not installed. Run: pip3 install mcp"
    MISSING=1
}

echo ""
if [ $MISSING -eq 0 ]; then
    echo "=== Setup complete! ==="
    echo ""
    echo "To start hypragent, run:"
    echo "  cd $REPO_DIR && opencode"
    echo ""
    echo "If on CachyOS with Hyprland, the MCP server will provide full system context."
    echo "If on another OS, the server will gracefully degrade (hyprctl commands will fail)."
else
    echo "=== Setup incomplete ==="
    echo "Fix the errors above and re-run this script."
    exit 1
fi