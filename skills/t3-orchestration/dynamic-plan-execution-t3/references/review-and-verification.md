# Review, Arbitration & Behavioral Verification

All canonical verifier, Arbiter, and final-integration routes live in [config/models.json](../config/models.json).

## Pre-Task-1 Plan Sanity Scan (Standard / Checkpointed)

Before dispatching the builder, run a brief (~15–30s) read-only check verifying that files, key symbols/schemas, and validation commands referenced by the approved plan exist and do not contradict each other. Record minor compatible path corrections as rulings in evidence; surface material plan contradictions before coding starts.

## Deterministic Pre-Review Gate & Diff Packaging

1. **Run & unit baseline snapshot:** Before the first probe or builder assignment, capture both the cumulative run baseline and the first unit baseline in a single call (repeatable `--label`):
   `python <skill-dir>/scripts/package-unit-diff.py snapshot --repo <dir> --evidence-dir <ev> --label run-start --label <unit>-start`
2. **Subsequent unit snapshots:** Before each later unit/milestone starts: `snapshot --label <unit>-start`.
3. **Deterministic gate before LLM review:** Verify deterministic checks (typecheck, lint, unit tests, build) actually pass in the workspace. If they fail, return directly to the builder—**do not consume a review pass**.
4. **Package isolated diff:**
   - Before Pass 1 review: `diff --from <unit>-start --out <ev>/diffs/<unit>-pass1.diff`, then `snapshot --label <unit>-pass1`.
   - Before Pass 2/3 re-review: `diff --from <unit>-pass<N-1> --out <ev>/diffs/<unit>-pass<N>.diff`, then `snapshot --label <unit>-pass<N>`.
   - Before `final-integration-review`: `diff --from run-start --out <ev>/diffs/final-integration.diff`.
5. Pass the `.diff` file path to the reviewer. The orchestrator inspects the `--stat` summary by default and follows any focused inspection rules in the active run-mode reference.

## Source Review Gate & Finding Triage

