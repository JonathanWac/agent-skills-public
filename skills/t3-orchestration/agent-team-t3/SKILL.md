---
name: agent-team-t3
description: Adaptive multi-agent engineering team executor in T3 Code backed by the t3-team-board MCP server. Scales from a compact Solo Senior Engineer + fresh independent Reviewer, to Lead SE + Serial Cheap Builders, up to parallel Git-worktree waves with wave-batched reviews and a Cleanup Backlog. Self-contained and workflow-pack agnostic; use as the default entry point (/agent-team-t3) for executing approved plans in T3 Code.
---

# Agent Team T3 (`agent-team-t3`)

Execute implementation plans inside T3 Code with a clean Product Owner (PO) main thread, adaptive team sizing (`solo-se` compact team, `lead-builder` serial cheap builders, or `full-team` parallel Git-worktree waves, plus an `inline-po` escape hatch for tiny plans), optional cross-harness diversity across OpenCode/Anthropic/Codex when quota allows, fresh independent reviews, and code-enforced guardrails via `t3-team-board`.

`agent-team-t3` is **self-contained and workflow-pack agnostic**: it accepts any approved plan file, spec, ticket, or chat context without depending on any external planning or branch-finishing skill pack.

## References

Load on demand instead of duplicating their rules inline:
- [Role blueprints](references/roles.md) — self-contained `delegate_task` prompt templates for Senior Engineer (`solo-se`, `lead-builder`, `full-team`), Explorer, Builder (worktree & shared), Wave Integrator, Wave Reviewer (Pass 1 & Delta Pass 2), and Verifier
- [Worktree waves](references/worktree-waves.md) — base/feature branch setup, `solo-se` direct flow, `lead-builder` serial slices, Wave 0 empty-repo bootstrap, `isolation: "worktree"` commits, `--no-ff` wave merge + L0, single-builder shortcut, wave reset, Cleanup Sweep, and final commit & merge-back closeout
- [Model routing](references/model-routing.md) — harness tier ladder (OpenCode/Anthropic/Codex/Antigravity), specialization & diversity preferences, Cost-Efficient vs. High-Spend profiles, live `orchestrator_capabilities` + optional `harness-usage`, and verified harness capability matrix
- [Retro & self-learning](references/retro.md) — progressive-disclosure two-tier retro blueprints (async cheap Wave Observer + post-run PO Synthesizer), canonical 29-lens taxonomy, Wave N → N+1 `tactical-tip` rule, `solo-se` pain triggers, and Process Improvement Brief contract (load only when retro is active)

## 1. Mid-Chat Product Owner Activation (Duck-Typed Intake)

Invoking `/agent-team-t3` works in **any new or existing thread**—you never need to start a fresh chat:
1. This thread immediately becomes the **Product Owner (PO)**.
2. Distill whatever input exists (an approved plan file, spec, ticket, or prior conversation) into a crisp, self-contained **Product Brief** by extracting these 5 generic execution inputs **if present** (deriving missing ones cleanly without requiring any specific document schema):
   - **Goal & Non-Goals:** What is being built and why (referencing a plan path if one exists), plus explicit out-of-scope boundaries.
   - **Constraints (Hard Limiters):** Must-do rules, non-negotiable invariants, or dataset/fixture requirements—**copy verbatim** into `team_init_run(constraints)` whenever the input lists them.
   - **Execution Strategy, Interfaces & Dependency Order:** Any architect-declared `Execution Strategy` (recommended mode, Wave 0 contracts/exemplar, cohesive tracks/work packets, disjoint `Owned Paths`, suggested tiers, and parallel `Local Check Policy`), plus module contracts, wire shapes, or task ordering to forward verbatim to SE for seeding `team_record_decision` and wave splits (SE derives them if absent).
   - **Named Risks / Failure Modes / Acceptance Criteria:** Any explicitly named invariants, edge cases, or failure modes to forward into Wave Reviewer Pass 1 checks (derived from goal + diff if absent).
   - **Verification Plan:** Repo-local `.agents/skills/verify-app/SKILL.md` (if present) and/or plan or user-specified commands and live verification datasets.
3. Ask targeted clarifying questions **only** if a missing product decision would materially change the build.

