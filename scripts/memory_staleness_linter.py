#!/usr/bin/env python3
"""Memory staleness linter.

Walks .agents/agent-memory/**/*.md, parses YAML frontmatter, and flags:
  - STALE: (today - as_of_date).days > stale_after_days
  - RETIRED: superseded_by field is set
  - UNTRACKED: no as_of_date field (required on Tier 2 docs)

Writes report to .agents/agent-memory/shared/staleness-report.md.

Schema defined in .agents/agent-memory/shared/memory-routing.md.

Usage:
    python3 .agents/scripts/memory-staleness-linter.py [--quiet]

Exit code 0 always (report is informational, not a gate).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
MEMORY_DIR = WORKSPACE / ".agents" / "agent-memory"
REPORT_PATH = MEMORY_DIR / "shared" / "staleness-report.md"

# Files exempt from frontmatter requirement (infrastructure / indexes / logs)
EXEMPT = {
    "session-archive.log",
    "staleness-report.md",
    "MEMORY.md",
    "MEMORY_PERSONAL.md",
    "TODO_PERSONAL.md",
    "lineage-ledger.jsonl",
}

# Exempt directory names (anywhere in path)
EXEMPT_DIRS = {"archive", "logs"}


@dataclass
class DocInfo:
    path: Path
    relpath: str
    has_frontmatter: bool
    as_of_date: date | None
    stale_after_days: int | None
    review_cadence: str | None
    supersedes: str | None
    superseded_by: str | None
    name: str | None

    @property
    def age_days(self) -> int | None:
        if self.as_of_date is None:
            return None
        return (date.today() - self.as_of_date).days

    @property
    def status(self) -> str:
        if self.superseded_by:
            return "RETIRED"
        if not self.has_frontmatter or self.as_of_date is None:
            return "UNTRACKED"
        if self.stale_after_days is None:
            return "NO_EXPIRY"
        age = self.age_days
        if age is None:
            return "UNTRACKED"
        if age > self.stale_after_days:
            return "STALE"
        # Warn if within 20% of expiry
        if age > int(self.stale_after_days * 0.8):
            return "EXPIRING_SOON"
        return "FRESH"


def parse_frontmatter(path: Path) -> dict | None:
    """Return dict of frontmatter fields, or None if no frontmatter block."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return None

    fm = {}
    for line in lines[1:end_idx]:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_int(s: str | None) -> int | None:
    if not s:
        return None
    try:
        return int(s)
    except ValueError:
        return None


def is_exempt(path: Path) -> bool:
    if path.name in EXEMPT:
        return True
    parts = {p.lower() for p in path.parts}
    if parts & EXEMPT_DIRS:
        return True
    # Skip hidden files
    if path.name.startswith("."):
        return True
    return False


def scan() -> list[DocInfo]:
    docs = []
    for md_path in sorted(MEMORY_DIR.rglob("*.md")):
        if is_exempt(md_path):
            continue
        fm = parse_frontmatter(md_path) or {}
        has_fm = bool(fm)
        docs.append(DocInfo(
            path=md_path,
            relpath=str(md_path.relative_to(WORKSPACE)),
            has_frontmatter=has_fm,
            as_of_date=parse_date(fm.get("as_of_date")),
            stale_after_days=parse_int(fm.get("stale_after_days")),
            review_cadence=fm.get("review_cadence"),
            supersedes=fm.get("supersedes"),
            superseded_by=fm.get("superseded_by"),
            name=fm.get("name"),
        ))
    return docs


def render_report(docs: list[DocInfo]) -> str:
    today = date.today().isoformat()
    by_status: dict[str, list[DocInfo]] = {}
    for d in docs:
        by_status.setdefault(d.status, []).append(d)

    total = len(docs)
    stale = len(by_status.get("STALE", []))
    expiring = len(by_status.get("EXPIRING_SOON", []))
    untracked = len(by_status.get("UNTRACKED", []))
    retired = len(by_status.get("RETIRED", []))
    fresh = len(by_status.get("FRESH", []))

    lines = []
    lines.append(f"# Memory Staleness Report")
    lines.append("")
    lines.append(f"Generated: {today}")
    lines.append(f"Source: `.agents/scripts/memory-staleness-linter.py`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"| Status | Count |")
    lines.append(f"|---|---:|")
    lines.append(f"| 🔴 STALE (past expiry) | {stale} |")
    lines.append(f"| 🟡 EXPIRING_SOON (>80% of window) | {expiring} |")
    lines.append(f"| ⚪ UNTRACKED (no frontmatter) | {untracked} |")
    lines.append(f"| ◻️ RETIRED (superseded) | {retired} |")
    lines.append(f"| 🟢 FRESH | {fresh} |")
    lines.append(f"| **Total Tier 2 docs scanned** | **{total}** |")
    lines.append("")

    def render_section(title: str, status: str, show_age: bool = True):
        items = by_status.get(status, [])
        if not items:
            return
        lines.append(f"## {title} ({len(items)})")
        lines.append("")
        if show_age:
            lines.append("| File | Age (days) | Expiry (days) | Cadence |")
            lines.append("|---|---:|---:|---|")
            for d in sorted(items, key=lambda x: -(x.age_days or 0)):
                age = d.age_days if d.age_days is not None else "—"
                exp = d.stale_after_days if d.stale_after_days is not None else "—"
                cad = d.review_cadence or "—"
                lines.append(f"| `{d.relpath}` | {age} | {exp} | {cad} |")
        else:
            lines.append("| File | Notes |")
            lines.append("|---|---|")
            for d in sorted(items, key=lambda x: x.relpath):
                note = ""
                if d.superseded_by:
                    note = f"superseded_by: `{d.superseded_by}`"
                lines.append(f"| `{d.relpath}` | {note} |")
        lines.append("")

    render_section("🔴 STALE (action required)", "STALE", show_age=True)
    render_section("🟡 EXPIRING_SOON (review this week)", "EXPIRING_SOON", show_age=True)
    render_section("⚪ UNTRACKED (add frontmatter)", "UNTRACKED", show_age=False)
    render_section("◻️ RETIRED (candidate for removal)", "RETIRED", show_age=False)

    lines.append("## How to Act on This Report")
    lines.append("")
    lines.append("- **STALE**: Open the file, verify facts, update `as_of_date` to today OR mark `superseded_by`")
    lines.append("- **EXPIRING_SOON**: Review before it hits STALE; touch only if content is still accurate")
    lines.append("- **UNTRACKED**: Add frontmatter per schema in `shared/memory-routing.md`")
    lines.append("- **RETIRED**: If the successor is live, delete the retired file and update any inbound links")
    lines.append("")
    lines.append("Schema reference: `.agents/agent-memory/shared/memory-routing.md` → Temporal Metadata Schema")
    return "\n".join(lines) + "\n"


def main():
    quiet = "--quiet" in sys.argv
    docs = scan()
    report = render_report(docs)
    REPORT_PATH.write_text(report, encoding="utf-8")
    if not quiet:
        # Print summary to stdout for CLI visibility
        stale = sum(1 for d in docs if d.status == "STALE")
        expiring = sum(1 for d in docs if d.status == "EXPIRING_SOON")
        untracked = sum(1 for d in docs if d.status == "UNTRACKED")
        retired = sum(1 for d in docs if d.status == "RETIRED")
        total = len(docs)
        print(f"[staleness-linter] scanned {total} docs → stale={stale} expiring={expiring} untracked={untracked} retired={retired}")
        print(f"[staleness-linter] report: {REPORT_PATH.relative_to(WORKSPACE)}")


if __name__ == "__main__":
    main()
