# Execution Strategies, Modifiers & Commit Policy

## Strategies

Recommend one strategy with a one-line `strategyRationale` built from four factors: **uncertainty** (unverified assumptions), **coupling** (downstream dependency), **failure cost** (data/security/user impact), and **checkability** (incremental verifiability).

| Strategy | When to recommend | Execution & review flow |
| --- | --- | --- |
| **`Simple`** | Tiny, isolated, low-risk edit with crystal-clear acceptance criteria | Single builder assignment + required validation. **No** reviewer, **no** verifier, **no** modifiers. Lock card asks only `strategy`, `builderFamily`, and `tierPreset` (`workhorse` / `mid` / `high`). |
| **`Standard`** | Coherent plan fitting one builder assignment whose review can happen after build | Plan sanity scan → `run-start` snapshot → conditional preflight → single builder → deterministic pre-review gate → 1 plan-wide review gate (up to 3 passes) → live verification. |
| **`Checkpointed — risk boundaries`** | Coupled tasks with meaningful dependency or risk seams | Ordered milestones (task IDs, dependencies, owned files, criteria). Capture `run-start` before Milestone 1; each milestone gets its own 3-pass review gate and snapshot diff; **dispatch a new, distinctly titled builder for each milestone** via [`delegate_task`](t3-adapter.md#checkpointed-milestone-dispatch). |
| **`Checkpointed — vertical slices`** | User-visible end-to-end slices cutting across layers (e.g., "user signs up", not "DB layer") | Same sequential milestone mechanics with a fresh builder per slice. Run each slice's runnable live checks immediately after that slice passes review, before starting the next slice. |

## Modifiers (Standard & Checkpointed Only)

Single-select on the lock card: `none`, `recommended-set` (naming all resolved IDs), `probe-first`, `reproduce-first`.

| Modifier | Applies to | Recommend when | Behavior |
| --- | --- | --- | --- |
| `probe-first` | Standard, Checkpointed | Plan has 1–3 unverified load-bearing assumptions | Builder's initial assignment tests only those assumptions (no product edits; scratch under `<evidence dir>/probes/`). Returns `CONFIRMED`, `CONTRADICTED` (classify deviation; material → replan gate), or `INCONCLUSIVE` (`NEEDS_CONTEXT`). No reviewer or pass consumed. Continue on the same thread (or reset context if probe output is large). |
| `reproduce-first` | Standard, Checkpointed | Bug-fix or behavioral work | Reviewer attempts to reproduce each candidate `defect` by running code (scratch under `<evidence dir>` only). Unreproduced items downgrade to `risk` (security/architecture/missing-requirement may stay `risk` with reasoning). |
| `final-integration-review` | Checkpointed only | 3+ milestones | After the last milestone passes, dispatch a fresh reviewer on the card-named route from `config/models.json` `finalIntegrationReviewerOrder` over the **cumulative diff (`run-start → current`)**. Has its own 3-pass budget; supports optional `multi-lens-review`. |
| `capability-upgrade` | Standard, Checkpointed | Locked builder has an entry in `config/models.json` `upgradeMap` | Allows at most 1 same-family one-tier upgrade per run (see [sole-writer replacement](t3-adapter.md#sole-writer-replacement)). Never crosses families; never resets pass budget. **Two distinct trigger paths:** (1) *Early Workhorse exception* — a Workhorse builder reporting `BLOCKED` on Pass 1 may upgrade immediately; (2) *Convergence/loop triggers* — **Arbiter diagnoses first**, and upgrade runs only on a `builder-defect` verdict. |

## Commit Policy

- **`none` (default):** Nobody commits. Use `scripts/package-unit-diff.py` for non-mutating tree snapshots so Checkpointed milestones, fix deltas, and `run-start` cumulative diffs stay cleanly isolated.
- **`after-review` (explicitly authorized):** Only the orchestrator commits after each strategy gate (Standard: plan gate; Checkpointed: each milestone; Simple: implementer completion + orchestrator validation check).
- **`after-plan` (explicitly authorized):** Only the orchestrator commits once after the full plan and all required checks succeed.
