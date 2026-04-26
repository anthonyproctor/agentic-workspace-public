# Example: Post-Market Review Skill

This is a sanitized example of a production skill in the workspace, paired with `premarket.example.md`. The premarket skill prepares for the trading day; the post-market skill closes it out and writes the learning loop entries that compound over weeks.

The pair illustrates two important patterns:

1. **Bookend skills** — start-of-day and end-of-day skills that share data sources but produce different outputs (forward-looking brief vs. backward-looking attribution).
2. **Mandatory side effects** — the post-market skill writes to four memory files unconditionally. Skipping the writes breaks the learning loop. The skill enforces this in its own instructions.

## File location

`.claude/skills/post-market.md` or `.agents/commands/post-market.md`. Invoked as `/post-market`.

## The pattern

Every backward-looking review skill in this workspace shares a structure:

1. **Mandatory framing** — first line states why this skill cannot be skipped (the learning loop)
2. **Parallel data sources** — fire all reads in parallel; do not block on sequential calls
3. **Required attribution sections** — every observed event gets a cause
4. **Mandatory file writes** — specific memory files updated, no exceptions
5. **Forward-looking conditional** — what to do tomorrow, with full date (never "tomorrow")

---

## Example skill content

```markdown
# /post-market

Market is closed. Run the post-market review. This brief is MANDATORY.
Skipping it breaks the learning loop and degrades future decisions.

## Fire all in parallel

1. mcp__broker__get_portfolio_snapshot — EOD positions, cash, allocation
2. mcp__broker__get_open_orders — GTC orders still live
3. mcp__intelligence__get_technicals — held positions + watchlist
4. mcp__intelligence__get_options_flow — held positions (did flow confirm or deny today's move?)
5. mcp__intelligence__get_sentiment_pulse — held positions
6. mcp__intelligence__search_market_news — query: "[symbols] [sector] market close [today's date]"
7. mcp__intelligence__get_latest_price — SPY (EOD benchmark)
8. mcp__intelligence__get_macro_indicators — VIX EOD, DXY, 10Y yield, regime check

---

## Output format

Write brief to: `scratch/briefs/post-market-YYYY-MM-DD.md`

Structure:

### Scoreboard
[Table: Ticker | EOD Price | Equity | Port% | Day G/L% | Total G/L% | RSI | MACD | BB% | Vol vs avg | Note]
[Include Cash row, Total row, SPY benchmark row]
[Bold any position that moved more than 2% on the day]

### Why did it move
[REQUIRED — attribute every significant move to a cause:]
- Broad market direction
- Sector rotation
- Name-specific catalyst (earnings, analyst, news, options expiry, insider)
- Macro event (CPI, Fed speak, tariff headline)
[Cannot say "market moved" without identifying WHY. This is the learning loop.]

### Options flow confirmation
[Did flow align with the price move? If flow was bullish and price fell, something overrode it, flag it.]

### Regime check
[VIX EOD vs morning, any band crossing, update regime-state.md if yes]

### Technical changes
[RSI/MACD shifts worth noting. Only flag meaningful changes, not every tick.]

### Watchlist update
[Names that moved toward or away from entry criteria]

### Open orders status
[GTC orders: did any come within 2% of fill? Adjust if warranted.]

### Next trading day setup, [compute full date, never say "tomorrow"]
[What matters: earnings, macro events, ex-divs, planned orders]
[Specific conditional: "If X happens, do Y at open on [full date]"]

---

## Mandatory file writes (do all, no exceptions)

After outputting the brief, update:

1. `agent-memory/portfolio/alpha-log.md`
   Append: date, portfolio equity, return%, benchmark close, benchmark return%,
   daily alpha, cumulative alpha, one-line "why"

2. `agent-memory/shared/trading-plan.md`
   Append any fills. Update open position status.

3. `agent-memory/portfolio/regime-state.md`
   If VIX, market trend, or credit spreads shifted since morning, log transition.

4. `agent-memory/portfolio/trade-journal.md`
   Update open positions with today's close price and technical status.
   Close any sold positions with P&L, thesis outcome, and lesson learned.

**If any save is skipped: next session must complete it before any other action.**

---

## Rules

- Primary data source is your broker MCP. Do not pull alternate sources for portfolio data.
- If portfolio_snapshot fails, STOP and report error. Do not continue.
- Always show cumulative alpha from inception date.
- Flag if rolling 7-day alpha is negative — triggers mandatory strategy review next session.
- Never say "tomorrow" — always compute and state the next trading date.
- The "Why did it move" section is not optional. Every position move gets attributed.
```

---

## What this skill demonstrates

**Skill as forcing function.** "This brief is MANDATORY" sets the contract upfront. The model sees that text every time the skill runs and treats the workflow as load-bearing.

**Mandatory writes ARE the value.** The brief itself is consumable output. The four memory writes are the compounding asset. After 100 sessions, the alpha-log + trade-journal + regime-state become the dataset that drives future decisions. Skipping writes for one session breaks the chain. The skill says so explicitly.

**Attribution as the learning loop.** Every position move gets a cause. Over time, "why did it move" sections become a corpus the agent can reason over: "this name has historically moved on macro events, not company-specific news; today's news-driven move is unusual." Without forced attribution, the corpus is just price prints.

**Date discipline.** "Never say tomorrow, always compute the next trading date" — small rule, prevents a class of confusing summaries when reading old briefs back in a future session.

**Composition with hooks.** A `Stop` hook detects the brief was written and emails it. A `SessionStart` hook on the next session loads the latest brief into context. The skill itself only writes the file, knows nothing about email or context-loading. Each layer does one thing.

---

## How to adapt this to your workspace

1. Rename to whatever bookend pattern fits your domain (`/standup`, `/end-of-day`, `/sprint-review`, `/incident-postmortem`).
2. Swap MCP tool names for what you actually have.
3. Swap memory paths for your tree.
4. Identify YOUR equivalent of the "alpha log" — the metric you want compounding entries on.
5. Define the mandatory write contract. Make it specific. Audit yourself when you skip.

The shape transfers. The metric is yours.
