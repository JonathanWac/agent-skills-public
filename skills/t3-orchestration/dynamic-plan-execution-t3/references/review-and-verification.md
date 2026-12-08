# Review, Arbitration & Behavioral Verification

All canonical verifier, Arbiter, and final-integration routes live in [config/models.json](../config/models.json).

## Pre-Task-1 Plan Sanity Scan (Standard / Checkpointed)

Before dispatching the builder, run a brief (~15–30s) read-only check verifying that files, key symbols/schemas, and validation commands referenced by the approved plan exist and do not contradict each other. Record minor compatible path corrections as rulings in evidence; surface material plan contradictions before coding starts.

## Deterministic Pre-Review Gate & Diff Packaging

1. **Run & unit baseline snapshot:** Before the first probe or builder assignment, capture both the cumulative run baseline and the first unit baseline in a single call (repeatable `--label`):
   `python <skill-dir>/scripts/package-unit-diff.py snapshot --repo <dir> --evidence-dir <ev> --label run-start --label <unit>-start`
2. **Subsequent unit snapshots:** Before each later unit/milestone starts: `snapshot --label <unit>-start`.
3. **Level 0 (L0) deterministic gate before LLM review:** Verify deterministic checks (typecheck, lint, unit tests, build) actually pass in the workspace. If they fail, return directly to the builder—**do not consume a review pass**.
   - L0 is mandatory on every change, including `Simple` runs (before reporting completion) and runs that skip live verification. Re-run it after every fix.
   - Take the commands from the approved plan and the [active verification source](#per-project-verification-source-priority--validation-behavior). If the repository has no deterministic check, record a `Gap:` naming the one to add; never invent a command or report a pass.
   - The builder and orchestrator own L0. It is not a verifier check: it gets no `V` ID and is not counted in `verificationSurfaces`.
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

## Per-Project Verification Source Priority & Validation Behavior

Resolve the source in Phase 1, by explicit path in the target repository, in every harness (no `.claude/skills/` mirror needed):

1. **Primary:** `.agents/skills/verify-app/SKILL.md`. If it exists and the `verify-app-setup` skill is installed, run `python <verify-app-setup-dir>/scripts/check-verify-app.py <repo> --json` and branch on `status` (`MISSING` and `INVALID` share exit code 1).
2. **Fallback:** [`docs/agent/verification-map.md`](verification-map.md) (projectless: `work/verification-map.md`), when `verify-app` is absent or `INVALID`.

| Validator result | Source used | Pre-Card Printout notice | Can skip preflight | `Last Confirmed` writes |
| --- | --- | --- | --- | --- |
| `CURRENT` (exit `0`) | `verify-app` | None | Yes, if [fresh](#conditional-base-plumbing-non-blocking-preflight) | Allowed |
| `OUTDATED`, `breaking: false` (exit `2`) | `verify-app` | One-line, non-blocking upgrade notice recommending `/verify-app-setup` | Yes, if fresh | Allowed |
| `OUTDATED`, `breaking: true` (exit `2`) | `verify-app` | Clear warning recommending `/verify-app-setup` | **No** | Allowed |
| `INVALID` (exit `1`) | Fallback | `verify-app INVALID: <errors>; falling back; run /verify-app-setup to repair` | Map rules only | None |
| `MISSING` (exit `1`) | Fallback | None | Map rules only | None |
| Validator unavailable, cannot run, or returns no `status`, and the file exists | `verify-app` | `verify-app not validated: <why>` | **No** | None |

If the validator is unavailable and the file does not exist, use the fallback. If neither source exists, derive commands from the plan, manifests, and CI. If `foundVersion` is newer than `currentVersion`, make no `verify-app` writes and recommend updating `verify-app-setup`.

The source documents **how** to verify. It never authorizes actions, data effects, or computer use beyond the accepted proposal. `Simple` runs use it only for L0 commands: no preflight, verifier, or writes.

### Read/Write Boundary

- **Structurally read-only during runs:** builders, reviewers, and verifiers never edit `verify-app`. (An approved plan task that names the file is ordinary product work, not a run record.)
- **Orchestrator exception:** for a level actually observed ready in preflight or confirmed by a live check, where the table allows writes, launch plumbing matches, and the [clean-plumbing rule](#clean-plumbing-rule-for-writes) holds, update ONLY that level's line in `## Last Confirmed`: date, revision, state, and command or surface, in the format already there. One level never confirms another. Approving the verification proposal covers this write; skipping verification authorizes none. Re-run the validator afterwards and confirm the status is unchanged.
- **Plumbing drift:** if launch or surface plumbing materially differs from what `verify-app` documents, or new surfaces were discovered, leave that level's record unchanged, report the findings in run evidence and the Final Report, and recommend `/verify-app-setup`.
- **No competing map:** while `verify-app` is the source, never create or update `verification-map.md`. In fallback, the [map rules](verification-map.md#rules) apply unchanged.

#### Clean-Plumbing Rule for Writes

A recorded SHA must describe what was actually observed. When the level is observed, resolve `git -C <repo> rev-parse --short HEAD`, then list differences with `git -C <repo> diff --name-status --no-renames HEAD --` and `git -C <repo> ls-files --others --exclude-standard`.

- **Write only when** HEAD resolves and no [relevant plumbing](#relevant-plumbing) differs from it. The revision is that short SHA, never a branch name.
- **Otherwise** (relevant plumbing differs, or cleanliness cannot be established: no git, no commit, a failed command, or a difference whose relevance you cannot rule out), do not record `confirmed`. Leave the prior `Last Confirmed` line unchanged, and record in run evidence what was observed and the dirty or unknown reason. A bare SHA is not proof of it.
- **No backfill:** a later commit, stash, or revert never turns that observation into a record. Only a new observation under this rule can.

#### Relevant Plumbing

- **Relevant:** manifests and lockfiles; launch, build, and dev-server scripts; runtime, port, and env configuration; CLI or server entrypoints, startup, routing, and health code; and any file that the launch section or that level's procedure names. If `verify-app` exists at the compared revision, a changed launch section or level procedure counts too.
- **Not relevant:** changes solely to `## Last Confirmed`, and files unrelated to launching or reaching that level.

A change you cannot rule out counts as relevant.

## Verification Proposal & Surface Policy

### Verification Ladder

Four levels, L0–L3. L0 runs underneath every change through the [deterministic gate](#deterministic-pre-review-gate--diff-packaging). Before raising the lock card, give every proposed live check an ID (`V1`, `V2`, …) and assign it the **lowest viable level** among L1–L3:

| Level | Surface | Use when | Route |
| --- | --- | --- | --- |
| L0 | **Unit / automated** (unit and component tests, typecheck, lint, build) | Every change; **always required** | Builder + orchestrator pre-review gate; no verifier |
| L1 | **CLI** (`surface: "cli"`: the real app through CLI, scripts, or local HTTP/API calls; read-only DB query) | Behavior is observable without a UI | Any `verifierPolicy.browserOrCliCandidates` |
| L2 | **T3 localhost browser** (`surface: "browser"`) (`preview_status`/`preview_open`/`preview_snapshot`/`preview_act`/`t3_preview_close`) | UI is reachable at a URL: web app, dev server, or an Electron/Tauri renderer served on localhost | Any `verifierPolicy.browserOrCliCandidates` (T3 supplies these tools to every harness) |
| L3 | **Native desktop computer use** (`surface: "desktop"`) | L1 and L2 are **not viable for that specific check**, with a recorded `reasonCategory` + `browserNotViableReason` | **Strictly `verifierPolicy.desktopRequired` (Codex)**, and only after the [computer-use permission gate](#computer-use-permission-gate-two-touchpoints) |

L1/L2 checks: default recommends from `browserOrCliCandidates` by live quota headroom. For browser checks, supply [browser-verification](browser-verification.md) in the child brief and require actual visual pixel observation + tab cleanup.

**Valid reasons (required per L3 check as `reasonCategory` + free-text `browserNotViableReason`):**
- `no-localhost-renderer`: no web renderer reachable on localhost (native Win32/WPF/Qt app, game window).
- `os-level-ui`: OS-level UI a browser tab cannot render (native menus, tray, notifications, file pickers, OS dialogs, window management, global hotkeys).
- `native-shell-only`: behavior that exists only in the packaged/native shell (e.g., Electron main-process/IPC/preload behavior not reproducible in a plain browser).
- `external-auth-or-hardware`: auth or hardware flows that occur only outside the browser.

**Invalid reasons (never escalate to computer use):** T3 browser tools were not discovered or failed at some stage (follow [browser-verification](browser-verification.md); that is `NOT_READY`/`BLOCKED`, not a surface change); the dev server is not running or its port is unknown (fix plumbing or defer); an excluded or unprovisioned local sidecar or missing verify fixture (that is an L2 fixture/plumbing gap, not `native-shell-only` — never treat a disabled/missing-runtime fallback check as proof of a live feature); convenience or model preference. Check the active source first (`verify-app` Level 2 procedure and `Last Confirmed`, or the map's `Surface viability` section)—a surface already confirmed browser-reachable cannot be proposed as L3 without a new reason.

**Mixed runs split per check, not per run:** if any check is L3, lock **one** verifier (`desktopRequired`, Codex—it also has T3 browser tools). Its brief names the exact check IDs allowed to use computer use; every other check must use L1/L2. Reject non-Codex selections for L3 checks.

### Computer-Use Permission Gate (Two Touchpoints)

Computer use controls the user's real mouse and keyboard, so lock-card approval alone never authorizes it.

1. **At lock (informed intent):** The proposal prints each check's ladder level, with `reasonCategory` + `browserNotViableReason` for each L3 check. The desktop `Approve` label says `COMPUTER USE` and names the check IDs (see [question-ui](question-ui.md#construction-rules)). This approval authorizes planning only.
2. **Just-in-time (actual permission):** Immediately before dispatching any verifier (or preflight) that may use computer use, raise a 1-question card: `Allow Codex computer use now for <check IDs>? It will control your mouse/keyboard for ~<N> min.` Options: `Allow now` / `Run browser/CLI checks only; defer desktop checks` / `Skip desktop checks` / `Wait — I'll say when`. Only a submitted `Allow now` authorizes dispatch; dismissal, close, and vague chat (`"go ahead"`) do not. Permission covers only the named check IDs for that single dispatch—a retry, new check, or re-dispatch needs a new card. Record `computerUsePermission` in evidence. Deferred desktop checks follow the skipped required-check completion gate below.

Each verification proposal states: target app/build/environment, acceptance criteria, per-check ID + level + `reasonCategory` and `browserNotViableReason` (L3 only), the L0 commands, test identity/fixture boundaries (no credentials), ordered actions + repeat scope (including any pre-build preflight probe), expected observations + evidence paths, data/cleanup boundaries, deferred integration points, and the [verification source](#per-project-verification-source-priority--validation-behavior) path and status.

After implementation and source review, re-check the accepted proposal against actual changes; proceed without re-asking if unchanged, or pause for revised approval if new actions, access, data, or cleanup are needed.

**Skipped required-check completion gate:** A skipped or pending proposal authorizes no check. If skipping verification conflicts with an approved plan requirement, record the gap and **obtain an explicit user decision waiving or amending that plan requirement before claiming `DONE` or `DONE_WITH_CONCERNS`**.

## Conditional, Base-Plumbing, Non-Blocking Preflight

- **When to run pre-build preflight:** ONLY when (a) the active source does not cover unchanged launch plumbing (a `verify-app` that is not fresh, no `verification-map.md` in fallback, or a plan that alters launch/runtime plumbing), OR (b) accepted checks require native desktop computer use, external auth/accounts, or brittle third-party services.
- **When to skip:** `verify-app` is fresh (`preflight: "SKIPPED_VERIFY_APP_FRESH"`), or in fallback a fresh `verification-map.md` exists with unchanged launch plumbing (`"SKIPPED_MAP_FRESH"`), or no targeted surface exists yet, so there is no base plumbing to probe (`"NOT_APPLICABLE"`). An existing CLI, API, or server is not unbuilt just because the plan adds behavior to it. Neither freshness skip applies under (b).
- **`verify-app` freshness (per level):** record `SKIPPED_VERIFY_APP_FRESH` only when ALL hold: validated `CURRENT` or non-breaking `OUTDATED`; every live level targeted by the accepted checks (`L1`/`L2`) is itself `confirmed` in `## Last Confirmed`; relevant plumbing is [unchanged since that level's recorded revision](#plumbing-unchanged-since-the-recorded-revision); the plan does not alter launch/runtime plumbing; and (b) does not apply. If any condition cannot be established, do not skip: run preflight. L0 confirmation alone never skips L1/L2 preflight.
- **Two-tier scope (never test unbuilt surfaces or behavior pre-change):**
  - **Tier 0 — Deterministic Smoke (Orchestrator, ~5s):** Run baseline L0 build/test check and check whether the dev server / health endpoint is *already listening*. **Reuse an already-healthy server** instead of launching a duplicate and failing on `EADDRINUSE`. When a targeted L1 is not fresh, also run the [L1 base plumbing probe](#l1-base-plumbing-probe).
  - **Tier 1 — Verifier Plumbing Preflight (only when browser/desktop/auth plumbing is not covered by a fresh source):** Confirm tool access + base app reachability (home/health URL loads, pixels visible, cleanup succeeds). Never require pre-change preflight to visit new routes, fixtures, or behaviors created by the plan. A desktop preflight that would use computer use requires its own just-in-time `Allow now`; otherwise limit it to non-computer-use reachability (process launches, window exists via CLI) or defer it to post-build.
- **On `READY`:** Orchestrator records confirmed facts (`verify-app`: only the observed levels' `Last Confirmed` lines, per the [boundary](#readwrite-boundary); fallback: creates/updates `verification-map.md`) and starts builder.
- **Run-level outcome**, over the targeted levels that already exist (if none do, `NOT_APPLICABLE`):
  - `READY`, if and only if each is already fresh or was observed ready during this preflight; `preflightFailureStage: null`.
  - `NOT_READY` with its `preflightFailureStage`, if any failed (the probe failed or could not run).
  - `DEFERRED_TO_POST_BUILD` with `preflightFailureStage: null`, if none failed but at least one non-fresh level was not observed, including for lack of a safe documented probe. No failure card is needed.
- **Per-level records:** whatever the run-level outcome, only levels observed ready may be updated in `verify-app`, subject to the [clean-plumbing rule](#clean-plumbing-rule-for-writes).
- **On `NOT_READY`:** Record `preflightFailureStage` (`launch`, `readiness`, `tool-discovery`, `surface-missing`, or `auth`) and present a 4-option card:
  1. `Proceed to build; resolve verification setup before live checks` *(Recommended for local server/preview quirks that do not block coding; records `preflight: "DEFERRED_TO_POST_BUILD"` and keeps the failed `preflightFailureStage`)*
  2. `Fix environment now and rerun preflight`
  3. `Adjust verification proposal`
  4. `Skip live verification` *(triggers the skipped required-check completion gate above if the plan requires live verification)*

A deferral confirms nothing for a level that failed or was not observed: record which levels those are and why. Their live checks stay required after build. Levels observed ready keep their own result.

### Plumbing Unchanged Since the Recorded Revision

The orchestrator checks this read-only, before build, for each targeted level against that level's own revision:

1. **Resolve a commit SHA:** `git -C <repo> rev-parse --verify --quiet "<revision>^{commit}"` must succeed and return an ID beginning with the recorded text. A branch or tag name, `no-git`, a non-git workspace, or an unresolvable SHA is insufficient evidence (a branch resolves to its current tip, so it proves nothing).
2. **List every change since it, working tree included:** `git -C <repo> diff --name-status --no-renames <revision> --` (committed, staged, unstaged, deleted) plus `git -C <repo> ls-files --others --exclude-standard` (untracked).
3. **Judge relevance** by [relevant plumbing](#relevant-plumbing).

Any relevant change, or one you cannot rule out, is drift: do not skip. This check never edits `verify-app` or creates a map.

### L1 Base Plumbing Probe

When preflight applies and a targeted L1 is not fresh (`unconfirmed`, drifted, insufficient evidence, or an unvalidated or breaking-old source), the orchestrator runs one safe, non-destructive, **documented** probe of the CLI or API as it exists now: from the source's Level 1 procedure or readiness signal (in fallback, the map or repository docs), such as `--help`, `--version`, a read-only list, or a health `GET`.

- Read the script first. No writes, seeds, migrations, resets, or deploys, and nothing outside the accepted proposal. Reuse a healthy server; use a documented cold launch only if the proposal covers it, and stop only what you started.
- Never probe behavior the plan has not built. A passing L0 or a listening port alone does not confirm L1.
- **Passes:** L1 is observed ready.
- **Fails or cannot run:** `NOT_READY` with its `preflightFailureStage`.
- **No safe documented probe:** do not invent one. L1 is not observed: record the reason and leave its record unchanged. The [run-level outcome](#conditional-base-plumbing-non-blocking-preflight) is `DEFERRED_TO_POST_BUILD` unless another level failed.

## Behavioral Verification & Test Graduation

Run accepted checks via the locked verifier after source review accepts the unit (`Checkpointed — vertical slices` runs runnable slice checks right after each slice). Run L1/L2 checks first; raise the just-in-time computer-use card only for the remaining L3 checks. Stop affected checks if unexpected actions, access, or cleanup are needed. Product defects found during verification return to `currentBuilder`, re-review within the unit's 3-pass budget, and repeat only authorized checks.

Whenever live verification catches a real defect or validates a repeatable core user flow, record a `graduationCandidates` entry in `metrics.json` recommending whether to codify it into a permanent automated test (Playwright/pytest/Vitest).
