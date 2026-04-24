#!/bin/bash
# Keeps an MCP stdio server alive by restarting on non-zero exit.
# Claude Code holds the stdio pipe to this wrapper; the wrapper
# forwards it to the Python server and restarts on crash.
#
# ⚠️  LIMITATION: This only catches PROCESS CRASHES (non-zero exit).
# It does NOT detect the more common failure mode, transport/pipe
# breaks while the process is still alive (laptop sleep, session
# reconnect, OAuth token expiry). In those cases tools silently
# disappear from the Claude Code session until restart.
#
# For thin REST-wrapper servers (e.g. gmail) the script-as-tool
# pattern at scripts/*.py is preferred, no persistent process, no pipe
# to break.
#
# Usage: mcp-supervisor.sh <path-to-server.py>
#
# Set PYTHON to your venv python path (or use your system python).

PYTHON="${AGENTIC_VENV_PYTHON:-$(dirname "$0")/../.venv/bin/python}"
SERVER="$1"
LOG_DIR="${AGENTIC_LOG_DIR:-$(dirname "$0")/logs/mcp}"
mkdir -p "$LOG_DIR"

SERVER_NAME="$(basename "$SERVER" .py)"
CRASH_LOG="$LOG_DIR/crashes.log"
SERVER_LOG="$LOG_DIR/${SERVER_NAME}.log"

while true; do
    "$PYTHON" "$SERVER" 2>>"$SERVER_LOG"
    CODE=$?

    # Clean exit (code 0) = intentional shutdown, don't restart
    [ $CODE -eq 0 ] && exit 0

    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $SERVER_NAME exited (code $CODE), restarting" >> "$CRASH_LOG"

    # Brief pause before restart to avoid tight crash loops
    sleep 2
done