Dispatch a **fresh** independent reviewer on Pass 1 using the locked reviewer route. For **scoped Pass 2/3 re-reviews** (same unit, no broad shared-contract change), follow the live host contract in [t3-adapter](t3-adapter.md#thread-continuity--context-reset-rules): resume the Pass 1 reviewer thread when permitted, or dispatch a fresh scoped re-reviewer carrying Pass 1's findings, accepted design rationale, builder responses/disputes, fix-delta diff, and anti-whiplash directive when the host requires a new `delegate_task`.

Every finding carries one category:

| Category | Meaning | Disposition |
| --- | --- | --- |
| `defect` | Reproduced failure or demonstrated acceptance-criterion failure | Forward to builder; re-review consumes a pass |
| `risk` | Reasoned problem with concrete trigger, not reproduced | Orchestrator chooses `fix`, `investigate`, or `accept-risk` and records why |
| `preference` | Style, speculative generality, out-of-scope cleanup | Record only; **never** forward to builder; never blocks |
| `disputed` | Builder rebuttal with evidence against a `defect` or `risk` | Orchestrator adjudicates against the approved plan; unresolved disputes trigger the Arbiter |

**Threat-Model & Proportionality Rule:** Before forwarding any `risk` to the builder, weigh its real-world likelihood and impact against the project's actual threat model (e.g., single-user local dev tool vs. multi-tenant production service). Speculative or low-probability OS/hardware edge cases outside the approved threat model (such as PID reuse on forced kill, power loss mid-write of local config files, or adversarial other-local-user attacks on a single-user machine) should be closed as `accept-risk` with a one-line rationale—not escalated into fixes or new subsystems. `accept-risk` is an expected, healthy triage outcome; forwarding every `risk` blindly is an anti-pattern.

**Orchestrator Defect Reclassification Gate:** Before forwarding a reviewer-labeled `defect` or evaluating oscillation/Arbiter triggers, the orchestrator may reclassify an over-labeled `defect` to low-severity `risk` and close it as `accept-risk` (recording a one-line rationale in `metrics.json`) when the finding concerns a documented intentional trade-off or a vanishingly rare edge case outside core acceptance criteria (never for reproduced core failures, broken invariants, or safety/security violations).

A review containing only `preference` findings (or `risk` findings closed as `accept-risk`, including reclassified over-labeled edge cases) is `PASS`. Count initial review + every re-review (including verification-fix reviews) toward the unit's **3-pass limit**.

**Valid vs. Malformed `NEEDS_CONTEXT`:** A reviewer `NEEDS_CONTEXT` is valid **only** when it names a specific missing/unreadable artifact or an unresolvable product-requirement ambiguity in the approved plan. An unsubstantiated `NEEDS_CONTEXT` (incomplete reading, shallow bailout, or citing out-of-scope live browser/runtime verification) is a **malformed review**, not a valid finding—do not blindly re-dispatch the exact same `(model, effort)` on the same prompt repeatedly. Escalate directly to the 4-way Arbiter after one malformed review (trigger: `same-defect` / reviewer bailout) rather than burning multiple passes.

### `reproduce-first` & `final-integration-review`
- With `reproduce-first`, the reviewer tries to reproduce candidate `defect`s by running code (scratch under `<evidence dir>` only); unreproduced items downgrade to `risk`. When a candidate issue requires a live browser or OS surface prohibited during static source review, complete the static code trace and classify it as `risk` (deferred to live verification)—never `NEEDS_CONTEXT` or `BLOCKED`.
- With `final-integration-review` (Checkpointed only), after the last milestone passes, dispatch a fresh reviewer on the card-named route from `config/models.json` `finalIntegrationReviewerOrder` over the cumulative `run-start → current` diff, with its own 3-pass budget.
- **Optional `multi-lens-review` (read-only parallelism):** Writer serialization does not forbid read-only concurrency. On `final-integration-review` (or high-risk units when selected), dispatch 2 parallel read-only reviewers—**Lens A (Spec & State Integrity)** and **Lens B (Edge Cases & Security)**—then deduplicate and triage findings before a single builder fix round.

## Oscillation Detection and 4-Way Arbiter

The orchestrator checks these deterministic triggers **after** orchestrator finding triage/reclassification on every review pass and milestone (zero extra LLM cost):
1. **Non-shrinking defects (whack-a-mole):** After triage, Pass 2 has `≥` as many actionable `defect` + `fix`-marked `risk` findings as Pass 1.
2. **Oscillation / same-area churn:** After triage, Pass 2 flags an actionable defect in code just changed to satisfy Pass 1, or reverses a Pass 1 request.
3. **Repeated blocker / dispute / malformed review:** Same defect survives 2 passes, builder reports `BLOCKED` twice on the same task, 2 consecutive `disputed` findings occur, or a reviewer returns a malformed/unsubstantiated `NEEDS_CONTEXT`.
4. **Cross-milestone smoke alarm:** 2+ consecutive Checkpointed milestones reach **Pass 3** (excluding `plan-defect` or user-added amendment passes) or hit high-severity / repeated defects (do not trigger on routine single Pass 2 fix rounds for large multi-thousand-LOC vertical slices).
5. **Pass cap reached:** Unit would require a 4th review pass.

On any trigger above, dispatch **one** read-only High-Intelligence Arbiter (first live route in `config/models.json` `arbiterOrder`; see [high-intelligence arbiter escalation](t3-adapter.md#high-intelligence-arbiter-escalation)) **before** any `capability-upgrade` (only the Pass 1 Workhorse `BLOCKED` early-upgrade exception bypasses arbitration). Act on its mandatory 4-way root-cause verdict:

- **`plan-defect`:** Pause immediately. Present the proposed plan amendment for user approval, **explicitly stating the estimated engineering cost delta (files/LOC/new components)** of each option versus keeping the simpler design with accepted risk. Do *not* upgrade the builder or burn passes against a broken blueprint.
- **`builder-defect`:** Trigger locked `capability-upgrade` (if eligible in `upgradeMap`) or send exact corrective guidance to `currentBuilder` within remaining passes—preserving the Arbiter's Pass 2 edge-case trap checklist so the fix round avoids regressions.
- **`reviewer-defect`:** Record the ruling in evidence and overrule/close false-positive, contradictory, or **threat-model-disproportionate** findings (unit may close `PASS` with `accept-risk` without an extra builder pass). When the Arbiter has already completed the full unit audit and identified only a narrow fix list, apply those fixes and either **(a)** close the checkpoint once deterministic checks + the narrow fix delta are verified, or **(b)** run one strictly delta-only check using bumped reviewer effort (`reasoningEffort: "high"`) or the Arbiter's route—do **not** re-dispatch the defective `(model, effort)` on the full Pass 1 diff, and do not let confirmed shallow-bailout runs trap the unit at the 3-pass cap once the Arbiter has audited it.
- **`missing-context`:** Pause and ask the user the exact missing decision (including cost/complexity delta if options differ materially in scope).

### Run-Level Simplification Circuit Breaker
The 3-pass unit cap is a circuit breaker, not a speed bump to bypass via repeated follow-up units or amendments. If a run hits **2+ unit pass-caps**, reaches **`max(10, ceil(2.5 * milestone_count))` cumulative review passes** on multi-slice Checkpointed runs (or **≥10 cumulative review passes** on Standard / `≤ 4`-unit runs), or a proposed remediation would introduce major unrequested infrastructure (e.g., a new daemon, custom IPC protocol, or multi-phase transaction journal), **stop** and offer the user a **Simplify / Accept Risk** option alongside any amendment option—showing the exact complexity cost of each.

## Verification Proposal & Surface Policy

### Surface Ladder (Lowest Viable Rung, Per Check)

Before raising the lock card, give every proposed check an ID (`V1`, `V2`, …) and assign it the **lowest viable rung**:

| Rung | Surface | Use when | Route |
| --- | --- | --- | --- |
| 0 | **Deterministic / CLI** (tests, curl, CLI output, read-only DB query) | Behavior is observable without a UI | Any `verifierPolicy.browserOrCliCandidates` |
| 1 | **T3 localhost browser** (`preview_status`/`preview_open`/`preview_snapshot`/`preview_act`/`t3_preview_close`) | UI is reachable at a URL: web app, dev server, or an Electron/Tauri renderer served on localhost | Any `verifierPolicy.browserOrCliCandidates` (T3 supplies these tools to every harness) |
| 2 | **Native desktop computer use** | Rungs 0–1 are **not viable for that specific check**, with a recorded `browserNotViableReason` | **Strictly `verifierPolicy.desktopRequired` (Codex)**, and only after the [computer-use permission gate](#computer-use-permission-gate-two-touchpoints) |

Rung-0/1 checks: default recommends from `browserOrCliCandidates` by live quota headroom. For browser checks, supply [browser-verification](browser-verification.md) in the child brief and require actual visual pixel observation + tab cleanup.

**Valid reasons (required per rung-2 check as `reasonCategory` + free-text `browserNotViableReason`):**
- `no-localhost-renderer`: no web renderer reachable on localhost (native Win32/WPF/Qt app, game window).
- `os-level-ui`: OS-level UI a browser tab cannot render (native menus, tray, notifications, file pickers, OS dialogs, window management, global hotkeys).
- `native-shell-only`: behavior that exists only in the packaged/native shell (e.g., Electron main-process/IPC/preload behavior not reproducible in a plain browser).
- `external-auth-or-hardware`: auth or hardware flows that occur only outside the browser.

**Invalid reasons (never escalate to computer use):** T3 browser tools were not discovered or failed at some stage (follow [browser-verification](browser-verification.md); that is `NOT_READY`/`BLOCKED`, not a surface change); the dev server is not running or its port is unknown (fix plumbing or defer); convenience or model preference. Check the [verification-map](verification-map.md) `Surface viability` section first—a surface already confirmed browser-reachable cannot be proposed as rung 2 without a new reason.

**Mixed runs split per check, not per run:** if any check is rung 2, lock **one** verifier (`desktopRequired`, Codex—it also has T3 browser tools). Its brief names the exact check IDs allowed to use computer use; every other check must use rung 0/1. Reject non-Codex selections for rung-2 checks.

### Computer-Use Permission Gate (Two Touchpoints)

Computer use controls the user's real mouse and keyboard, so lock-card approval alone never authorizes it.

1. **At lock (informed intent):** The proposal prints the per-check ladder with each rung-2 `browserNotViableReason`. The desktop `Approve` label says `COMPUTER USE` and names the check IDs (see [question-ui](question-ui.md#construction-rules)). This approval authorizes planning only.
2. **Just-in-time (actual permission):** Immediately before dispatching any verifier (or preflight) that may use computer use, raise a 1-question card: `Allow Codex computer use now for <check IDs>? It will control your mouse/keyboard for ~<N> min.` Options: `Allow now` / `Run browser/CLI checks only; defer desktop checks` / `Skip desktop checks` / `Wait — I'll say when`. Only a submitted `Allow now` authorizes dispatch; dismissal, close, and vague chat (`"go ahead"`) do not. Permission covers only the named check IDs for that single dispatch—a retry, new check, or re-dispatch needs a new card. Record `computerUsePermission` in evidence. Deferred desktop checks follow the skipped required-check completion gate below.

Each verification proposal states: target app/build/environment, acceptance criteria, per-check ID + rung + `browserNotViableReason` (rung 2 only), test identity/fixture boundaries (no credentials), ordered actions + repeat scope, expected observations + evidence paths, data/cleanup boundaries, deferred integration points, and the [verification-map](verification-map.md) path.

After implementation and source review, re-check the accepted proposal against actual changes; proceed without re-asking if unchanged, or pause for revised approval if new actions, access, data, or cleanup are needed.

**Skipped required-check completion gate:** A skipped or pending proposal authorizes no check. If skipping verification conflicts with an approved plan requirement, record the gap and **obtain an explicit user decision waiving or amending that plan requirement before claiming `DONE` or `DONE_WITH_CONCERNS`**.

## Conditional, Base-Plumbing, Non-Blocking Preflight

- **When to run pre-build preflight:** ONLY when (a) no `verification-map.md` exists yet (or the plan alters launch/runtime plumbing), OR (b) accepted checks require native desktop computer use, external auth/accounts, or brittle third-party services.
- **When to skip:** A fresh `verification-map.md` exists with unchanged launch plumbing, or checks target CLI/local dev-server surfaces that the plan has not built yet. Record `preflight: "SKIPPED_MAP_FRESH"` or `"NOT_APPLICABLE"`.
- **Two-tier scope (never test unbuilt surfaces pre-change):**
  - **Tier 0 — Deterministic Smoke (Orchestrator, ~5s):** Run baseline build/test check and check whether the dev server / health endpoint is *already listening*. **Reuse an already-healthy server** instead of launching a duplicate and failing on `EADDRINUSE`.
  - **Tier 1 — Verifier Plumbing Preflight (only when browser/desktop/auth plumbing is unconfirmed):** Confirm tool access + base app reachability (home/health URL loads, pixels visible, cleanup succeeds). Never require pre-change preflight to visit new routes, fixtures, or behaviors created by the plan. A desktop preflight that would use computer use requires its own just-in-time `Allow now`; otherwise limit it to non-computer-use reachability (process launches, window exists via CLI) or defer it to post-build.
- **On `READY`:** Orchestrator creates/updates `verification-map.md` and starts builder.
- **On `NOT_READY`:** Record `preflightFailureStage` (`launch`, `readiness`, `tool-discovery`, `surface-missing`, or `auth`) and present a 4-option card:
  1. `Proceed to build; resolve verification setup before live checks` *(Recommended for local server/preview quirks that do not block coding; records `preflight: "DEFERRED_TO_POST_BUILD"`)*
  2. `Fix environment now and rerun preflight`
  3. `Adjust verification proposal`
  4. `Skip live verification` *(triggers the skipped required-check completion gate above if the plan requires live verification)*

## Behavioral Verification & Test Graduation

Run accepted checks via the locked verifier after source review accepts the unit (`Checkpointed — vertical slices` runs runnable slice checks right after each slice). Run rung-0/1 checks first; raise the just-in-time computer-use card only for the remaining rung-2 checks. Stop affected checks if unexpected actions, access, or cleanup are needed. Product defects found during verification return to `currentBuilder`, re-review within the unit's 3-pass budget, and repeat only authorized checks.

Whenever live verification catches a real defect or validates a repeatable core user flow, record a `graduationCandidates` entry in `metrics.json` recommending whether to codify it into a permanent automated test (Playwright/pytest/Vitest).
