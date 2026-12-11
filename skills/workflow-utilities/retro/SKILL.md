---
name: retro
description: Use only when explicitly invoked via /retro to run a process retrospective or cross-run evolution review on a thread, an agent-team-t3 or dynamic-plan-execution-t3 run, or accumulated run history, routing repo mistake classes to /correct and proposing evidence-backed workflow/skill/routing improvements without auto-editing.
disable-model-invocation: true
---

# Retro — Process Retrospective & Evolution Review

Diagnose why an agent session, team execution, or sequence of runs lost time, tokens, or quality—and propose targeted, high-leverage improvements without bloating instructions or auto-editing anything.

**Core separation of concerns:**
- **`/retro` (process & harness evolution):** Mines execution traces, plan-vs-actual evidence, `t3-team-board` history, and transcripts (`t3_thread_read`). Proposes ranked workflow/skill/policy/routing changes for user approval.
- **`/correct` (repository hardening):** Fixes recurring *codebase* mistake classes mechanically in the target repo. Whenever `/retro` uncovers a codebase root cause, route it cleanly to `/correct` (or `verify-app`) instead of adding prose to workflow skills.

## 1. Detect Mode From Arguments or Context

Select one mode automatically (or combine if the user supplies both a run and `--history`):

1. **Session / Thread Retro (`/retro` or `/retro <threadId>`):**
   - Inspect the current conversation context (or call bounded `t3_thread_read(threadId, view="activity", limit=40, maxCharsPerItem=2000)`—never call `t3_thread_read` on an in-flight child thread).
   - Compare any approved plan/goal against actual files, checks, retries, and escalations.
   - Classify each material divergence as `good divergence` (reality improved on the plan), `planning defect`, `execution defect`, `one-time exception`, or `safety/correctness incident`.
2. **Executor Run Retro (`/retro <runId>` or `/retro <evidence-dir>`):**
   - For an `agent-team-t3` run: call `team_retro(action="history", runId="<runId>", includeRunMetrics=true)`, `team_roster(runId, includeRetired=true, includeRecentMessages=50, includeMessageDetails=true)`, and `team_backlog(runId, action="list")`. If a painful wave had no Wave Observer logs, inspect only the painful finished child threads via bounded `t3_thread_read(view="activity")` and optionally log missing events via `team_retro(action="log", runId="<runId>", actorMemberId="po-1", ...)` (a `done` `po-1` is permitted to log on completed runs).
   - For a `dynamic-plan-execution-t3` run: read `<evidence-dir>/observations.jsonl`, `execution-report.md`, `metrics.json`, and `observation-retro.md` (if present).
3. **Cross-Run Evolution Review (`/retro --history [projectRoot]`):**
   - Call `team_retro(action="history", projectRoot=<optional>, includeRunMetrics=true)` (if `t3-team-board` MCP is available) and inspect any local `observations.jsonl` files in the workspace.
   - Analyze multi-run recurrence (`meetsRuleOfTwo == true`), empirical model failure/review-round trends (`failedMembersByModel`, `avgReviewRounds`), repeated policy rejections (`topPolicyRejections`), repeatable live catches worth graduating to L0 tests, and stale prose rules ready to **prune**.

## 2. Canonical Lens Taxonomy (29 Shared Lenses)

Use the same lenses as `agent-team-t3/references/retro.md` and `dynamic-plan-execution-t3/references/observation-mode.md`:

- **Reviewer:** `nitpick-loop`, `severity-inflation`, `scope-drift`, `whiplash`, `disproportionate-hardening`, `malformed-review`
- **Builder:** `false-validation-claim`, `builder-scope-creep`, `test-weakening`, `premature-done`, `evidence-free-dispute`, `brief-violation`
- **Verifier:** `unviewed-visual-claim`, `tab-leak`, `surface-overreach`
- **Arbiter / Final:** `hedged-verdict`
- **Orchestrator / Skill:** `rule-misfire`, `brief-gap`, `skill-ambiguity`, `cost-hotspot`, `route-fit`
- **Team / Process:** `command-thrash`, `contract-mismatch`, `merge-conflict`, `policy-rejection`, `harness-tool-friction`, `verification-gap`, `plan-defect`
- **Positive:** `worked-well`

## 3. Anti-Bloat Discipline (Rule of Two & Enforcement Ladder)

1. **Evidence over impression:** Cite exact `runId`, `eventId`, `memberId`, `file:line`, `msgId`, `issueId`, or command output for every finding. Never fabricate or extrapolate.
2. **Rule of Two (`change` vs. `watch`):**
   - Label a recommendation **`change`** ONLY when it has occurred **≥2 times** (across waves/runs, or `meetsRuleOfTwo == true`) OR when it is a high-severity safety, correctness, or fabricated-evidence failure.
   - Label a single-run, low/medium event **`watch`** (log or mark `watching` via `team_retro(action="update")`, but do **not** add a new prose rule for a one-off fluke).
3. **Rank every fix strictly by `/correct`'s Enforcement Ladder (strongest → weakest):**
   1. `architecture-or-policy` — code architecture, single source of truth, or `t3-team-board` MCP policy guardrail.
   2. `type-lint-ci` — type constraint, lint rule, or CI/validator check.
   3. `behavior-test-or-verify-app` — regression test or graduated `verify-app` check.
   4. `skill-prompt` — targeted skill/blueprint edit, OR **`prune-rule`** to delete redundant/obsolete prose once a mechanical check replaces it.
   5. `docs-prose` — last resort, only for genuine judgment calls.
4. **Never auto-edit:** Do not modify product code, skills, hooks, `AGENTS.md`, or external trackers during `/retro`. Wait for the user to select which items to apply.

## 4. Output: Process Improvement Brief

Keep the reply compact and cap actionable recommendations at the **top 3–5 highest-leverage items**:

1. **Snapshot:** Scope analyzed (thread / run / cross-run history), models/modes, divergence counts or lens counts, and key metrics (review rounds, failures, policy rejections).
2. **Target Repo Recommendations (`/correct` & `verify-app` handoff):** Codebase mistake classes with evidence, recurrence count, recommended enforcement level, and a ready-to-run `/correct` or `verify-app` action (or `None`).
3. **Workflow / Skill / Policy Recommendations:** Ranked `change` vs. `watch` proposals citing exact file + section, enforcement level (including `prune-rule` candidates), and concise before/after intent (or `None`).
4. **Model Routing Notes:** Empirical `route-fit` findings kept separate from prompt edits (or `None`).
5. **Keep As-Is:** Concrete `worked-well` items that future edits should not regress.

Close with a 1-line prompt asking which numbered items (if any) the user wants applied—or handed off to `/correct`.
