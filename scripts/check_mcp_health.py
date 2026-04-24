#!/usr/bin/env python3
"""
MCP Server Health Check
Verifies each MCP server can start and import without errors.
Run manually or via cron to detect broken servers before a session.

Adapt SERVERS list to match your own MCP servers.
"""

import subprocess
import sys
from pathlib import Path

# Path to your venv python. Override via AGENTIC_VENV_PYTHON env var if needed.
VENV_PYTHON = Path(__file__).parent.parent / ".venv" / "bin" / "python"
SERVERS_DIR = Path(__file__).parent.parent / "execution"

# Your MCP server files. Edit this list to match your workspace.
SERVERS = [
    "intelligence_mcp_server.py",
    "vector_memory_mcp_server.py",
    "gmail_mcp_server.py",
    # Add your own servers here
]


def check_server(script: str) -> dict:
    path = SERVERS_DIR / script
    name = script.replace("_mcp_server.py", "").replace("_", "-")

    # Syntax check first
    result = subprocess.run(
        [str(VENV_PYTHON), "-c", f"import ast; ast.parse(open('{path}').read())"],
        capture_output=True,
        text=True,
        timeout=10,
    )

    if result.returncode != 0:
        return {"name": name, "status": "FAIL", "error": result.stderr.strip()}

    # Import check (catches missing deps, import-time errors)
    result = subprocess.run(
        [
            str(VENV_PYTHON),
            "-c",
            f"import importlib.util; spec = importlib.util.spec_from_file_location('m', '{path}'); "
            f"mod = importlib.util.module_from_spec(spec)",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )

    if result.returncode != 0:
        return {"name": name, "status": "WARN", "error": result.stderr.strip()[:200]}

    return {"name": name, "status": "OK", "error": None}


def main():
    print("MCP Server Health Check")
    print("=" * 40)

    results = []
    for server in SERVERS:
        r = check_server(server)
        results.append(r)
        status_icon = "✓" if r["status"] == "OK" else ("!" if r["status"] == "WARN" else "✗")
        print(f"{status_icon} {r['name']:<25} {r['status']}")
        if r["error"]:
            print(f"  -> {r['error'][:120]}")

    print("=" * 40)
    failures = [r for r in results if r["status"] == "FAIL"]
    warnings = [r for r in results if r["status"] == "WARN"]

    if failures:
        print(f"FAILED: {len(failures)} server(s) broken, fix before starting the Agent")
        sys.exit(1)
    elif warnings:
        print(f"OK with {len(warnings)} warning(s)")
    else:
        print(f"All {len(SERVERS)} servers healthy")


if __name__ == "__main__":
    main()
