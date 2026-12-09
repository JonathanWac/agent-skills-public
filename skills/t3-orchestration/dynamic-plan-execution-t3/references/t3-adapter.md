# T3 Provider & Lifecycle Adapter

All canonical model IDs, default options, verifier routes, fallback routes, upgrade tiers, and Arbiter/Final Reviewer order live exclusively in [config/models.json](../config/models.json). Live `orchestrator_capabilities` always takes precedence over cached defaults.

## Discovery & Option Hygiene

- Call `orchestrator_capabilities` once per thread (re-call only on error or a user-named provider change). Use `search` before declaring a requested model unavailable.
- Require `canRunChildTask: true` (and `canRunCrossProviderChildTask: true` when crossing providers), an authenticated instance, exact catalog model ID, and schema-valid options for every dispatched role.
- **Options:** Keep Fast off (`fastMode: false` whenever the live schema supports it—check Cursor defaults carefully). Set any exposed `contextWindow` option to its smallest supported value (e.g., `300k` rather than `1m`). Never copy option keys across providers (`defaultOptions` per provider/model live in `config/models.json`, re-verified live).
- **OpenCode:** pass only `variant`, using a value the live catalog lists for that exact model (omit options for a model that lists none). Values differ per model, so do not assume `medium` or `max`. Never send `effort`, `ultracode`, `reasoningEffort`, `serviceTier`, `thought_level`, or `fastMode`.
- Never route Claude or Codex models through Cursor (`Antigravity` and `OpenCode` expose their own routes separately).
- Do not install tools, authenticate providers, widen permissions, switch billing, or enable overage.

## Delegation, Waiting & Durable Identity

- Only the parent orchestrator delegates roles, using `delegate_task` with `isolation: "shared"` (no worktrees, no child-created agents).
- **Runtime mode inheritance:** Always omit `runtimeMode` on `delegate_task` so children inherit the parent thread's runtime mode (never pass `auto-accept-edits` or `approval-required` unless the user explicitly requested a supervised child). Re-check this rule after context compaction before reconstructing a `delegate_task` call.
- **Windows PowerShell `acp-mcp-call` fallback:** When `delegate_task` is absent from MCP tool declarations and invoked via the `acp-mcp-call` CLI fallback on Windows PowerShell 5.1, never pass a raw JSON string directly to `& $env:T3_ACP_MCP_NODE ...` (PowerShell strips/mangles double quotes in native argv and may exit `0` silently without creating a child). Write the JSON payload to a file and invoke via `python -c "import os, subprocess, pathlib; ..."` (or Node `spawnSync`) so exact argv is preserved.
- Children do not inherit parent history or skills; pass complete role briefs from [prompt-blueprints](prompt-blueprints.md) (including [browser-verification](browser-verification.md) for browser roles).
- Persist every delegation as `{taskId, childThreadId, link, providerInstanceId, requestedModel, configuredModel, executedModel, options, unit, role}`. `executedModel` is separately attested identity or `null`—never infer it from `configuredModel` (OpenCode children have been observed returning `null`; record it as unattested). Stop dependent work if identity mismatches the locked route.
- Follow returned `next` instructions: end the turn when completion wakes this thread (no polling, sleeps, or watchers). Read finished results with `task_status`; a finished turn with active child work is not complete. Surface pending approvals/questions via host UI controls or the child's verbatim `link`.
- Independently verify changed files and command outputs; never trust child narrative alone.

## Thread Continuity & Context Reset Rules

Always obey the **live host orchestration contract** first:

