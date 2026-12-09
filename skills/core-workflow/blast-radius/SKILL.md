---
name: blast-radius
description: Use only when explicitly invoked via /blast-radius to find what a change could break outside the diff and prove the key safety invariant by running real code.
disable-model-invocation: true
---

# Blast Radius

Find what a change could break outside the diff before it ships. Companion to `/how` (runtime flow) and `/why` (history).

Listing grep callers is not the job—the job is the breakage grep misses, paired with runnable proof.

## Proof Ladder

A plausible-sounding writeup is not proof. Push each safety-critical fact as far down this ladder as is cheap, and state which level you reached:

1. Asserted without citation *(not acceptable as proof)*
2. Cited real `file:line` or library source
3. Walked the failure path step-by-step showing the bad case cannot reach
4. Executed a small script or test against the real code/library that fails loud if wrong
5. Reproduced in the running app

Aim for level 4 whenever feasible.

## Steps

1. **Read the change thoroughly:** Inspect the full diff, commits, and symbols added, modified, or deleted—including implicit behavioral shifts the diff does not spell out.
2. **Identify the load-bearing safety fact:** Most risky-looking changes are safe because of one or two core facts (e.g., *"this path only runs after X is initialized"*). Focus here first.
3. **Look where grep stops:** Read pinned library source if relevant, check lifecycle/ordering (async, teardown, hooks), and trace non-symbol contracts (JSON/wire formats, DB columns, config files, feature flags, cross-process consumers).
4. **Prove the core fact:** Run a targeted script or test calling the real code and capture its output verbatim.
5. **Assess risks honestly:** Separate confirmed risks (likelihood, impact, `file:line`, repro/check) from checked-and-cleared items. Never fabricate a caller or API.

## Output Format

Keep the reply direct, plain, and grounded in cited code:
- **What it does:** Actual behavior change, including non-obvious effects.
- **Core safety fact:** State it, the proof level reached (1–5), and pasted output (or mark `unproven`).
- **Risks:** How it breaks, `file:line`, likelihood/severity, and proof/repro.
- **Cleared:** What you checked and why it is safe.
- **Before you merge:** Cheapest test or script that locks down the real risk.
