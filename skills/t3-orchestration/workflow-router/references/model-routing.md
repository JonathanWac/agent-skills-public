# Subject-Aware & Quota-Aware Model Routing

Reusable routing policy for planning, builder, reviewer, verifier, and arbiter routes. Owned by [workflow-router](../SKILL.md). Canonical model IDs, fixed family order, tier presets, default options, verifier routes, fallback routes, upgrade tiers, and arbiter/final-reviewer order live exclusively in [config/models.json](../../dynamic-plan-execution-t3/config/models.json)—do not duplicate tables here. Companion files: [routing map](routing-map.md), [routing scenarios](routing-scenarios.md).

This matrix recommends `{providerInstanceId, model, options}`. It never purchases models, authenticates providers, changes billing, enables overage, or grants image/video/GUI tools.

## Precedence

Apply in order; later rows never override earlier ones:
1. **Explicit user route:** Named skill, provider, model, or option wins, subject only to the native desktop verifier constraint below. Never silently switch an already-locked route mid-run.
2. **Safety & authorization:** External writes, commits, auth, billing, and overage remain forbidden unless separately authorized.
3. **Live catalog & provider capability:** Require an authenticated, runnable `providerInstanceId`, exact catalog model ID, and schema-valid options from live `orchestrator_capabilities`. Never route Claude or Codex models through Cursor (`Antigravity` exposes its own routes separately). Preserve `providerInstanceId` alongside `model` whenever model IDs overlap (`claudeAgent` vs. `antigravity`).
4. **Live quota + subject/complexity recommendation:** Combine live `harness-usage` headroom with the domain/complexity rules below.
5. **Unavailable preferred route:** Report the missing route cleanly; never silently substitute a different family, fabricate an ID, or invoke the confirmed-quota fallback map.

Printing recommendations locks nothing. Roles start only after submitted lock-card answers (or an explicit chat line naming exact IDs) resolve against live capabilities; see [question UI](../../dynamic-plan-execution-t3/references/question-ui.md).

## Shared Family Menu & Tier Presets

Fixed canonical family order (always preserved on cards; omit only unauthenticated/unavailable families with a reason): **`Anthropic`, `Codex`, `Antigravity`, `Cursor`**. Exact family × tier resolution (`workhorse`, `mid`, `high`) and the 4 `tierPreset` options (`economy`, `workhorse-mid-review`, `balanced`, `high-assurance`) live in `config/models.json`.

- Optional Cursor extras (`config/models.json` `optionalCursorExtras`) appear only on explicit user request after live catalog search—never as default card options.
- Keep Fast off (`fastMode: false` wherever supported, especially Cursor models that default it on). Set any exposed `contextWindow` option to its smallest supported value (`300k` rather than `1m`). Never copy option keys across providers.

## Live Quota Integration (`harness-usage`)

Before choosing recommended families and tier preset, run `python ~/.agents/skills/harness-usage/scripts/harness_usage.py --json` (best-effort, non-blocking). Print **Weekly** and **Five-hour** remaining % above the lock card.

Use each harness's binding (lowest) remaining window against `quotaThresholds` in `config/models.json`:
- **Low Claude Code headroom:**
  - **UI implementation:** Still prefer an Anthropic builder—recommend **`Antigravity`** (`antigravity/mid` in `config/models.json`) to stay on Anthropic Sonnet without exhausting Claude Code quota.
  - **Non-UI coding:** Shift recommended builder family to the highest-headroom live harness (`Codex`, `Antigravity`, or `Cursor`).
  - **Tight headroom across multiple harnesses:** Downshift recommended tier preset (`workhorse-mid-review` or `economy`).
- **Low Codex headroom:** Recommend `Antigravity`, `Anthropic`, or `Cursor` for non-desktop roles as appropriate; native desktop computer-use verification still strictly requires Codex.
- **Healthy headroom:** Follow the subject/complexity baselines below.

## Subject & Role Baselines

Classify the assigned work, not the product's overall domain (UI work on a media or creative-tools product is still UI work; direct creative/media generation uses its domain skill). Resolve concrete `{providerInstanceId, model, options}` from `config/models.json`:

| Role | Work Type / Condition | Policy Resolution in `config/models.json` | Notes |
| --- | --- | --- | --- |
| **Builder** | UI implementation | `resolution["anthropic/mid"]` (or `resolution["antigravity/mid"]` if Claude Code quota is low) | Always prefer Anthropic for UI work |
| **Builder** | Mechanical / isolated non-UI (1–2 files, boilerplate, verbatim recipe) | `resolution["anthropic/workhorse"]` or highest-headroom Workhorse | Pair with `workhorse-mid-review` or `economy` |
| **Builder** | Multi-file feature work from prose/signature plans, integration, or risk-bearing (state, migrations, concurrency, security, unfamiliar subsystem) | `resolution["anthropic/mid"]`, shifting family if Claude Code quota is low | Turn count beats token price |
| **Reviewer** | Standard or Checkpointed review (including after UI implementation) | `resolution["codex/mid"]` | Review needs ≥ builder reasoning; single read-only pass keeps cost low |
| **Reviewer** | Narrow mechanical diff or tight quota | `resolution["codex/workhorse"]` | Selected via `economy` tier |
| **Verifier** | Native desktop computer use required (including mixed checks) | **`verifierPolicy.desktopRequired` exclusively** | Codex is the only harness with native computer use; non-Codex selections are rejected |
| **Verifier** | Browser or CLI only | `verifierPolicy.browserOrCliCandidates` (prefer higher live headroom; default Anthropic Workhorse when tied/healthy) | Any live harness permitted via free-text override after preflight |
| **Arbiter** | Loop / oscillation / persistent-blocker arbitration | First live entry in `arbiterOrder` | 3rd independent family (`Antigravity` Workhorse → `Codex` High → `Cursor` High) |
| **Final Integration Reviewer** | Checkpointed 3+ milestones | First live entry in `finalIntegrationReviewerOrder` | High-tier whole-diff review |

## Capability & Billing Limits

- **Subagent model restrictions:**
  - **Prefer T3 `delegate_task`:** Inside T3 Code, prefer `delegate_task` over native harness subagent tools (`spawn_agent`, `Agent`, `invoke_subagent`).
  - **Forbidden for subagents:** Never use `gpt-*-astra` or `claude-fable-*` for subagents.
  - **Explicit-authorization-only for subagents:** Never use `claude-opus-*` or `gpt-*-sol` for subagents unless explicitly requested by the user in chat, locked via a submitted `dynamic-plan-execution-t3` lock card, or dispatched as the single read-only Arbiter under `arbiterOrder`.
- A model or catalog entry proves exposure only—never billing entitlement, backend execution attestation (`executedModel`), or GUI/image/video tool access. Verify actual child tools before GUI checks.
- This recommendation matrix does not replace the confirmed-quota `fallbackMap` in `config/models.json` / `t3-adapter.md`.
