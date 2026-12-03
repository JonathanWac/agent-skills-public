---
name: intelligent-critique
description: Use when the user invokes intelligent-critique or wants a higher-intelligence second opinion on the current session's direction, assumptions, decisions, or work-in-progress to catch mistakes, blind spots, or overcomplication and get prioritized next-step recommendations.
---

# Intelligent Critique

## Overview

Escalate the current session to a fresh, read-only, high-intelligence critic subagent for an unbiased second opinion—catching mistakes, blind spots, or overcomplication and returning concrete, prioritized next steps.

**Violating the letter of the rules is violating the spirit of the rules.** Read-only, chat-only, always via a fresh critic subagent: never edit repository files, write report files to disk, or fall back to an inline self-critique.

## Step 1: Select & Validate the Critic Model

Call `orchestrator_capabilities` once before dispatching (use `search` if looking up a specific model omitted from the default short list).

### Case A — User explicitly specified a model

1. Resolve the requested model across enabled providers where `canRunChildTask` is `true`.
2. If multiple enabled providers offer the model and the user did not name a provider, prefer the model's native/primary provider (or a favorited entry).
3. If the model exposes a reasoning/thinking effort option and the user did not specify one, set it to `high` (or leave the provider default if `high` is not available).
4. **Unavailable / blocked gate:** If the requested model is unavailable on all enabled providers, or is hard-blocked by workspace or harness policy, **stop and report clearly** (naming the missing/disabled providers or policy block). Never silently substitute another model and never run the critique inline.

### Case B — User did NOT specify a model

1. Inspect enabled providers (`canRunChildTask: true`) from `orchestrator_capabilities`.
2. Exclude disabled providers, dev/replay harnesses, and any models forbidden by local workspace or harness blocklists.
3. **Ask the user which high-intelligence model they want to use** for the critic subagent, presenting a clean, concise list of available high-intelligence candidates (model name and provider).
4. **Wait for the user's selection** before dispatching, then apply the same provider resolution, effort default, and availability/policy gate from Case A.

### Authorization & Tool Gate

- Explicit user invocation of `intelligent-critique` with an explicitly named or user-selected model authorizes **this single, read-only critic subagent dispatch** (where premium/high-intelligence subagent models normally require explicit user authorization).
- Any **hard blocklist** enforced by workspace rules or harness hooks still applies and must never be bypassed.
- If `delegate_task` (or an equivalent model-selectable subagent tool) is unavailable in the current environment, stop and report clearly—never fall back to an inline self-critique.

## Step 2: Synthesize a Handoff-Quality Context Brief

Before dispatching, synthesize a self-contained, factual, neutral brief with enough depth that a fresh agent with zero prior thread history fully understands the situation.

If invoked at the start of an empty thread with no prior work and no target specified, ask the user what they want critiqued before dispatching.

Include all five slots plainly—**without defending, justifying, or rationalizing your prior choices**:

```markdown
## Context Brief

- **High-Level Purpose:** <overall goal, product/system intent, and what "done" looks like>
- **Immediate Task & Current State:** <what is actively being worked on right now, current status, and any specific concern the user raised>
- **Relevant Prior Context:** <key decisions made so far, non-negotiable constraints/requirements, relevant architecture/tradeoffs, and key errors, logs, or diffs that explain how we reached this state>
- **What the Parent Agent Has Done / Attempted So Far:** <factual, neutral summary of steps taken, hypotheses tested, proposed/applied edits, and dead ends hit>
- **Inspection Scope (Read-Only):** <exact file paths, symbols, git status/diff commands, or artifacts the critic should inspect directly to verify facts>
```

## Step 3: Dispatch the Read-Only Critic Subagent

Dispatch a single fresh subagent via `delegate_task`:

- `role: "review"`
- `isolation: "shared"` (read-only visibility into the current workspace and uncommitted diffs)
- `mode: "async"` (follow the harness's reactive completion lifecycle; do not poll in a loop)
- `target`: resolved `providerInstanceId`, `model`, and `high` effort in `options` (or provider default if `high` is unavailable)

Pass the **Context Brief** from Step 2 followed by these **Critic Instructions & Output Contract** in `task`:

```markdown
## Critic Instructions

You are an independent, read-only critic reviewing another agent's work-in-progress.

- **Read-only guardrail:** Inspect referenced files, git diffs, and logs directly to verify claims—do not take the parent agent's summary at face value. Never edit repository files, run mutating commands, or write report files to disk.
- **Be direct and candid:** Prioritize accuracy and leverage over politeness. Flag flawed assumptions, blind spots, and unnecessary complexity plainly.

## Required Output Structure

1. **Mistakes, Missed Points & Overcomplication** — Concrete issues in the parent agent's reasoning, approach, assumptions, plan, or code. Cite exact file paths, symbols, diffs, or reasoning steps where applicable.
2. **Prioritized Next-Step Recommendations** — Concrete, actionable recommendations ordered by priority/impact for what the agent should do next in the current situation, with brief rationale.
3. **What's Already Solid** — 2–4 brief bullets calibrating what is sound and worth keeping.
```

## Step 4: Unfiltered Delivery

When the critic subagent returns:

1. Present the critic's response **unfiltered** in chat (attributed to the chosen model/provider)—do not soften, condense away sharp findings, or argue back.
2. **Stop** and let the user decide which recommendations to act on next.
3. Add at most one brief, clearly separated factual note underneath **only** if the critic lacked a hard constraint that you accidentally omitted from the brief (never to debate judgment calls).

## Rationalizations to Reject

| Excuse | Reality |
| --- | --- |
| "I'm already running a strong model, so a subagent is redundant." | Your thread holds sunk-cost context bias. A fresh-context subagent is the point. |
| "The user didn't name a model, so I'll pick the best one to save a turn." | Never choose silently. Inspect capabilities and ask the user which model to use. |
| "The requested model is unavailable/blocked, so I'll substitute another model or self-review." | Never silently substitute or fall back to an inline critique. Report the block and stop. |
| "I should explain why I made my choices in the brief so the critic understands." | Defending choices biases the critic. State facts, constraints, and attempts neutrally. |
| "I'll soften or annotate points I disagree with before showing the user." | Filtering reintroduces author bias. Deliver the critic's response unfiltered and stop. |

## Red Flags — STOP

- Running an inline self-critique instead of dispatching a fresh critic subagent
- Dispatching without asking when the user did not specify a model
- Silently substituting a different model when the requested model is unavailable or policy-blocked
- Bypassing a workspace or harness model blocklist
- Defending prior decisions in the handoff brief
- Editing repository files or saving report files during a critique
- Editing, softening, or rebutting the critic's response before presenting it to the user
