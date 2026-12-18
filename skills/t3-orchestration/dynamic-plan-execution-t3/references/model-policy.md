# Model Policy & Role Selection

Mechanical model policy for builder, reviewer, verifier, arbiter, and final-integration roles. Canonical model IDs, fixed family order, tier presets, default options, verifier routes, fallback routes, upgrade tiers, and arbiter/final-reviewer order live exclusively in [config/models.json](../config/models.json)—do not duplicate model tables here.

This policy recommends `{providerInstanceId, model, options}`. It never purchases models, authenticates providers, changes billing, enables overage, or grants image/video/GUI tools.

## Precedence

Apply in order; later rows never override earlier ones:
1. **Explicit user route:** Named provider, model, or option wins, subject only to the native desktop verifier constraint below. Never silently switch an already-locked route mid-run.
2. **Safety & authorization:** External writes, commits, auth, billing, and overage remain forbidden unless separately authorized.
3. **Live catalog & provider capability:** Require an authenticated, runnable `providerInstanceId`, exact catalog model ID, and schema-valid options from live `orchestrator_capabilities`. Never route a model through a provider outside `config/models.json` `familyOrder`—each family exposes its own routes separately (e.g., Claude models also live on Antigravity/OpenCode under distinct IDs). Preserve `providerInstanceId` alongside `model` whenever model IDs overlap (`claudeAgent` vs. `antigravity` vs. `opencode`).
4. **Optional live quota, model guide + complexity defaults:** Factor in live `harness-usage` headroom and an [installed model guide](#optional-installed-model-guide) when available, and pick a sensible default tier preset for the plan's risk/complexity.
5. **Unavailable preferred route:** Report the missing route cleanly; never silently substitute a different family, fabricate an ID, or invoke the confirmed-quota fallback map.

Printing recommendations locks nothing. Roles start only after submitted lock-card answers (or an explicit chat line naming exact IDs) resolve against live capabilities; see [question UI](question-ui.md).

## Usage Posture (User Preference, 2026-12-12)

- **OpenCode carries cheap, high-volume work:** routine/boilerplate builds, explorers, observers, and cleanup sweeps default to `opencode-go/deepseek-v4.1-flash` (workhorse) or `opencode-go/kimi-k3.1-pro` (mid) to spare every other harness's quota.
- **Anthropic powers implementation:** `claudeAgent/claude-haiku-5-5` (cheap) and `claudeAgent/claude-sonnet-5-5` (mid) are the go-to builders; Opus 5.5 stays opt-in.
- **Codex is conserved for review and high intelligence:** the default reviewer is `gpt-6.1-terra` (efficient, low cost), and `gpt-6.3-astra` — the smartest available model and the user's primary chat model — is reserved for main chat plus the read-only Arbiter / Final Integration Reviewer routes below.
- **Intelligence ranking:** 1. `gpt-6.3-astra`, 2. `antigravity/gemini-4-neon` (default arbiter), 3. `claude-opus-5-5`.
- **When an OpenCode or Anthropic workhorse route is out of credits:** switch to the same model hosted by OpenCode (`opencode-go/gpt-6-luna`, `opencode-go/claude-haiku-5-5`) via `fallbackMap` before crossing families.

## Shared Family Menu & Option Hygiene

- Fixed canonical family order (always preserved on cards; omit only unauthenticated/unavailable families with a reason): **`Anthropic`, `Codex`, `Antigravity`, `OpenCode`** (`config/models.json` `familyOrder`). A host card with fewer slots than live families uses [overflow](question-ui.md#construction-rules).
- Exact family × tier resolution (`workhorse`, `mid`, `high`) and the 4 `tierPreset` options (`economy`, `workhorse-mid-review`, `balanced`, `high-assurance`) live in `config/models.json`. A family/tier with no `resolution` entry (OpenCode has no High route) is unsupported: declare it in `unavailableCombinations` and never fill it with another model.
- Keep Fast off (`fastMode: false` wherever supported). Set any exposed `contextWindow` option to its smallest supported value (e.g., `300k` rather than `1m`). Never copy option keys across providers.
- **OpenCode options:** the only option is `variant`, its allowed values differ per model, and some models expose none. Read the exact values from live `orchestrator_capabilities` (do not assume `medium` or `max` exists), and never send `effort`, `ultracode`, `reasoningEffort`, `serviceTier`, `thought_level`, or `fastMode`, even to a model that shares its name with another family's. The short catalog can omit models: use `search` before calling one unavailable.

## Optional Installed Model Guide

When the session's skill list includes an installed coding model-guide skill that covers a live provider, read its coding guidance before building recommendations. Use only the material it designates for coding work.

- The guide is advisory. It may inform which family or tier carries `(Recommended)` and which exact override to mention for the card's **Other** box.
- It changes nothing else: `config/models.json`, live IDs and options, approval requirements, forbidden models, fallback and upgrade maps, evidence rules, and every explicit or submitted user choice stay as they are. Live `orchestrator_capabilities` wins over anything the guide states.
- No such skill installed: continue without it and without a notice.

## Optional Live Quota Integration (`harness-usage`)

If `~/.agents/skills/harness-usage/scripts/harness_usage.py` is installed, run `python ~/.agents/skills/harness-usage/scripts/harness_usage.py --json` (best-effort, non-blocking) and print **Weekly** and **Five-hour** remaining % above the lock card. If the script is not installed or fails, silently skip the quota strip and proceed with live `orchestrator_capabilities`.

When quota data is available, compare each harness's binding (lowest) remaining window against `quotaThresholds` in `config/models.json` to avoid recommending an exhausted harness as the default on the card. A family with `quotaHarness: null` has unknown headroom, not unlimited headroom.

## Role Constraints

| Role | Policy Resolution in `config/models.json` | Notes |
| --- | --- | --- |
| **Builder & Reviewer** | `familyOrder` × `tierPresets` (`resolution`) | User selects family and tier preset on the lock card; recommend `economy` or `workhorse-mid-review` for mechanical work, `balanced` for multi-file/risk-bearing work, `high-assurance` when extra review rigor is warranted |
| **Verifier (Native Desktop)** | **`verifierPolicy.desktopRequired` exclusively** | Codex is the only harness with native desktop computer use; non-Codex selections are rejected |
| **Verifier (Browser or CLI)** | `verifierPolicy.browserOrCliCandidates` | Prefer higher live headroom when known; any live harness permitted via free-text override after preflight |
| **Arbiter** | First live entry in `arbiterOrder` | Independent read-only escalation on convergence/loop triggers |
| **Final Integration Reviewer** | First live entry in `finalIntegrationReviewerOrder` | High-tier cumulative diff review for Checkpointed 3+ milestones |

## Subagent Model Restrictions & Capability Limits

- **Prefer T3 `delegate_task`:** Inside T3 Code, prefer `delegate_task` over native harness subagent tools (`spawn_agent`, `Agent`, `invoke_subagent`).
- **Forbidden for subagents:** Never use `claude-fable-*` for builder/reviewer/verifier subagents.
- **Astra only on the user's direct command:** Use `gpt-*-astra` for a subagent only when the user names Astra by name in their own chat message. Never choose it because an Arbiter, `arbiterOrder`/`finalIntegrationReviewerOrder`, lock card or other rule names it. It is the user's primary chat model, so keep even that usage scarce.
- **Explicit-authorization-only for subagents:** Never use `claude-opus-*` or `gpt-*-sol` for subagents unless explicitly requested by the user in chat, locked via a submitted `dynamic-plan-execution-t3` lock card, or dispatched as the single read-only Arbiter under `arbiterOrder`.
- Both rules follow the model, not its host: reaching a restricted model through another provider (including OpenCode) is not an exemption.
- A model or catalog entry proves exposure only—never billing entitlement, backend execution attestation (`executedModel`), or GUI/browser tool access. Verify actual child tools before UI checks.
- This policy does not replace the confirmed-quota `fallbackMap` in `config/models.json` / [t3-adapter](t3-adapter.md).
