# T3 Lock-Form Question UI

Collect upfront strategy, model families, tier preset, verification decision, modifiers, and run mode on **one** T3 question card when the host supports its full size. Canonical families, tiers, presets, verifier routes, and Arbiter order live exclusively in [config/models.json](../config/models.json).

## Pre-Card Printout (Required Before Raising the Card)

In the same turn before opening the card, print (or send via `send_to_user` if long):
1. **Live Harness Quota Strip (optional):** If `~/.agents/skills/harness-usage/scripts/harness_usage.py` exists, run `python ~/.agents/skills/harness-usage/scripts/harness_usage.py --json` (best-effort, non-blocking) and print **Weekly** remaining % up top, **Five-hour** remaining % underneath, plus any failed harness errors. Never print tokens or credentials. Omit this strip cleanly if `harness-usage` is not installed.
2. **Verification Proposal** (the L0 commands as the always-required gate; per-check ID + [verification ladder](review-and-verification.md#verification-ladder) level: L1 CLI / L2 T3 browser / L3 native desktop, with `reasonCategory` + `browserNotViableReason` for each L3 check; actions (including any pre-build preflight probe), data/cleanup boundaries, verification source path (`.agents/skills/verify-app/SKILL.md`, else `verification-map.md` fallback), and auto-resolved Verifier route from `config/models.json` `verifierPolicy`—noting why Codex is mandatory for desktop checks and that computer use will need a second just-in-time permission card before dispatch)—or Simple's one-line `verification not applicable; no verifier dispatched` (L0 still runs). When the [source rules](review-and-verification.md#per-project-verification-source-priority--validation-behavior) call for it, add their one-line outdated, invalid, or unvalidated `verify-app` notice.
3. **Compact Resolution & Arbiter Summary:** generated from `config/models.json` (`resolution`, `tierPresets`, and `arbiterOrder[0]` with its fallback) so every card choice maps unambiguously to live `{providerInstanceId, model}` IDs. If any live family has partial tier availability (e.g., missing a Mid or High model in live `orchestrator_capabilities`), list those exact `unavailableCombinations` explicitly here and on the card.
4. **Observation mode line (only for explicit Observe invocation):** `Observation mode: ON → <evidence dir>/observations.jsonl`.

## Discover Live Question Tool

Prefer callable tools in order (a 4-option single-select is suitable; do not stop for missing 8-option capacity or missing multi-select):
1. `AskQuestion` (Cursor)
2. `AskUserQuestion` (Claude Code)
3. `ask_question` (Antigravity)
4. `request_user_input_async` / `request_user_input` (Codex)
5. `ask_user_question` (`t3-code` MCP)

`t3_pending_request` only reads/answers open cards; `request_secret`, `preview_dialog`, and `html_render` are not lock cards. If this parent lacks a suitable 4-option single-select tool, delegate at most one read-only Claude Code or Codex questioner with confirmed support (see [prompt-blueprints](prompt-blueprints.md#lock-form-questioner)) and link its thread verbatim. If no card path exists, report the schema blocker and stop.

## Card Axes & Exact Order

Reconcile existing unanswered requests first and omit already-locked axes. Build the card in this exact order:

| # | Axis ID | Standard / Checkpointed | Simple |
| --- | --- | --- | --- |
| 1 | `strategy` | Canonical 4 IDs (`simple`, `standard`, `checkpointed-risk`, `checkpointed-slices`); recommended carries 4-factor reason | Same |
| 2 | `builderFamily` | Fixed canonical order from `config/models.json` `familyOrder` (`Anthropic`, `Codex`, `Antigravity`, `Cursor`, `OpenCode`) | Same |
| 3 | `reviewerFamily` | Fixed canonical order from `config/models.json` `familyOrder` | **Omitted** |
| 4 | `tierPreset` | 4 presets from `config/models.json` `tierPresetOrder` | 3 builder tiers (`workhorse`, `mid`, `high`) |
| 5 | `verification` | `Approve` option(s) naming exact live `providerInstanceId/model`, plus `Adjust` and `Skip` | **Omitted** |
| 6 | `modifiers` | `none`, `recommended-set` (listing exact resolved IDs), `probe-first`, `reproduce-first` | **Omitted** |
| 7 | `runMode` | `off`, `observe`, `guided` | Same |
| 8 *(optional)* | `commitPolicy` | Omit unless the user/plan asks for commit authorization at lock (`none`, `after-review`, `after-plan`; see [strategies](strategies.md#commit-policy)) | Same |

### Construction Rules
- **Run mode:** Ask “How should the orchestrator handle issues during this run?” Offer, in order, **Off (Recommended)** for standard execution, **Observe — log issues and write a retro**, and **Guided — correct issues and write a retro**. Guided is available regardless of the parent model or effort. Treat the invocation flag `observe` or explicit request for observation as a locked `observe` answer and omit `runMode` in that case. Keep the Guided reference out of card preparation and delegated questioner briefs.
- **Commit policy (optional):** Omit `commitPolicy` unless the user or plan explicitly asks for commit authorization at lock (default remains `none`). When included, append it after `runMode` with canonical IDs `none`, `after-review`, and `after-plan` ([strategies](strategies.md#commit-policy)), carrying `(Recommended)` on `none` unless overridden in `recommendations.commitPolicy`.
- **Host question-count limit:** Prefer a supported host tool that can display all unlocked questions together. If a confirmed limit prevents that, validate the full logical descriptor, ask the existing axes first, then ask only `runMode` after those answers arrive. Preserve those answers and wait for the mode submission before dispatch. Use this same reconciliation for an unanswered pre-upgrade card with no mode question after its original answers arrive.
- **Fixed canonical family order:** Always list live families in `config/models.json` `familyOrder` (`Anthropic`, `Codex`, `Antigravity`, `Cursor`, `OpenCode`)—never reorder families. Append `(Recommended)` to the single recommended family and name it in the question title. Omit completely unauthenticated/unavailable families and note the reason on the card; the only other omission is capacity overflow below.
- **Capacity overflow (more live families than option slots):** Fill every slot, keeping canonical order, and list the left-off families in the descriptor's `overflowFamilies`. Neither the recommended builder nor the recommended reviewer family may overflow, and one list applies to both family questions. Name the overflow families in each family question's text as available through **Other**; an Other reply naming exactly one of those family labels selects that family and resolves through `config/models.json` like a card option. Leave `overflowFamilies` empty when every live family fits.
- **Unsupported tiers:** Whenever OpenCode is live, list `opencode/high` in `unavailableCombinations`. A submitted selection that lands on it (a `high-assurance` OpenCode reviewer, or a Simple `high` OpenCode builder) is re-collected, never substituted.
- **`tierPreset` options (Standard / Checkpointed):** Load labels from `config/models.json` `tierPresets` (`economy`, `workhorse-mid-review`, `balanced`, `high-assurance`). Never add a `max` or `custom` slot—T3's built-in free-text **Other** box on every question handles one-off overrides (such as High+High or a custom browser verifier).
- **Verifier options on `verification`:**
  - **Native desktop computer use required (any Level 3 (Desktop) check):** Offer exactly one `Approve` option naming `config/models.json` `verifierPolicy.desktopRequired` whose label contains `COMPUTER USE` and the Level 3 check IDs (e.g., `Approve — includes COMPUTER USE for V3,V5 — codex/gpt-6-luna`), plus `Adjust` and `Skip`. Reject any non-Codex free-text override and re-collect a supported Codex route or a revised scope. This approval authorizes planning only; dispatch still requires the just-in-time card below.
  - **Browser or CLI only (L1/L2):** Offer `Approve` options naming the live `verifierPolicy.browserOrCliCandidates`, badging `(Recommended)` on the recommended/higher-headroom route, plus `Adjust` and `Skip`.
- **`Skip` scope:** `Skip` waives live (L1–L3) checks only; the L0 gate still runs.
- **Modifiers (`recommended-set`):** Explicitly list every resolved ID from `config/models.json` (`final-integration-review: <id>`, `capability-upgrade: <from> → <to>`, `arbiter: <arbiterOrder[0]>`). Omit `capability-upgrade` when `upgradeMap` has no entry for the recommended builder; if the user selects a different builder while `capability-upgrade` is locked, confirm the new upgrade target before dispatch.

## Validate, Submit & Lock Gate

1. When Python is available, validate the descriptor payload (with `verificationProposalShown: true` after showing the proposal, the host's real `maxOptions`, plus any `unavailableCombinations` and `overflowFamilies`, and—when `verifierSurface: "desktop"`—`desktopChecks: [{id, reasonCategory, browserNotViableReason}]`) before calling the question tool:
   `python <skill-dir>/scripts/validate-model-questions.py <menu-check.json>`
   A nonzero exit stops the card call until fixed.
2. Call the question tool and **end the turn**. Do not poll or dispatch from recommendations or defaults.
3. **Lock rule:** Validate submitted answers against live `availableRoutes` (e.g., via `validate_submitted_selection` in `validate-model-questions.py`) before locking; if a submitted family+tier falls into a partial-catalog gap, report the missing route and re-collect rather than silently substituting. A role locks only when submitted card answers resolve deterministically through `config/models.json` to live `{providerInstanceId, model, options}` (or a free-text Other/chat reply explicitly names exact provider/model IDs for each unlocked role). Dismissal, close, empty, cancel, `"proceed"`, `"looks good"`, and `"use the recommendations"` are never locks.
4. **Mode lock:** Use a submitted canonical choice (map the displayed label back to its ID), or the explicit Observe invocation shortcut. If the mode is missing or invalid, preserve valid role answers and re-collect only the unresolved axis. For submitted Guided, load the Guided reference as directed by [SKILL.md](../SKILL.md) before locking Guided. Persist the selected mode at route lock before Phase 2. A default display or missing answer never silently selects a mode.

## Just-in-Time Computer-Use Card

Raised immediately before dispatching any verifier or preflight that may use computer use (rules: [computer-use permission gate](review-and-verification.md#computer-use-permission-gate-two-touchpoints)). One single-select question using the same live question tool: `Allow Codex computer use now for <check IDs>? It will control your mouse/keyboard for ~<N> min.` Options, in order: `Allow now`, `Run browser/CLI checks only; defer desktop checks`, `Skip desktop checks`, `Wait — I'll say when`. End the turn after raising it. Only a submitted `Allow now` authorizes the dispatch, scoped to those check IDs for that single dispatch.

## Red Flags (Wrong Shape)
- Printing a markdown/numbered chat quiz instead of raising the card.
- Reordering families out of `Anthropic`, `Codex`, `Antigravity`, `Cursor`, `OpenCode`, or leaving a live family off the card without declaring it in `overflowFamilies`.
- Adding `max` or `custom` slots to `tierPreset`, or asking `reviewerFamily`/`verification`/`modifiers` on `Simple`.
- Opening `verification` before the proposal and quota strip were shown this turn (`verificationProposalShown: true`).
- Offering a wrong/non-Codex verifier for a native desktop computer-use check, or omitting `Adjust`/`Skip`.
- Proposing a desktop check without a valid `browserNotViableReason`, or a desktop `Approve` label that does not say `COMPUTER USE` and name the check IDs.
- Dispatching computer use on lock-card approval alone, without a just-in-time `Allow now` naming those check IDs.
- Escalating a check to computer use because T3 browser discovery/tooling failed or the dev server was not running.
- Dispatching any role from printed recommendations, partial-catalog dead combinations, or vague chat consent.
- Raising an architecture or plan-amendment escalation card whose options describe only UX behavior while hiding the engineering cost delta (estimated files/LOC/new daemons or protocols) of each option. Always state the complexity delta next to each option and include a simpler `accept-risk` option when a proposed fix would materially expand scope.