| Transition | Mechanism | Context |
| --- | --- | --- |
| **In-milestone fix round** (same unit) | `t3_thread_send` (`mode: "queue"`, `freshContext: false`) on `currentBuilder.childThreadId` | Preserved (hot editing memory) |
| **Each Checkpointed milestone** | Fresh `delegate_task` with `isolation: "shared"` and a milestone-specific title. Follow [Checkpointed milestone dispatch](#checkpointed-milestone-dispatch). | **Fresh** (milestone brief and verified handoff) |
| **Continuation of the same assignment after noisy `probe-first`** | `t3_thread_send` (`mode: "queue"`, `freshContext: true`) on `currentBuilder.childThreadId` after the probe clears. If unsupported, confirm the probe is terminal and use fresh `delegate_task` on the same locked route. Supply the complete build brief and verified probe findings. | **Reset** (the noisy probe is outside the new context) |
| **Initial unit review** & **`final-integration-review`** | Fresh `delegate_task` on locked reviewer route | **Fresh** (independence from builder) |
| **Scoped Pass 2 / Pass 3 re-review** (no broad contract change) | **If live host contract permits reviewer continuation:** `t3_thread_send` (`mode: "queue"`, `freshContext: false`) on the unit's reviewer thread. **If live host contract requires a new `delegate_task` for every review/re-check:** fresh `delegate_task` with Pass 1 findings, Pass 1's accepted design rationale, builder responses/disputes, fix-delta diff, and anti-whiplash directive. | Scoped & anti-whiplash |
| **Whole-unit re-review** (shared contract changed) or reviewer quota fallback | Fresh `delegate_task` supplied with prior findings, rationale & fixes | **Fresh** |

Before resuming any saved thread, call `t3_thread_read` to confirm identity and terminal state. Persist every new follow-up `taskId` and `runId` while keeping earlier results historical. Never use native `collaboration.followup_task` for a T3 child.

### Checkpointed Milestone Dispatch

1. Before a later milestone starts, confirm the previous milestone cleared its applicable gates. Read the predecessor with `t3_thread_read` and confirm it is terminal with no pending writer work. Capture the next unit baseline per [diff packaging](review-and-verification.md#deterministic-pre-review-gate--diff-packaging).
2. Dispatch exactly one fresh builder with `delegate_task`, `isolation: "shared"`, and a title such as `Builder · M2 · Export`. Use the locked builder route and options, including any active authorized replacement route. Supply the [milestone brief](prompt-blueprints.md#checkpointed-milestone-brief) and the relevant, verified handoff. Schedule fixes for that milestone on its assigned builder while the unit is active.
3. Use one stable `clientRequestId` per milestone dispatch. Reconcile live and recorded dispatches before retrying. Reuse the same request ID and arguments if acceptance is uncertain, and stop if writer ownership is uncertain. Record the accepted child once per [evidence contract](evidence-contract.md#required-records).

A queued `t3_thread_send` with `freshContext: true` starts a new provider session under the same T3 thread title. A fresh `delegate_task` gives the milestone its own titled child thread.

## Sole-Writer Replacement

Within an assignment, only two conditions permit replacing `currentBuilder`:
1. **Confirmed provider usage-limit evidence** (generic auth/transport/timeout errors do not qualify), resolved from the source route's ordered candidate list in `fallbackMap` in `config/models.json`.
2. **Locked `capability-upgrade` modifier**, mapped via `upgradeMap` in `config/models.json` (max 1 upgrade per run, same family only, pass budget never reset), under exactly two trigger paths:
   - *Early Workhorse exception:* A Workhorse builder reports `BLOCKED` on Pass 1 → may upgrade immediately before burning Pass 2.
   - *Convergence/loop triggers:* Any non-convergence trigger in [review-and-verification](review-and-verification.md#oscillation-detection-and-4-way-arbiter) → **Arbiter diagnoses first**; upgrade executes only if Arbiter returns `builder-defect`.

**Replacement protocol:**
1. Confirm trigger evidence and live availability of the designated route. For usage-limit replacement, walk the source route's ordered `fallbackMap` candidate list and pick the **first** candidate whose provider is live in `orchestrator_capabilities` AND not reported unauthenticated or exhausted by `harness-usage` (when installed). Unknown tiers or no live/authenticated fallback candidate stop for a user decision (Cursor and OpenCode candidates are terminal; no recursive substitution).
2. Reconcile actual files, completed work, open findings, remaining pass count, and verification scope into durable evidence.
3. Cancel any active/waiting predecessor with `task_cancel` and confirm non-writing terminal state. If writer ownership is uncertain, stop.
4. Dispatch **one** replacement builder with the [replacement brief](prompt-blueprints.md#replacement-builder) and update `currentBuilder` + `builderLineage`.
5. Never auto-switch back on quota reset or reset the 3-pass unit budget.

## High-Intelligence Arbiter Escalation

Triggered deterministically by non-convergence rules in [oscillation detection and 4-way arbiter](review-and-verification.md#oscillation-detection-and-4-way-arbiter). For all convergence triggers, **diagnose before upgrading** (only the Pass 1 Workhorse `BLOCKED` exception above bypasses arbitration).

- **Route selection:** First live, available route in `config/models.json` `arbiterOrder` (verified via live `orchestrator_capabilities`). If the Arbiter route was not pre-locked on the card, confirm its exact named ID with a 1-question card before dispatching.
- **Session:** Fresh, strictly read-only `delegate_task` using the [4-way arbiter brief](prompt-blueprints.md#4-way-arbiter). Capped at **1 arbitration per blocked unit**.
- **Constraints:** Cannot edit files, auto-approve plan changes, dispatch subagents, perform verification, or grant a 4th review pass. Orchestrator acts strictly on the returned verdict (`plan-defect`, `builder-defect`, `reviewer-defect`, or `missing-context`).
- **Reviewer route recovery on `reviewer-defect`:** When the Arbiter confirms `reviewer-defect` due to a shallow bailout or malformed `NEEDS_CONTEXT`, the orchestrator may bump the reviewer's effort (e.g., `reasoningEffort: "high"` on Codex) or use the Arbiter's route for the unit's remaining delta-only check rather than re-dispatching the same failing `(model, effort)` on the full Pass 1 diff.

## Parent Recovery & Verifier Fallback

This skill is not a daemon; if the parent hits its limit, reload durable evidence and reconcile live children on resumption. Cursor parent and Cursor children share one quota pool. For verifier fallback or recovery after a backgrounded/provider-continuation run, call `t3_thread_read` first to confirm no provider-continuation run (e.g., `ordinal:2`) is already active before calling `t3_thread_send` (avoiding duplicate queued turns), check for running child or background test processes before launching any overlapping check against a shared workspace temp directory (see [verifier hygiene](prompt-blueprints.md#approved-scope-verifier--plumbing-preflight)), reconcile partial data effects/cleanup first, and never dispatch a non-Codex verifier for native desktop checks. A replacement or retry verifier that may use computer use needs a fresh just-in-time `Allow now`; prior permission does not carry over.
