# Git Worktree Waves Lifecycle (`agent-team-t3`)

`agent-team-t3` supports three team-board execution layouts:
- **`solo-se` (Compact Team — default for cohesive small/medium plans):** No worktrees and no Wave Integrator. The Senior Engineer implements directly on `feat/<slug>` across 1 or more sequential review waves (do not build Wave N+1 while Wave N review is pending unless PO explicitly authorizes overlap), runs full L0, transitions `building -> start-review`, dispatches a fresh Reviewer (different provider preferred when quota allows; sends `review-blocking` to SE), resets each wave (+ 1-line `wave-update` to PO if >1 wave), runs Cleanup Sweep & live verification (if approved), and completes.
- **`lead-builder` (Lead SE + Serial Builders — default for medium-to-large sequential plans):** No worktrees and no Wave Integrator. A Mid-tier Senior Engineer stays clean on architecture/contracts, absorbs tiny contract/glue edits directly, pre-declares `decisions`, and dispatches **cohesive slices (typically 2–5 related tasks / 1 logical deliverable)** to a single cheap or mid builder (`isolation: "shared"` on `feat/<slug>`). Each sequential builder commits cleanly, runs scoped L0, and records post-task contract `decisions` for the next slice; SE then runs full L0 and transitions directly `building -> start-review`.
- **`full-team` (Parallel Worktree Waves):** T3 Code's `delegate_task(..., isolation: "worktree")` creates each child checkout from committed `HEAD` in the active project's Git repository and leaves uncommitted working-tree edits out. This protocol keeps parallel waves race-free, reversible, and clean.

## 1. Pre-Flight & Multi-Repo Check

Before opening Wave 1, the Senior Engineer verifies:
1. **Git repository at project root:** Run `git rev-parse --show-toplevel`.
   - Local `delegate_task(..., isolation: "worktree")` operates on the active T3 project's Git repository. If the active T3 workspace is a non-Git parent folder containing multiple sub-repos, warn the Product Owner: either open the specific Git repository as the active T3 project for parallel worktrees, or run in `solo-se` / serialized `isolation: "shared"` mode.
2. **Clean working tree:** Run `git status --short`.
   - If unrelated uncommitted edits exist on the current branch, pause and ask the Product Owner whether to commit/stash them or start from a clean base before branching.
3. **Base & dedicated feature branch:** Record the starting `<baseBranch>` (`git branch --show-current`, typically `main`, matching the branch PO passed in the brief), then create and check out the agreed feature branch (e.g., `git checkout -b feat/<slug>`). All wave commits stay local on this branch until end-of-run closeout, and branches are never pushed or turned into PRs unless the user explicitly asks.

## 2. Wave 0 Bootstrap & Contract Freeze

