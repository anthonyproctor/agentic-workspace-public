# Agentic Workspace

A design study in single-user AI operations. Built on [Claude Code](https://www.anthropic.com/claude-code), MCP, and a file-based memory architecture.

Not a framework. Not a product. A working system that runs daily on one laptop, documented as a set of design patterns other agentic builders can steal.

---

## TL;DR

This repository showcases the architectural patterns behind a production single-user AI operations system. It is not the system itself. The actual system runs privately on a laptop and orchestrates dozens of daily tasks across finance, research, career, writing, and personal operations through Claude Code, MCP servers, file-based memory, and event-driven hooks.

What is here:

- The skill and hook patterns that make the system run
- The memory architecture and why it is file-based instead of vector-DB-first
- The 6 design patterns I believe are novel contributions to the agentic workspace space
- Sanitized example scripts for multi-source data pipelines (job search, market data, etc.)
- The reasoning behind each design choice, including the tradeoffs I got wrong at first

What is not here: any personal data. No memory content, no account credentials, no resumes, no tax or financial records. The entire private state of my actual workspace stays on my machine. This repository is a design study of the system, not a clone of it.

---

## Why this exists

Most public writing about agentic AI falls into two buckets. The first bucket is framework builders describing how their framework would work if someone used it. The second bucket is enthusiasts posting screenshots of one-shot prompts.

The gap is writing from operators: people who actually run agentic systems daily, hit the rough edges, and develop patterns that outlast their first use case.

I have run this system daily for months. It has made and lost real money in live trading. It drafts my emails. It reminds me when a memory it holds is older than the ground truth and should not be trusted. It catches itself when it is about to violate a rule I wrote down three sessions ago. It supervises five MCP servers with crash recovery. When I tell it to remember something, the memory is saved immediately by a hook I cannot override.

I did not plan to build any of that. Each piece came from a failure mode I hit and wanted to eliminate permanently. This repository documents the patterns that survived.

---

## Architecture at a glance

```
+--------------------------------------------------------------+
|                    Claude Code (Opus 4.7)                    |
|  ------------------------------------------------------------|
|  Slash commands  |  Subagents  |  Hooks  |  Plan/Task tools  |
+------+-------------+-----------+---------+---------------+---+
       |             |           |                         |
       v             v           v                         v
+-------------+ +----------+ +--------------+  +-------------------+
|  .claude/   | | Agent    | | UserPrompt   |  | MCP servers (5)   |
|  skills/    | | brains / | | Submit hook, |  | - intelligence    |
|  (slash cmd | | memory   | | StopHook,    |  | - vector-memory   |
|   prompts)  | | files    | | etc.         |  | - gmail           |
+------+------+ +----+-----+ +------+-------+  | - alpaca          |
       |             |              |          | - (others)        |
       v             v              v          +---------+---------+
+-------------------------------------+                  |
|  File-based memory (no DB)          |                  v
|  ---------------------------------- |   +------------------------+
|  - MEMORY.md (auto-loaded context)  |   | External services       |
|  - feedback_*.md (durable rules)    |   | (broker APIs, Gmail,    |
|  - project_*.md (live state)        |   |  market data, email)    |
|  - agent-memory/<agent>/* (per      |   +------------------------+
|    agent domain knowledge)          |
|  - structured-facts.json (canonical |
|    numbers)                         |
+-------------------------------------+
```

The system composes four Claude Code primitives (slash commands, subagents, hooks, plan/task tools) against a file-based memory layer and a small set of MCP servers. No database. No framework. Just files, Python scripts, and Claude Code conventions.

---

## Six patterns worth stealing

### 1. File-based memory over vector-first

Most agentic workspace tutorials reach for a vector DB on day one. I tried that. It produced two problems: I could not easily audit what the agent remembered, and retrieval quality was worse than a well-structured markdown file with a reading-order convention at the top.

My memory layer is a tree of markdown files with frontmatter, plus one canonical JSON file for numbers. The top-level `MEMORY.md` is auto-loaded into every session and acts as an index and a set of reading-order rules for the model to follow. Example: "for any specific dollar amount, read `structured-facts.json` first; if the number is not there, do not guess, ask."

Vector memory still exists, served by an MCP server, for the cases where the question is genuinely semantic (`find notes about X I wrote weeks ago`). It is the second pass, not the first.

**The insight:** most agentic memory problems are retrieval-order problems, not retrieval-accuracy problems. A reading-order convention at the top of `MEMORY.md` solves 80% of retrieval without a single embedding call.

### 2. Staleness linter for memory

Memory files go stale. Portfolio balances change. Tax estimates get updated. A project that was urgent last week is shipped.

The staleness linter is a Python script that walks the memory tree, parses frontmatter for `last_verified` timestamps and freshness rules, and produces a `staleness-report.md` classifying each file as FRESH, STALE, or EXPIRED. The top-level `MEMORY.md` instructs the model to read the staleness report at session start and never trust a STALE file without re-verifying against source.

Example freshness rule in frontmatter:

```yaml
---
name: Credit Card Strategy 2026
type: project
freshness: 30d
last_verified: 2026-04-20
---
```

Result: I can write aggressive notes about current state without worrying the model will cite them as ground truth in six weeks. Staleness is a first-class property of every memory file.

### 3. Memorize-inbox (hook-driven memory capture)

When a user says "remember this" or "from now on when X" mid-conversation, a `UserPromptSubmit` hook runs a classifier over the incoming prompt. If the classifier detects memory intent, the prompt is appended to a `memorize-inbox.md` file with a timestamp and the session context.

The model does not have to decide in real time whether to save memory. It just has to act on the conversation. Memory-intent capture is the hook's job, and a separate `/memorize` slash command processes the inbox later, promoting each entry to a proper memory file (user, feedback, project, reference type).

**The insight:** agentic systems that ask the model to both answer AND remember in the same turn produce degraded answers. Separate the capture loop from the action loop with a hook.

### 4. MCP supervisor for crash recovery

MCP servers crash. I have seen mine die for reasons ranging from token expiry to memory leaks in third-party libraries to upstream API throttling. When an MCP server dies mid-session, Claude Code's tool calls fail mysteriously and the session becomes unusable.

The MCP supervisor is a bash script wrapper that starts each MCP server as a child process, watches for exit, restarts up to N times with exponential backoff, and logs every crash to a `crashes.log` file for later forensics. The servers it wraps are unchanged. The supervisor is 40 lines of bash.

**The insight:** agentic systems in production need process supervision the same way web servers do. Treat MCP servers as services, not as in-process libraries.

### 5. Skill + hook + subagent composition

Claude Code gives you four primitives: slash commands (user-invoked), subagents (parallelizable workers with their own context), hooks (event-driven shell commands), and plan/task tools (state). The most valuable systems compose all four.

Example composition from this workspace:

- A slash command `/premarket` invokes a `premarket-briefing` subagent.
- The subagent pulls live market data via MCP, writes a brief to a file, and returns a summary.
- A `Stop` hook detects the brief was written and emails it via SMTP.
- A `UserPromptSubmit` hook on the next session start loads the brief into context.

Each primitive does one thing. The composition is where the leverage is.

**The insight:** do not try to cram everything into the main model's context. Use subagents for parallel work you want out of your context window, hooks for behaviors you want the harness (not the model) to enforce, and skills for user-invoked entry points.

### 6. Feedback files as durable behavior rules

When the model makes a mistake I want it to stop making, I write a `feedback_<topic>.md` file with the rule, the reasoning, and the specific failure case that produced the rule. The top-level `MEMORY.md` indexes every feedback file and instructs the model to read the relevant one before acting in that domain.

Example feedback files from this system:

- `feedback_cite_source_before_number.md` (never state a dollar amount without citing the source file)
- `feedback_no_engineer_roles.md` (for career agent, explicit title family filter)
- `feedback_vet_technical_bar_before_recommending.md` (lessons from applying to a role whose screener question auto-rejected me)
- `feedback_two_source_tax_verification.md` (never assert a tax position without two independent sources agreeing)

Each feedback file includes a violation log. When I catch the model repeating a mistake a rule was meant to prevent, I append the violation to the log with a date. Over time, the log is a forcing function: if the same rule is violated three times, the rule itself needs to be rewritten to be harder to rationalize around.

**The insight:** agent behavior rules that live only in prompts decay across sessions. Durable behavior rules live in files the model is instructed to read before acting, and those files have violation logs the model can see.

---

## Repository tour

### `examples/skills/`
Slash-command prompts. Each file is a reusable workflow the user invokes by typing `/<name>`. Sanitized examples in this repo:

- `premarket.example.md` - bookend skill for morning market data and watchlist review
- `post-market.example.md` - bookend skill for end-of-day attribution and learning-loop journal writes

The pair illustrates the **bookend-skill pattern**: start-of-day prepares, end-of-day attributes outcomes and writes the compounding journal entries. Tickers, accounts, and broker references are all sanitized to placeholders.

### `examples/hooks/`
Event-driven shell commands wired to Claude Code lifecycle events.

- `prompt_trigger_capture.py` - UserPromptSubmit hook implementing the **memorize-inbox pattern**: detects memory-intent phrases ("remember this", "from now on", "stop doing X") in user prompts and appends them to a deferred inbox for later promotion via `/memorize`. Zero LLM cost on the hot path. Separates memory capture from memory action.
- `settings.example.json` - example `.claude/settings.json` showing how to wire SessionStart, SessionEnd, and UserPromptSubmit hooks together.

### `scripts/`
Python utilities called by skills, hooks, or directly.

- `memory_staleness_linter.py` - the staleness pattern, fully generic
- `mcp-supervisor.sh` - the MCP supervisor wrapper for MCP crash recovery
- `check_mcp_health.py` - periodic MCP server health checks

All scripts with external API calls use placeholder credentials. Replace with your own to run.

### `.mcp.example.json`
MCP server configuration template with placeholder servers. Five servers in the actual system (intelligence, vector-memory, gmail, broker, market-data). The template shows the wrapping and timeout conventions I use.

### `docs/`
Longer-form design docs on specific patterns. These are the patterns above, expanded.

---

## What I learned that I did not expect

**Files beat databases for single-user agentic systems.** Every time I reached for a database, I regretted it. Files are inspectable, diff-able, git-friendly, and human-editable in a pinch. The agent can grep them. They survive refactors. Databases lock you into an ORM.

**Hooks are underrated.** The Claude Code hook system lets you enforce behaviors the model cannot override. If you want deterministic memory capture, deterministic log flushing, or deterministic any-guarantee, hooks are the answer. The model does not touch them.

**Subagents let you keep your main context lean.** Offloading research-heavy work to a subagent with its own context budget means my main session does not get polluted by 40K tokens of search results. Subagents report back with summaries.

**Feedback files with violation logs are the highest-leverage debugging tool.** When I started logging violations in the rule file itself, I caught patterns I had been missing: a specific rule had been violated three times, all in sessions where I had not re-read the file. The log was the forcing function to make the rule harder to miss.

**You cannot debug what you cannot see.** Every hook writes to a log file. Every MCP server logs crashes. Every agent decision that involves memory writes to a decision trail. The system is observable because if it were not, I would not trust it with real money or real stakes.

---

## What is not in this repository

- Agent memory content (all of it is personal)
- Financial data, tax documents, account credentials
- Resumes, cover letters, drafts
- HOA or legal documents
- Calendar events, personal TODOs
- Any personally identifying information beyond what is in this README

The actual workspace is ~2.3 GB. This public repo is maybe 20 MB of patterns, prompts, and scripts. That ratio (roughly 99% private data to 1% reusable architecture) is worth sitting with. Agentic systems accumulate context. Most of what makes them useful over time is the context, not the architecture. The architecture is copy-able. The context is yours.

---

## Try it yourself

Clone the repo, install Claude Code, copy `.mcp.example.json` to `.mcp.json`, fill in your credentials, and run. The skills will work out of the box. The MCP servers need your own API keys. The memory tree will be empty until you populate it (which happens naturally as you use the system).

```bash
git clone https://github.com/anthonyproctor/agentic-workspace-public.git
cd agentic-workspace-public
cp .mcp.example.json .mcp.json
# edit .mcp.json with your credentials
claude
```

First session, type `/start` to initialize the memory tree with a template. From there, the system grows with your use.

---

## Open questions I have not solved yet

- **Memory pruning at scale.** My memory tree is currently ~200 files. At 2000, I will need a compaction strategy. Not solved.
- **Multi-user memory.** This system is single-user by design. Adapting it to a team requires rethinking the reading-order conventions. Not attempted.
- **Cross-session learning.** Feedback files are durable, but the model does not automatically learn that the same mistake is being made. The violation log is a human-maintained signal. Could be automated.
- **Evaluation harness.** There is no test suite for agent behavior. For single-user, that has been fine. For anything with multiple users, a behavior test suite would be necessary.

---

## License

MIT. Steal freely. Credit appreciated but not required.

If you build on any of these patterns, I would like to hear about it. Open an issue or a PR.

---

## About the author

Anthony J. Proctor. Denver, CO. Enterprise technology operator, program delivery practitioner, and agentic systems builder. Reach me via [LinkedIn](https://linkedin.com/in/anthonyproctor).
