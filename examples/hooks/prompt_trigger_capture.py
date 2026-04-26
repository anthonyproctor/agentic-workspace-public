#!/usr/bin/env python3
"""
UserPromptSubmit hook — capture prompts containing memory-intent triggers.

Appends flagged prompts to memorize-inbox.md so the next session surfaces them
for review and promotion to proper memory files. Zero LLM cost on the hot path.

This is the "memorize-inbox" pattern from the agentic-workspace design study.
Separates memory CAPTURE from memory ACTION: the hook captures intent
deterministically, a separate slash command (/memorize) processes the inbox
later.

Input: JSON on stdin from Claude Code:
  {"session_id": "...", "transcript_path": "...", "cwd": "...",
   "hook_event_name": "UserPromptSubmit", "prompt": "..."}

Exit 0 always — must not block prompt submission.

Configure via .claude/settings.json — see examples/hooks/settings.example.json.

Override the inbox path via environment variable AGENTIC_MEMORIZE_INBOX
(default: ./.agents/agent-memory/shared/memorize-inbox.md relative to cwd).
"""
import datetime
import json
import os
import sys
from pathlib import Path

# Default inbox path (override with AGENTIC_MEMORIZE_INBOX env var).
DEFAULT_INBOX = Path.cwd() / ".agents" / "agent-memory" / "shared" / "memorize-inbox.md"
INBOX = Path(os.environ.get("AGENTIC_MEMORIZE_INBOX", str(DEFAULT_INBOX)))

# Phrases that signal the user wants something remembered, captured as a rule,
# or treated as a behavior change. Tune to your domain.
TRIGGERS = [
    "remember this",
    "remember that",
    "don't forget",
    "save to memory",
    "save this to",
    "save that to",
    "from now on",
    "going forward",
    "next time",
    "stop doing",
    "never do",
    "don't ever",
    "always do",
    "whenever i",
    "whenever you",
    "make sure you",
    "make sure to",
]

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

prompt = str(data.get("prompt", "")).strip()
if not prompt:
    sys.exit(0)

lower = prompt.lower()
hits = [t for t in TRIGGERS if t in lower]
if not hits:
    sys.exit(0)

ts = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
session = data.get("session_id", "")[:8]

INBOX.parent.mkdir(parents=True, exist_ok=True)
if not INBOX.exists():
    INBOX.write_text(
        "# Memorize Inbox\n\n"
        "User prompts flagged by UserPromptSubmit hook as containing memory-intent\n"
        "language. At each session start, review these and promote worthy items\n"
        "into proper memory files (feedback_*.md, project_*.md, user_*.md, reference_*.md).\n"
        "Delete entries after processing.\n\n"
        "---\n\n"
    )

entry = (
    f"## [{ts}] session={session} triggers={','.join(hits)}\n\n"
    f"> {prompt}\n\n"
    f"---\n\n"
)
with INBOX.open("a") as f:
    f.write(entry)

sys.exit(0)
