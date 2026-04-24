# Feedback File Pattern

## What it is

A `feedback_<topic>.md` file is a durable behavior rule. When the agent makes a mistake I want it to stop making, I write the rule here. The rule gets indexed in the top-level `MEMORY.md` so the agent reads it before acting in that domain.

Feedback files are NOT prompt engineering. Prompts decay across sessions. Feedback files persist, get loaded via the reading-order convention, and accumulate violation logs that make them self-reinforcing.

## Schema

```markdown
---
name: Short descriptive name of the rule
description: One-line summary of the rule and why it exists
type: feedback
---

## The rule

Single clear sentence or short paragraph. What the agent must do or must not do.

## Why

The reasoning. Usually references a specific failure case. Without the why, the rule gets rationalized around when it does not match a surface pattern.

## How to apply

Specific cases. What to include, what to exclude, boundary examples. This is the operational section.

## Violation log

- 2026-04-23: [specific violation]. Root cause: [what went wrong]. Action taken: [what changed].
- 2026-04-24: [repeat violation]. Root cause: [why did the rule not stop it this time?]. Rule strengthened: [what changed in the rule].
```

## Why the violation log matters

Rules without a violation log are advisory. Rules with one are operational.

When I catch the agent breaking a rule, I append the violation to the log with:

1. The date
2. The specific failure (what was attempted, why it violated the rule)
3. The root cause (why the rule did not stop the behavior this time)
4. The action taken (was the rule strengthened? Was an example added? Was a new blocklist term added?)

The log is a forcing function. If a rule gets violated three times, the rule itself is too easy to rationalize around and needs to be rewritten harder. The log surfaces that pattern before I would have noticed it manually.

## Example: a real feedback file

This is an anonymized version of a feedback file from my workspace, showing the pattern in practice.

```markdown
---
name: No engineer-titled roles for career recommendations
description: Do not surface Sales Engineer, Solutions Engineer, or Solutions Architect (presales) roles. Title screens recruiters. User is not in that title family.
type: feedback
---

## The rule

When building ranked lists of open roles, or recommending LinkedIn job preference titles, or
tailoring a resume, exclude any role with "Engineer" in the title or any Solutions Architect
variant where the JD describes presales responsibilities.

## Why

Recruiters screen on title, not cover letter. Regardless of JD flexibility language, an SE-titled
role goes to the SE hiring pool. The user is not in that pool. On 2026-04-23, I argued a
"Systems Engineer, Channel" role was a fit because the JD said "or equivalent experience." The
user pointed out I was cherry-picking language to justify a pay-ceiling ranking I wanted. He was
right.

## How to apply

EXCLUDE:
- Sales Engineer, Solutions Engineer, Systems Engineer, Channel SE, Pre-Sales Engineer
- Solutions Architect (any variant)
- Partner Solutions Architect
- Resident Solutions Architect
- Any role where the primary experience bar is "customer or partner facing technical role"

INCLUDE:
- Account Executive, Account Manager, Senior Account Manager
- Program Manager, Technical Program Manager, IT Program Manager
- Director, Senior Director
- Senior Consultant

## Violation log

- 2026-04-23: Ranked Palo Alto Channel Systems Engineer at #1 after a prior demotion.
  Rationalized via the JD's "similar technical role" clause. Rule written.
- 2026-04-24 (morning): Built an Elastic Senior Solutions Architect SLED package and put
  Solutions Architect + Sales Engineer as LinkedIn job-preference titles 1 and 2. Root cause:
  did not read this file before rebuilding the career top-3 structure. Rule strengthened with
  explicit PSA/Resident-SA/Applied-AI-Architect blocks.
- 2026-04-24 (afternoon): After the strengthened rule, caught the violation on the FIRST
  attempt (the Datadog PSA screen) before shipping. Log entry for pattern confirmation.
```

## Why this pattern scales

Two properties make feedback files work where prompts fail:

**Files persist across sessions.** A rule I wrote in March is still read in April. A system prompt I wrote in March was gone the moment the session ended.

**The agent reads them BEFORE acting, not during.** The reading-order convention in `MEMORY.md` puts the relevant feedback files in the model's context before it generates the action. The model is not asked to remember the rule from training. It is asked to apply a rule it just read.

## How to write one

1. Start from a real violation. Not a hypothetical.
2. Write the rule as a single clear sentence.
3. Write the why in 2-3 sentences, referencing the specific violation case.
4. Write the "how to apply" as concrete includes and excludes. Avoid soft language.
5. Start the violation log with entry zero (the original violation that produced the rule).
6. Add the file to the top-level `MEMORY.md` index with a one-line pointer.

Iterate when violations happen. A rule that gets violated three times is an under-specified rule.
