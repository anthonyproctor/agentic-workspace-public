# Memory Architecture

This document describes the file-based memory layer used in this workspace and why it is file-based first, vector-DB second.

## The reading-order principle

The single most important convention in the memory layer is **reading order**. Not what the model remembers, but what it reads first.

Every memory file has a purpose. Every purpose has a preferred entry point. The top-level `MEMORY.md` is a reading-order map that tells the model: "for questions about X, read A, then B, then C. For questions about Y, read D." The model does not guess which file is relevant. The convention tells it.

Example reading order from the top-level `MEMORY.md`:

```
For any "what needs to be done / what's due / what's urgent" question:
  1. shared/TODO_PERSONAL.md (household todos, not in git)
  2. shared/operational-calendar.md
  3. bill-schedule.md
  4. shared/event-log.md (active ALERTs and unresolved DECISIONs)

For any specific fact (balance, rate, date, contact, account):
  documents/Finances/structured-facts.json FIRST.
  If it is not there, it does not exist yet. Add it.

For tax LIABILITY PROJECTION ("what should Q2 be"):
  1. actual prior-year returns (PDF) FIRST
  2. spouse's prior-year return when available
  3. Only then project the current year using MFJ safe-harbor math
  4. Never use agent MEMORY.md income summaries alone, they mix actuals with projections
```

This pattern collapses the "which memory should I use" question into "follow the reading order for this question type."

## Why files beat vector DBs for single-user agentic systems

I tried vector-first. It produced three problems:

1. **Low auditability.** When the agent recalled "facts" about my portfolio, I could not easily verify what in the embedding space produced that recall. Was it the correct note or a near-neighbor that happened to cluster close?
2. **Retrieval order opacity.** The model decides which chunks to cite. I cannot enforce "always check X before Y" in a vector store without ugly prompt hacks.
3. **Edit friction.** Updating a fact in a vector DB requires a re-embedding workflow. Updating a fact in a markdown file is `nano memory.md`.

Files fix all three. They are inspectable, diff-able, git-friendly, and human-editable. The reading-order convention in `MEMORY.md` gives me the one thing vector DBs gave me (retrieval) without the costs.

Vector memory still exists in this workspace, served by an MCP server. It is the fallback for genuinely semantic questions (`find notes about X I wrote weeks ago`). It is the second pass, not the first.

## Memory file tiers

The workspace uses five tiers of memory, each with its own conventions:

| Tier | Location | Purpose | Frontmatter required? |
|---|---|---|---|
| 1. Behavior rules | top-level `MEMORY.md` | Reading-order map + durable behavior overrides | No (the index) |
| 2. Domain analysis | `.agents/agent-memory/<agent>/*.md` | Per-agent knowledge, project state, feedback logs | Yes |
| 3. Feedback files | `feedback_<topic>.md` (Tier 1 or 2 location) | Durable behavior rules with violation logs | Yes |
| 4. Session state | `shared/session-brief.md`, `shared/event-log.md` | Active TODOs, ALERTs, current-cycle numbers | Yes |
| 5. Canonical numbers | `documents/Finances/structured-facts.json` | Single source of truth for balances, rates, dates | N/A (JSON schema) |

Tier 5 is the unusual one. Any specific dollar amount, account number, rate, or named contact lives in ONE file (`structured-facts.json`) and nowhere else. Every other memory file that needs to cite a number links to the JSON path, not the number itself. This prevents the "stale number in five places" failure mode.

## Frontmatter schema

Tier 2 and 3 memory files require YAML frontmatter:

```yaml
---
name: Short descriptive name
description: One-line purpose (used for vector-memory indexing and agent discovery)
type: user | feedback | project | reference | analysis
as_of_date: 2026-04-24
stale_after_days: 30          # or "inherit" to use type default
review_cadence: monthly        # monthly | quarterly | event-driven
supersedes: path/to/old-file.md  # optional
superseded_by: path/to/new-file.md  # optional
---
```

The `as_of_date` and `stale_after_days` fields are consumed by the staleness linter (see `scripts/memory_staleness_linter.py`) to produce a FRESH / EXPIRING_SOON / STALE / UNTRACKED classification at session start.

Type-specific defaults for `stale_after_days`:

- `user` (profile, preferences): 180 days
- `feedback` (behavior rules): no expiry (rules do not go stale, they get superseded)
- `project` (active initiative): 30 days
- `reference` (external link / pointer): 90 days
- `analysis` (point-in-time research): 14 days

## Staleness as a first-class property

Memory goes stale. Portfolio balances shift. Tax positions change. A "current" project two weeks ago is shipped.

The staleness linter walks the memory tree, parses frontmatter, classifies each file against its freshness rule, and writes a `staleness-report.md` at a known path. The top-level `MEMORY.md` tells the model to read the staleness report at session start and never trust a STALE file without re-verifying against source.

The report looks like:

```
# Memory Staleness Report
Generated: 2026-04-24

## STALE (re-verify before trusting)
- cpa-strategy-copilot/quarterly-tax-worksheet.md (60 days old, expires after 30)
- portfolio-strategist/regime-state.md (45 days old, expires after 14)

## EXPIRING_SOON (plan to refresh)
- career-scout-copilot/anthropic-intel.md (22 days old, expires after 30)

## UNTRACKED (no as_of_date, add frontmatter)
- (none)

## FRESH
- 47 files
```

Result: the agent knows when to trust memory and when to re-verify. I can write aggressive, time-sensitive notes without worrying they will be cited as ground truth six weeks later.

## Open questions

- **Pruning at scale.** Current memory tree is ~200 files. At 2000, I will need compaction (archive → summary). Not implemented.
- **Cross-agent memory.** Each agent's memory is scoped to its directory. Shared memory lives in `shared/`. A future tier could be "inter-agent broadcast" for facts every agent needs (e.g., a new allergy diagnosis affects both health and meal-planning agents).
- **Automated promotion from memorize-inbox.** The inbox captures memory intent via a hook, but promotion to a proper tier still requires a `/memorize` slash command. Could be fully automated for low-risk categories.
