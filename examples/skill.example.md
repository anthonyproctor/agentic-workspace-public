# Example: Premarket Brief Skill

This is a sanitized example of a production skill in the workspace. The actual skill runs daily before market open and writes a brief to file, emailed via a `Stop` hook. This version is generalized to show the pattern without including any specific account data, ticker list, or personal context.

## File location

Skills live at `.claude/skills/<name>.md` or `.agents/commands/<name>.md` (symlinked, depending on your Claude Code version). The file is the slash-command prompt. The filename is the slash command: this file would be invoked as `/premarket`.

## The pattern

Every skill in this workspace follows the same shape:

1. **Intent header** (1 line, what the skill does)
2. **Data sources** (numbered list of MCP tool calls + memory file reads, in execution order)
3. **Analysis rules** (what to synthesize, what thresholds trigger alerts)
4. **Output format** (exact structure of the brief, so the agent's output is consistent)
5. **Side effects** (any writes to memory, any files that trigger downstream hooks)

---

## Example skill content

```markdown
# /premarket

Run the full premarket intelligence brief. Today's date: use current date.

## Data sources (run in parallel where independent)

1. `mcp__intelligence__run_premarket_intelligence` — your watchlist tickers
2. `mcp__intelligence__get_options_flow` — held positions
3. `mcp__broker__get_portfolio_snapshot` — current positions, cash, allocation
4. `mcp__broker__get_open_orders` — GTC orders still live
5. `mcp__intelligence__get_intraday_technicals` — 5-min RSI, MACD, VWAP for watchlist
6. `mcp__intelligence__search_market_news` — "premarket [today's date] [sector keywords]"
7. `mcp__intelligence__get_insider_trades` — held positions
8. `mcp__intelligence__get_earnings_calendar` — next 5 trading days

## Memory reads

- `agent-memory/portfolio/regime-state.md` (current market regime band)
- `agent-memory/portfolio/watchlist.md` (entry triggers, stop levels)
- `agent-memory/portfolio/trade-journal.md` (open positions, cost basis, plan)
- `structured-facts.json > investments.positions` (canonical position data)

## Analysis rules

- If futures gap > 1%: run extended news search for catalyst
- If options flow shows unusual put/call on held position: flag in brief
- If earnings within 5 days on held position: flag in brief with expected move
- If watchlist ticker crosses entry trigger premarket: escalate to top of brief
- Cross-check portfolio snapshot against trade-journal.md open positions list. Flag mismatches.

## Output format

Write brief to: `scratch/briefs/premarket-YYYY-MM-DD.md`

Structure:

```
# Premarket Brief YYYY-MM-DD

## One-line regime call
[current band + any change from yesterday]

## Market context
[futures, pre-market SPY/QQQ, overnight news, sector rotation signal]

## Held positions
[Table: Ticker | Cost basis | Current | P&L | RSI | MACD | Today's action]

## Watchlist triggers
[Any ticker that crossed an entry, stop, or thesis level overnight]

## Earnings this week
[Table: Date | Ticker | Time | Expected move | Position size]

## Actions for today
[Numbered list, concrete: "Place GTC limit buy on X at $Y" / "Trim Z if it hits $A"]
```

## Side effects

- Writes brief to `scratch/briefs/premarket-YYYY-MM-DD.md`
- The `Stop` hook on brief-write paths detects this and emails the brief via SMTP
- Writes one-line summary to `agent-memory/shared/event-log.md` with ALERT or INFO tag
```

---

## What this skill demonstrates

**Separation of concerns.** The skill does not email the brief. It writes the brief to a known path, and a separate `Stop` hook detects the write and handles email. The skill does one thing.

**Explicit data-source ordering.** The numbered list tells the model exactly what to fetch and in what order. No guessing, no "check whatever seems relevant."

**Memory-augmented synthesis.** The skill reads trade journal and watchlist memory files BEFORE making the call, so the brief reflects the user's actual plan, not generic market commentary.

**Structured output.** The brief is a markdown document with a stable structure. Downstream tools (email formatter, weekly rollup, etc.) can parse it deterministically.

**Self-documented rules.** Analysis rules are in the skill, not hidden in the model's training. When a rule changes ("flag if earnings within 5 days" should be 7 days), I edit the skill.

---

## How to adapt this to your workspace

1. Rename to whatever daily-brief pattern you want (`/daily`, `/briefing`, `/rundown`, etc.)
2. Swap MCP tool names for the ones you actually have
3. Swap memory paths for your memory tree
4. Rewrite analysis rules for your domain (not limited to trading, this pattern works for morning news brief, sprint standup prep, daily ops review, etc.)
5. Wire the `Stop` hook separately (see `docs/feedback-file-pattern.md` for the hook composition pattern)

The shape transfers. The content is yours.
