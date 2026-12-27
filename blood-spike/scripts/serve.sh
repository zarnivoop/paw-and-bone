#!/bin/sh
# Serve the game on this LAN (default 0.0.0.0) so a Shield/TV browser can connect.
# Usage: scripts/serve.sh [port] [host]
#   scripts/serve.sh 8765              LAN + localhost; prints the Shield URL
#   scripts/serve.sh 8765 127.0.0.1    local-only
set -eu
cd "$(dirname "$0")/.."
PORT="${1:-8080}"
HOST="${2:-${HOST:-0.0.0.0}}"
exec python3 scripts/serve_nocache.py "$PORT" "$HOST"