- **Empty / unborn repos:** If `git rev-parse --verify HEAD` fails (greenfield repository with zero commits), do **not** launch `isolation: "worktree"` yet—Git cannot branch a worktree from an unborn `HEAD`. Run **Wave 0** as a single shared-checkout scaffold task (`isolation: "shared"`) that initializes the project skeleton, verifies L0, and makes the initial bootstrap commit on `feat/<slug>`.
- **Contract Freeze / Foundation (optional Wave 0):** Before fanning out parallel worktrees on any repo, SE may commit shared types, interfaces, schemas, central router/config registrations, or 1 golden exemplar directly on `feat/<slug>` (using the plan's `Foundation / Wave 0` slice if declared). Because every worktree branches from that commit, parallel tracks compile cleanly against shared contracts and never collide on central files.
- Once the foundation `HEAD` exists, proceed normally with Wave 1+ parallel worktrees.

## 3. Parallel Wave Execution (`full-team`, `Wave N`)

1. **Open Wave (`planning -> building`):**
   - Record `waveBaseCommit = git rev-parse HEAD` via `team_wave_transition(action: "open-wave", waveNumber: N, title: ..., baseCommit: waveBaseCommit)`.
   - Pre-declare cross-module interfaces, types, schemas, or routes via `team_record_decision` **before** dispatching builders so parallel UI/API/test builders build against one contract from Minute 0.
   - Keep tightly coupled component markup and CSS in the **same** builder/wave rather than splitting JSX in Wave N and its styles in Wave N+1.
2. **Dispatch Builders (`isolation: "worktree"`):**
   - Partition work into **2–4 cohesive continuous tracks** (typically 2–5 related tasks per track rather than 1-task micro-slices) with non-overlapping `ownedPaths`, reusing any architect-declared `Execution Strategy`. Keep sequential dependent chains (e.g., Tasks `1–3` → `4–6`) inside **one continuous track** whenever they fit comfortably in one builder's context so warm context is preserved and unnecessary wave barriers are avoided.
   - Assign every parallel builder an explicit **`Local Check Policy`** so parallel worktrees never trigger cross-track compile, typecheck, or shared-port/DB false alarms:
     - `scoped-unit` *(default for self-contained tracks)*: run ONLY the exact file-scoped test/lint command for `ownedPaths`; forbid full-app test/build commands.
     - `syntax-only`: track imports unmerged sibling code or sits mid-refactor; run file-local syntax/lint checks only and skip compile/tests until merge.
     - `deferred-to-merge`: monolithic toolchain or shared-port/DB test suite where parallel runs collide; skip worktree tests/builds completely and rely on the unified post-merge full L0 gate.
   - Pre-register each builder via `team_register_member` (omit `threadId`), pass `isolation: "worktree"` and `mode: "async"` on each `delegate_task`, bind each returned `childThreadId` via `team_register_member`, and end the turn to receive completion wakeups (never poll `task_status`).
   - Mid-flight contract revisions: a builder records the revision via `team_record_decision` and calls `team_prepare_message(..., kind: "contract-update")`. If the sibling is still `working`, `t3-team-board` permits a one-way `mode: "steer"` FYI; if the sibling already finished (`ready`/`done`), `t3-team-board` blocks waking the finished thread and leaves the decision on the board for merge reconciliation.
3. **Builder Ready Bar:**
   - Every builder runs ONLY its assigned `Local Check Policy` (never chasing compile/test failures outside `ownedPaths`), commits all changes on its worktree branch (never leaves dirty files), and calls `team_update_member(status: "ready", branch: ..., headSha: ..., handoffNote: ...)`.

## 4. Wave Integration & Full L0 Gate (`building -> integrating`, or Direct Review Shortcut)

1. **Direct Review Shortcut (skip Wave Integrator):**
   - Use this in `solo-se`, `lead-builder`, any single-builder `full-team` wave, **and any clean 2–3 track parallel wave with disjoint `ownedPaths`**.
   - Senior Engineer merges each builder branch onto `feat/<slug>` (`git merge --no-ff <branch> -m "wave-<N>: merge <memberId>"`), fixes minor cross-track wiring glue if any, runs the **full L0 gate once** on the unified `feat/<slug>` checkout, commits cleanly, and calls `team_wave_transition(action: "start-review", mergedCommit: <HEAD>)` directly from `building`.
2. **Dedicated Wave Integrator (`building -> integrating` — complex or 4+ builder waves):**
   - For heavy waves (4+ parallel builders or non-trivial overlapping integration), once all Wave N builders are `ready`, Senior Engineer calls `team_wave_transition(action: "start-integration")` and dispatches a disposable **Wave Integrator** (`isolation: "shared"` on `feat/<slug>`).
   - The Wave Integrator merges each builder branch in dependency order using `git merge --no-ff <branch> -m "wave-<N>: merge <memberId>"` so each builder's contribution remains inspectable and reversible.
   - Trivial glue (imports, barrel exports, minor recorded contract updates) is resolved inline; true semantic/architectural contradictions stop and escalate to the Senior Engineer (who either gives targeted guidance or dispatches a one-off conflict resolver).
   - Wave Integrator runs the **full L0 suite** (typecheck, lint, unit tests, build), commits any integration glue cleanly, and records `waveMergedCommit = git rev-parse HEAD`.

## 5. Wave Review & Post-Merge Blocking Fixes (`integrating|building -> reviewing`)

1. Senior Engineer calls `team_wave_transition(action: "start-review", mergedCommit: waveMergedCommit)`, pre-registers a fresh read-only **Wave Reviewer (Pass 1)** (different provider preferred when quota allows; same provider OK when tight), dispatches `delegate_task` against `git diff <waveBaseCommit>..<waveMergedCommit>`, and binds `threadId` via `team_register_member(runId, actorMemberId, memberId, threadId)`. If a reviewer dies on provider/quota failure before acting, mark it `team_update_member(runId, actorMemberId, memberId, status: "failed", handoffNote: ...)` so it does not consume a wave review slot.
2. Non-blocking findings (`minor`, `edge-case`, `polish`, `tech-debt`) are logged immediately to `team_backlog(action: "log")` and do **not** block the wave.
3. If `blocking` findings exist:
   - **Always routed to `senior-engineer`:** Reviewer sends `review-blocking` to `toRole: "senior-engineer"` (`mode: "queue"`). Direct `reviewer -> integrator` messaging is disabled in `policy.py` to prevent wakeup races and silent deadlocks on peer-queued Integrator turns.
   - **SE decides the fastest clean fix:** Dismiss invalid findings, apply trivial fixes directly on `feat/<slug>` (+ full L0 + commit), dispatch **one single focused fix builder** (`isolation: "shared"` on `feat/<slug>`, `waveNumber: N`) when no Integrator is active (including `lead-builder` and SE-merged parallel waves), OR send a `directive` (`mode: "queue"`) to the active **Wave Integrator** (when one was used) and wait for `fix-ready` / `dispute`. Re-run full L0 on `feat/<slug>` before delta review. Original Wave N parallel builders remain in stale worktrees and are NOT re-edited.
   - Senior Engineer then dispatches a **fresh delta-only `reviewer-pass2`** `delegate_task` (obeying T3's rule against sending `t3_thread_send` to a reviewer).
   - Hard cap enforced by `t3-team-board`: **2 fix+recheck rounds per wave** (Pass 1 → Fix 1 + Pass 2 → Fix 2 + Pass 3). Any 3rd blocking round or 4th reviewer registration is rejected and escalated to the Senior Engineer.

## 6. Wave Reset (`reviewing -> planning`)

Once Wave N passes review:
1. Senior Engineer calls `team_wave_transition(action: "reset-wave", waveNumber: N, endCommit: <HEAD>)`.
2. `t3-team-board` atomically marks every Wave N builder, integrator, and reviewer `retired`, records `endCommit` (the base commit for Wave N+1), and preserves all `decisions` and `issues` (Cleanup Backlog).
3. In `lead-builder` and `full-team` modes (and multi-wave `solo-se` runs), Senior Engineer sends a concise 1-line `wave-update` to `po-1` via `team_prepare_message(..., toRole: "product-owner", kind: "wave-update")` + `t3_thread_send`.
4. Wave N+1 starts with a completely fresh wave team—zero reviewer or builder context rot.

## 7. Final Cleanup Sweep, Live Verification, Merge Closeout & Final Report

1. After the last wave resets, Senior Engineer lists all open `team_backlog` issues and triages **every** open item (`complete-run` rejects runs with `openBacklogCount > 0`; `accepted-risk`/`wontfix` require a non-empty `resolutionNote`). If cleanup edits are needed, call `team_wave_transition(action: "start-cleanup")`, run **one focused Cleanup Sweep** on `feat/<slug>` (directly or via a `builder-cleanup` registered with `waveNumber: 0` / omitted) + full L0, and dispatch a delta `reviewer` (`waveNumber: 0` / omitted) if changes are material. Never invent phantom `waveNumber: N+1` entries during `cleanup` or `verifying`.
2. If live verification is approved, Senior Engineer calls `team_wave_transition(action: "start-verify")` and dispatches the Verifier against the committed `HEAD` of `feat/<slug>`. If live verification exposes defects that require code edits, commit the fix (directly or via a `waveNumber: 0` builder), re-run full L0, dispatch a delta `reviewer` (`waveNumber: 0`) for non-trivial fixes, and re-verify before completing.
3. **Final Commit & Merge-Back Closeout (before `complete-run`):**
   - **Ensure clean committed work:** Run `git status --short`. If any intended run edits remain uncommitted on `<featureBranch>`, stage only the intended files (never blindly `git add -A` stray temp artifacts, logs, or scratch screenshots), commit cleanly, and verify full L0 passes on that committed `HEAD` (re-verifying if tracked behavior changed after verification).
   - **Merge back into `<baseBranch>`** (when the Launch Card approved `merge-and-delete` and the team worked on a separate branch `<featureBranch> != <baseBranch>`):
     1. **Green gate:** Only merge when full L0 is green, `openBacklogCount == 0`, and approved live verification has no unresolved `FAIL` checks. Never merge a failed or aborted run—keep uncommitted/failed work isolated from `<baseBranch>`.
     2. **Safe checkout of `<baseBranch>`:** Run `git checkout <baseBranch>`. If `<baseBranch>` cannot be checked out cleanly (for example, `<baseBranch>` is already checked out in another Git worktree such as a primary repo checkout while running inside a T3 worktree thread), do **not** force checkout or modify the other worktree—leave `<featureBranch>` cleanly committed, report the worktree lock to `po-1`, and complete on `<featureBranch>`.
     3. **Fast-forward preferred merge:** Run `git merge <featureBranch>`.
        - When `<baseBranch>` has not diverged, Git fast-forwards cleanly and keeps the exact verified commit SHA (zero `unverifiedCommitDelta`).
        - If `<baseBranch>` advanced and Git creates a clean **non-FF merge commit**, re-run the **full L0 suite** on the merged `<baseBranch>` `HEAD` before completing, and disclose both the verified feature SHA and the merged `<baseBranch>` SHA in `final-report`.
        - If a **merge conflict** occurs, run `git merge --abort`, switch back to `<featureBranch>` so the committed work stays intact, and escalate a `blocker` to `po-1` (do not force-overwrite or silently drop changes).
     4. **Safe branch deletion:** Only after `<baseBranch>` cleanly contains `<featureBranch>` and L0 is green, delete the temporary branch with `git branch -d <featureBranch>` (never `-D`).
   - If the user chose `keep-feature-branch` on the Launch Card (or the run worked directly on `<baseBranch>` with no separate branch), skip the merge/deletion and keep the clean committed `HEAD` on the current branch.
4. Once closeout is done and all backlog items are triaged, Senior Engineer calls `team_wave_transition(action: "complete-run", finalCommit: <HEAD>, summary: ...)` (which closes active members and warns via `unverifiedCommitDelta` if `finalCommit` differs from the latest Verifier's `headSha`, such as after a non-FF merge commit), then **always** delivers `final-report` to `po-1` via `team_prepare_message(..., toRole: "product-owner", kind: "final-report", summary: ..., details: ...)` (non-empty `details` required) + `t3_thread_send` sending `formattedEnvelope` verbatim (`t3-team-board` explicitly allows `final-report` on `completed` runs). Include the final checked-out branch, final commit SHA, merge outcome (`fast-forward`, `merge-commit`, `kept on <featureBranch>`, `already on <baseBranch>`, or `deferred (<reason>)`), and whether `<featureBranch>` was deleted. Never push branches or open PRs unless explicitly asked.