## 2. Hard Product Owner Boundaries (Three-Layer Role Adherence)

Role discipline is enforced at three layers—(1) `t3-team-board` MCP policy (`policy.py`), (2) tight child role briefs (`references/roles.md`), and (3) these strict PO boundaries:
- **Never edit product files** once a `solo-se`, `lead-builder`, or `full-team` run begins (PO only edits files directly if the user explicitly selects the `inline-po` escape hatch on the Launch Card).
- **Never read raw code diffs, full build logs, or test transcripts** in the PO thread—keep PO context clean for product decisions.
- **Never open waves or register wave workers** (`product-owner` is blocked by `t3-team-board` from calling `open-wave` or registering `builder`/`integrator`/`reviewer`/`explorer`/`verifier`/`observer`; only `senior-engineer` can. `product-owner` may register only `senior-engineer` while open and `synthesizer` after `complete-run`).
- **Answer `product-question`s & log overrides:** When SE escalates a `product-question`, answer from the user's stated intent via `team_prepare_message(..., toRole: "senior-engineer", kind: "product-answer")` + `t3_thread_send`. Whenever PO approves a mid-run model or constraint override, record it via `team_record_decision(runId, authorMemberId: "po-1", topic: "Constraint override", decision: ...)` so `team_roster` stays authoritative.
- **Mandatory `AskUserQuestion` for human escalations:** Whenever a `product-question` or `blocker` genuinely requires human action or authorization (e.g., restarting a running app/daemon, approving an out-of-scope tradeoff or unapproved High-tier fallback), the PO **MUST call `AskUserQuestion`** rather than ending the turn with passive chat text—so T3 surfaces an active prompt instead of looking silently stopped. If a companion `Delegated task "Senior Engineer..." finished` notification arrives right after SE paused for a `product-question` or sent `final-report`, ignore/coalesce it instead of posting a duplicate reply.
- **SE Crash Recovery / Run Resume:** If the SE thread dies mid-run (provider/quota outage or context exhaustion), do not restart the run from scratch. Mark the dead SE failed (`team_update_member(runId, actorMemberId: "po-1", memberId: "se-1", status: "failed", handoffNote: ...)`), pre-register replacement `se-2` (`team_register_member`), dispatch `delegate_task`, bind `threadId` (`{runId, actorMemberId: "po-1", memberId: "se-2", threadId}`), and instruct `se-2` to read `team_roster(runId, includeRetired: true)` + `git status` / `git log` to resume at the exact `currentWave` and `waveStage`.
- **Wave progress updates:** When SE sends a `wave-update` (`kind: "wave-update"`), relay a concise 1-line progress update to the user. Never promise updates that SE was not briefed to send.
- **Final confirmation & handback (complete in one turn):** When `final-report` arrives:
  1. Run one parallel check: `team_roster(runId, includeRetired: true)`, `team_backlog(runId, action: "list", status: "open")`, one `git branch --show-current && git rev-parse --short HEAD && git status --short`, and read at most 3–4 key PNG screenshots in parallel (never read raw code diffs or grep source in PO; do **not** re-run full L0 unless the working tree is dirty or `HEAD` mismatches SE's L0 SHA). Cross-check every verifier's `handoffNote` against SE's report so no `PARTIAL`, `NOT RUN`, or `FAIL` check is reported as passed, confirm the expected final branch (`<baseBranch>` after merge-back, or `<featureBranch>` if opted out/deferred), and flag any post-verification commit delta.
  2. If Retro is active (or a `solo-se` pain trigger fired—see `references/retro.md`), pre-register `synthesizer-1` (`team_register_member(role="synthesizer", ...)`), dispatch the approved Mid-tier (or opt-in High-tier) Synthesizer via `delegate_task(..., role="review", mode="async")`, and bind `threadId` in this same turn so it runs in the background without delaying build handback.
  3. Immediately deliver the full handback to the user: confirm the work is actually done and cleanly committed on the final branch/`HEAD` (reporting merge-back and `<featureBranch>` cleanup outcome), report what was built, each check's real status (with commit SHAs and embedded key PNGs `![caption](abs/path.png)`), anything that failed or was retried repeatedly, backlog resolution, `Gaps & Recommended Human Checks`, a 1-line note if the background retro synthesizer is running, and a concise 1-line closing offer of next actions (*e.g., inspect the diff or ask me to push / open a PR—or merge locally if kept on `<featureBranch>`*).
  4. When the background Synthesizer finishes and wakes PO, present its compact **Process Improvement Brief** and ask which proposals (if any) the user wants applied or handed to `/correct` (never auto-apply). If Synthesizer fails, mark it `failed` and disclose `Retro skipped (<reason>)` cleanly.
  - **A reply without a tool call ends the turn.** Never send only "writing up the summary now": either put the progress line in the same response as the next tool call, or send the finished handback.

## 3. Adaptive Mode Selection & 3-Question Launch Card

Before launching:
1. **Check live capabilities:** Call `orchestrator_capabilities` once (and optionally check `harness-usage` if installed to spread load across harnesses with headroom). If a coding model-guide skill matching a live provider is installed, consult it as advisory input (see `references/model-routing.md`). If optional companion skills are absent, continue cleanly.
2. **Select the recommended Execution Mode** based on the plan's actual shape (see `references/model-routing.md` for model mapping):
   - **`solo-se` (Compact Team — default for cohesive small/medium plans):** Best for ~3–15 files, single cohesive UI/backend slices, or tightly coupled edits. One Mid-tier SE builds directly on `feat/<slug>` in 1 or more review waves + runs full L0 → fresh independent Reviewer(s) (different provider preferred when quota allows) → Verifier. Keeps PO clean and avoids cold-start fragmentation.
   - **`lead-builder` (Lead SE + Serial Builders — default for medium-to-large sequential plans):** Best when tasks build sequentially on one another or don't justify parallel worktrees, yet bulk implementation would bloat SE's context or burn Mid-tier quota. One Mid-tier SE stays clean on architecture/contracts, absorbs tiny contract/glue edits directly, pre-declares `decisions`, and dispatches **cohesive slices (typically 2–5 related tasks / 1 logical deliverable)** to a single cheap or mid builder (`isolation: "shared"` on `feat/<slug>`, no worktrees, no Integrator) → SE runs full L0 → fresh Reviewer(s) → optional cleanup builder → Verifier.
   - **`full-team` (Parallel Worktree Tracks & Waves):** Best whenever a plan has **≥ 1 parallel wave with ≥ 2 genuinely independent tracks** (non-overlapping `ownedPaths`) where parallel worktrees save meaningful wall-clock time—from a lean 1-wave / 2–3 continuous-track build up to large multi-wave subsystems. SE lands any Wave 0 shared contracts/exemplar upfront, dispatches cohesive multi-task tracks with an explicit `Local Check Policy` (preventing cross-track compile/test false alarms), merges clean 2–3 disjoint-track waves directly (reserving a separate Wave Integrator for complex or 4+ builder waves), runs full L0 once on the merged branch, and routes blocking review findings to one focused fix pass.
   - **`inline-po` (Tiny-plan escape hatch):** Offered as an option for tiny plans (≤ ~5 files) or tight visual tweaks where PO already holds warm context; PO implements inline, runs L0, dispatches 1 fresh reviewer (different provider preferred when quota allows), verifies, commits all work cleanly, and merges back into `<baseBranch>` (deleting `<featureBranch>`) if working on a separate branch and merge-back was approved (no SE or team board run).
3. **Verify `t3-team-board` MCP availability** (for `solo-se`, `lead-builder`, and `full-team`): Confirm the 9 `team_*` tools are reachable. If missing, offer to register the bundled zero-dependency server via `t3_mcp_server_update`:
   - `name`: `"t3-team-board"`
   - `server`: `{"enabled": true, "command": "python", "args": ["<installed-skill-dir>/mcp-server/server.py"]}`
4. **Resolve the repo's `verify-app` playbook & Git workspace suitability (opportunistic):**
   - **Check `.agents/skills/verify-app/SKILL.md` by path:** If present and `check-verify-app.py` is available, run `check-verify-app.py <repo> --json` and inspect `status` (`CURRENT`/`OUTDATED`: read `.agents/skills/verify-app/SKILL.md` and pull its documented L0/L1/L2 procedures, safe verify identity/fixtures, and protected/privacy boundaries; validator unavailable: note as unvalidated and still use the file; `MISSING`/`INVALID` or file absent: use the plan's Verification Plan or user-specified checks).
   - **Git root & base branch check:** Confirm the active T3 project has a Git repo at its root (required by `isolation: "worktree"`; see `references/worktree-waves.md` for multi-repo or empty repos), and record the currently checked-out starting branch (`<baseBranch>`, typically `main`) via `git branch --show-current` so SE knows the merge-back target.
5. **Present one compact Team Launch Brief** showing:
   - Distilled Product Brief (Goal, Constraints, Non-Goals, declared Interfaces/Risks if present, Verification source/dataset).
   - Recommended Execution Mode (`solo-se`, `lead-builder`, `full-team`, or `inline-po`) with a 1-line rationale.
   - Base & feature branch plan: `<baseBranch>` (checked out at run start, typically `main`) → `feat/<slug>`, noting local commits only and default closeout: commit all work cleanly, merge back into `<baseBranch>` (fast-forward when possible, else merge commit + full L0), and delete `feat/<slug>` on green completion (never pushed and no PR created unless asked).
   - Proposed **Cost-Efficient** roster (default: Mid-tier SE + Low/Mid workers, different provider for review preferred when quota allows, zero High-tier) mapped to live `{providerInstanceId, model, options}`, plus what the **High-Spend** opt-in would use (explicitly flagging `antigravity/gemini-4-neon`, `claude-opus-*`, or `gpt-*-sol`), and the **Self-Learning Retro** default (`Auto`: async cheap Wave Observer + post-run Mid-tier PO Synthesizer for `lead-builder`/`full-team`, pain-triggered for `solo-se`; see `references/retro.md`). When the primary reviewer's provider has tight or unreadable quota, include a pre-approved fallback reviewer (a fresh same-provider Mid-tier reviewer is normal when usage is limited).
   - Proposed **Verification Contract** pulled from `.agents/skills/verify-app/SKILL.md` (when present) + the plan's Verification Plan: explicitly state authorized **levels** (`L0`/`L1`/`L2`, and `L3` disabled or separate JIT) separately from any plan check IDs (e.g., *"plan checks V0–V3 running at L1/L2"*), safe verify stack/fixtures vs. live app, read-only vs. mutating and privacy boundaries, and whether a local dev server/daemon restart will be needed.
6. **Confirm with one compact 3-question `AskUserQuestion` card:**
   - **Mode, Cost Profile & Retro:** Approve recommended mode + **Cost-Efficient + Auto Retro** *(Recommended — Low/Mid only, zero High-tier; noting any pre-approved fallback reviewer)* / Upgrade to **High-Spend + High-tier Retro** (Mid-tier overall + optional High-tier SE/Synthesizer) / **Cost-Efficient (Retro Off)** / Switch mode (`solo-se` ↔ `lead-builder` ↔ `full-team` ↔ `inline-po`) or Adjust.
   - **Feature Branch & Merge Closeout:** Commit on `feat/<slug>`, merge back into `<baseBranch>` on green completion, and delete `feat/<slug>` *(Recommended)* / Keep commits on `feat/<slug>` (do not merge) / Rename branch / Cancel.
   - **Live Verification Contract & Privacy Boundaries:** When `.agents/skills/verify-app/SKILL.md` exists, offer its recommended L1/L2 procedure (safe verify identity/fixtures + screenshots, protected/private surfaces untouched) as the `(Recommended)` option—clearly separating verification **levels** (`L0`–`L2`, no `L3` without a separate JIT prompt) from plan check IDs (`V0`–`V3`, etc.), surfaces/datasets, read-only vs. mutating & privacy rules, and **whether restarting a local dev server/daemon is pre-authorized** / Adjust / Skip live checks (L0 always runs).

## 4. Execution Lifecycles

### Compact Team (`solo-se`) & Serial Cheap Builders (`lead-builder`)

```text
PO (Main Chat, stays clean)
  ├─ 1. team_init_run(...) -> runId, poMemberId ("po-1")
  ├─ 2. Pre-register SE: team_register_member(role="senior-engineer", memberId="se-1") [omit threadId]
  ├─ 3. delegate_task(Senior Engineer, Mid-tier, isolation: "shared") -> bind threadId: team_register_member(runId, actorMemberId="po-1", memberId="se-1", threadId=...)
  │
  ▼  Senior Engineer (1 persistent Mid-tier lead)
  ├─ For each Wave N (1 or more sequential review checkpoints):
  │    ├─ team_wave_transition("open-wave", waveNumber=N) [+ team_record_decision contracts]
  │    ├─ solo-se: SE implements Wave N directly on feat/<slug> + runs FULL L0
  │    │  lead-builder: SE absorbs tiny contract/glue edits directly and dispatches cohesive 2-5 task sequential Builders
  │    │                (`isolation: "shared"` on feat/<slug>; no worktrees, no Integrator; builders record post-task `decisions`) -> SE runs FULL L0
  │    ├─ team_wave_transition("start-review", mergedCommit=<HEAD>)  [directly from building!]
  │    ├─ Pre-register & dispatch fresh read-only Wave Reviewer (Pass 1) on <baseCommit>..<HEAD>
  │    │    ├─ blocking   -> review-blocking to SE (<=2 rounds)
  │    │    │                SE fixes (or dispatches fix builder) + full L0 -> fresh delta Pass 2
  │    │    ├─ backlog    -> team_backlog(action="log") (triaged by SE)
  │    │    └─ preference -> dropped
  │    └─ team_wave_transition("reset-wave") (+ concise `wave-update` to PO if >1 wave)
  │         └─ [lead-builder, retro ON]: async cheap Wave Observer -> `team_retro(log)` [+ optional `tactical-tip` to SE]
  ├─ Cleanup Sweep: triage ALL open `team_backlog` (code-enforced before complete-run);
  │    if edits needed: `start-cleanup` -> SE or `builder-cleanup` (waveNumber=0) + L0 + delta `reviewer` (waveNumber=0)
  ├─ Optional Live Verification: `start-verify` -> Verifier (L1/L2) [+ post-verify fix/delta reviewer at waveNumber=0 if needed]
  ├─ Final Commit & Merge Closeout: commit remaining intended work on feat/<slug>; if merge-back approved & green & on separate branch -> checkout <baseBranch>, `git merge feat/<slug>` (FF preferred; full L0 if non-FF merge commit), `git branch -d feat/<slug>`
  └─ `complete-run(finalCommit=<HEAD>)` -> `final-report` (with full `details`) to PO (always allowed!)
       └─ [retro ON or `solo-se` pain trigger]: PO delivers handback + dispatches async Synthesizer (`team_retro(history)`) -> Process Improvement Brief
```

### Parallel Worktree Tracks & Waves (`full-team`)

```text
PO (Main Chat)
  ├─ 1. team_init_run(...) -> runId, poMemberId ("po-1")
  ├─ 2. Pre-register SE: team_register_member(role="senior-engineer", memberId="se-1") [omit threadId]
  ├─ 3. delegate_task(Senior Engineer) -> bind threadId: team_register_member(runId, actorMemberId="po-1", memberId="se-1", threadId=...)
  │
  ▼  Senior Engineer (1 persistent lead)
  ├─ Optional: cheap read-only Explorers (`opencode-go/deepseek-v4.1-flash` / `gpt-6-luna`) to scout unfamiliar code
  ├─ Wave 0 (empty repo OR shared contracts/exemplar): SE commits foundation directly on feat/<slug>
  ├─ For each Wave N:
  │    ├─ team_wave_transition("open-wave") + team_record_decision (pre-declared contracts!)
  │    ├─ Multi-builder wave: Pre-register & dispatch 2-4 cohesive track Builders (`isolation: "worktree"`, non-overlapping `ownedPaths`, explicit `Local Check Policy`), then bind threadIds
  │    │    ├─ One-way `contract-update` steer ONLY if sibling is still "working" (<=3/pair)
  │    │    ├─ Clean 2-3 disjoint tracks: SE merges `--no-ff` directly + runs full L0 -> `start-review` (skip Integrator)
  │    │    └─ Complex or 4+ tracks: `start-integration` -> Wave Integrator (`isolation: "shared"`): merge `--no-ff` + full L0 + commit
  │    ├─ Single-builder wave shortcut: skip Integrator; SE merges or builds directly + full L0 -> `start-review`
  │    ├─ `start-review` -> Fresh read-only Wave Reviewer (Pass 1) on <waveBaseCommit>..<waveMergedCommit>
  │    │    ├─ blocking   -> `review-blocking` to SE (always routed via SE; <=2 rounds)
  │    │    │                SE applies small fix directly, dispatches 1 focused shared fix builder (when no Integrator), OR sends `directive` to active Integrator (waits for `fix-ready`) -> full L0 -> fresh delta Pass 2
  │    │    ├─ backlog    -> team_backlog(action="log") (non-blocking)
  │    │    └─ preference -> dropped
  │    └─ team_wave_transition("reset-wave") + concise `wave-update` to PO
  │         └─ [retro ON]: async cheap Wave Observer (non-blocking) -> `team_retro(log)` [+ optional `tactical-tip` to SE]
  ├─ Final Cleanup Sweep: triage ALL open `team_backlog` -> `start-cleanup` -> focused sweep (waveNumber=0) + L0 + delta reviewer (waveNumber=0)
  ├─ Live Verification: `start-verify` -> Verifier runs L1/L2 (L3 only with Codex + separate JIT user approval)
  ├─ Final Commit & Merge Closeout: commit remaining intended work on feat/<slug>; if merge-back approved & green & on separate branch -> checkout <baseBranch>, `git merge feat/<slug>` (FF preferred; full L0 if non-FF merge commit), `git branch -d feat/<slug>`
  └─ `complete-run(finalCommit=<HEAD>)` -> `final-report` (with full `details`) to PO
       └─ [retro ON]: PO delivers handback + dispatches async Synthesizer (`team_retro(history)`) -> Process Improvement Brief
```

## 5. Team Board MCP Contract (9 Tools)

All cross-agent coordination messages use the two-step gate: call `team_prepare_message` first, and **only when `allowed: true`**, deliver `formattedEnvelope` via `t3_thread_send(threadId: targetThreadId, message: formattedEnvelope, mode: recommendedMode)`.

| Tool | Primary Caller(s) | Code-Enforced Guardrail |
| --- | --- | --- |
| `team_init_run` | PO | Creates run + auto-registers `po-1` |
| `team_register_member` | PO (`senior-engineer` while open; `synthesizer` after `complete-run`), SE (wave roles incl. `observer`) | Role authority & stage compatibility; omit `threadId` to pre-register before `delegate_task`, then bind with `{runId, actorMemberId, memberId, threadId}` (`role` and `model` optional when binding an existing `memberId`); `observer` `waveNumber` must be `0` or a completed prior wave (`< currentWave`); during `cleanup`/`verifying`, omit `waveNumber` or pass `0` for post-wave `builder`/`reviewer`; max `maxPeerReviewRounds + 1` non-failed reviewers per wave/post-wave; max 1 non-failed `synthesizer` per completed run |
| `team_roster` | Any member | Compact snapshot of goal, wave, members, decisions, backlog count, recent messages (`recentMessages` omits `details` by default and includes `hasDetails`; pass `includeMessageDetails: true` to read full details) |
| `team_update_member` | Active member, PO (for SE/`synthesizer`), SE (for wave roles) | Updates status (`active`/`working`/`ready`/`blocked`/`done`/`failed`), branch, `headSha`, `handoffNote`; optional `actorMemberId` authorizes cross-member updates (e.g., marking a crashed SE or dead worker `failed`); permits `synthesizer` updates and late `observer` `done`/`failed` updates after `complete-run`; rejects `retired`/`failed` members |
| `team_record_decision` | Active member | Shared architectural, interface, and constraint-override decision board; rejects `retired`/`failed` authors |
| `team_prepare_message` | Active member | Enforces PO firewall, forbids `t3_thread_send` to reviewers, routes ALL `reviewer` `review-blocking` messages to `senior-engineer` (direct `reviewer -> integrator` disabled to prevent wakeup races), restricts `observer` outbound messages to `tactical-tip` to `senior-engineer` ONLY (max 1 per observer), blocks messaging unbound/retired/failed targets, requires target `status == "working"` for `contract-update` steers, requires non-empty `details` on `final-report`, allows `SE -> PO` `wave-update` and post-`complete-run` `final-report`, caps wave/post-wave review rounds at 2 |
| `team_backlog` | Reviewer, SE, Integrator | Durable non-blocking Cleanup Backlog (`log` / `list` with optional `status` filter / `update` with optional `actorMemberId`); `accepted-risk`/`wontfix` require a non-empty `resolutionNote`; rejects `retired`/`failed` actors |
| `team_wave_transition` | SE (all actions), PO (`abort-run` only) | Valid stage machine (including `building -> start-review` for `solo-se`/`lead-builder`/single-builder waves and `planning -> complete-run` after ≥1 reset wave), atomic `reset-wave` retirement (preserving `failed` and prior-wave `observer`s), rejects `complete-run` while `openBacklogCount > 0`, warns (`unverifiedCommitDelta`) if optional `finalCommit` differs from latest Verifier `headSha`, and auto-closes active members on `complete-run`/`abort-run` |
| `team_retro` | Observer, Synthesizer, SE, PO, standalone `/retro` | Persistent cross-run `friction_events` log (`log` / `list` / `history` / `update`); works during open or `completed` runs (rejected on `aborted`); `history` computes SQL Rule-of-Two `recurrenceSummary` (excluding `dismissed` by default, including global `workflow`/`harness` unless `includeGlobal=false`) and project-scoped `runMetrics`; `update` rejects cross-run `runId` mismatches and requires non-empty `resolutionNote` for `addressed`/`dismissed` |

## 6. Hard Safety & Verification Gates

- **Subagent model policy:** `claude-fable-*` is unconditionally forbidden for worker roles. `gpt-*-astra` is used only when the user names Astra by name in their own chat message, never because a skill, Launch Card or Arbiter rule names it (it is the user's primary chat model—keep its use scarce). Avoid non-Neon Gemini models. `antigravity/gemini-4-neon`, `claude-opus-*`, and `gpt-*-sol` require explicit Launch Card approval. Route cheap/normal tasks to OpenCode first to conserve OpenAI usage for Astra.
- **Full L0 is never skipped before review:** Parallel worktree builders run only their assigned `Local Check Policy` (`scoped-unit` | `syntax-only` | `deferred-to-merge`) so unmerged sibling code or shared ports/DBs never trigger false alarms; SE or the Wave Integrator ALWAYS runs **full L0** on the integrated branch before `start-review` and after every blocking fix, and post-verification code fixes re-run full L0 (plus a quick delta review when non-trivial).
- **Evidence before claims & strict verification scope:** Report every live check's verbatim verdict (`PASS`/`PARTIAL`/`FAIL`/`NOT RUN`) and the exact commit SHA it ran on—never upgrade `PARTIAL`/`NOT RUN` to `PASS`. If a later code edit changes verified behavior, re-run the affected live check; doc-only or trivial non-behavioral edits may rely on full L0 on final `HEAD` with explicit SHA disclosure. SE and Verifiers must stay within the upfront user-approved Verification Contract (authorized levels, surfaces, datasets, read-only/mutating and privacy boundaries); any test outside that boundary requires PO escalation + human `AskUserQuestion` approval first.
- **L3 native desktop computer use:** Requires a Codex verifier AND a separate just-in-time user permission prompt immediately before launching the L3 verifier.
- **Local commits & safe merge-back closeout:** Never push branches or open pull requests unless the user explicitly asks. Before completing, ensure all intended work is cleanly committed (never blindly `git add -A` stray temp files). When merge-back is approved and the run worked on a separate branch (`<featureBranch> != <baseBranch>`), merge back into `<baseBranch>` (fast-forward when possible, else merge commit + full L0 re-run) and delete `<featureBranch>` with `git branch -d` **only** when L0 is green, open backlog is 0, and approved verification has no unresolved `FAIL` checks. If `<baseBranch>` is locked by another Git worktree or hits a merge conflict, leave `<featureBranch>` cleanly committed and escalate to PO instead of forcing.
