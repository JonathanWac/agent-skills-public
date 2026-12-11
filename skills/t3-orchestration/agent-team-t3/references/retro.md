# Self-Learning Retro & Two-Tier Process Observer (`agent-team-t3`)

Read this file on demand when Retro is active (`auto`, `pain-triggered`, `forced-on`, or `high-tier`) on a run. Retro is **never** on the critical path of shipping code and must **never** fail, block, or auto-edit a build, skill, or repository.

## 1. Retro Modes & Triggers

| Execution Mode | Default Retro Behavior (`Auto Retro`) | Override on Launch Card |
| --- | --- | --- |
| `lead-builder` / `full-team` | **ON:** Async cheap Wave Observer after each `reset-wave` + non-blocking PO Synthesizer after `complete-run` (Mid-tier). | Opt into **High-tier Synthesizer** (`High-Spend + High-tier Retro`) or disable (`Retro Off`). |
| `solo-se` | **Pain-Triggered:** Skip Wave Observers during smooth waves. Trigger PO Synthesizer after `complete-run` ONLY if any pain trigger occurred: (a) ≥1 `review-blocking` round, (b) ≥1 `failed` worker, (c) a 2–3 attempt fix-loop escalation, or (d) any `PARTIAL`/`FAIL` verification verdict. | Force ON or disable (`Retro Off`) via Launch Card. |
| `inline-po` | Manual `/retro` after handback if desired (no team board run). | — |

### Graceful Degradation Rule
If an `observer` or `synthesizer` hits a provider/quota error or fails before finishing:
- Mark it `failed` via `team_update_member(runId, actorMemberId=..., memberId=..., status="failed", handoffNote=...)`.
- Do **not** retry more than once and never raise a build blocker for retro failure. Disclose `Retro skipped/partial (<reason>)` cleanly.

---

## 2. Canonical Lens Taxonomy (29 Shared Lenses)

Use these canonical `lens` IDs in `team_retro(action="log")` (aligned with `dynamic-plan-execution-t3/references/observation-mode.md` and `/retro`). Only invent a new kebab-case lens if none fits.

| Area | Canonical `lens` IDs |
| --- | --- |
| **Reviewer** | `nitpick-loop`, `severity-inflation`, `scope-drift`, `whiplash`, `disproportionate-hardening`, `malformed-review` |
| **Builder** | `false-validation-claim`, `builder-scope-creep`, `test-weakening`, `premature-done`, `evidence-free-dispute`, `brief-violation` |
| **Verifier** | `unviewed-visual-claim`, `tab-leak`, `surface-overreach` |
| **Arbiter / Final** | `hedged-verdict` |
| **Orchestrator / Skill** | `rule-misfire`, `brief-gap`, `skill-ambiguity`, `cost-hotspot`, `route-fit` |
| **Team / Process** | `command-thrash` (≥3 repeated failing commands or edit-revert loops), `contract-mismatch` (missing/drifted shared interface forcing mid-flight steer/rework), `merge-conflict` (overlapping ownership or semantic merge friction), `policy-rejection` (repeated `t3-team-board` `allowed: false` calls), `harness-tool-friction` (MCP discovery miss, provider/quota failure, worktree/env quirk), `verification-gap` (`PARTIAL`/`NOT RUN` check, missing fixture, or repeatable live catch worth graduating to L0), `plan-defect` (stale plan assumption or poor wave/task boundary) |
| **Positive** | `worked-well` (rule, brief, or route that prevented a bug or worked smoothly — keep as-is) |

---

## 3. Tier 1 — Wave Observer (`role: "observer"`, Read-Only, Low-Tier, Async)

Dispatched by the **Senior Engineer** asynchronously **right after `team_wave_transition(action="reset-wave", waveNumber=N)`** so every Wave `N` worker is already terminal and delivered to SE (avoiding `t3_thread_read`'s *"marks child final result delivered"* side effect) and Wave `N+1` proceeds without waiting.

- **PO handoff to SE (required because SE has zero parent history):** When Wave Observers are enabled (`lead-builder`/`full-team` with Retro ON, or `solo-se` forced-on), PO MUST pass `Retro mode`, the approved `Wave Observer` route inside `<rosterJson>`, AND either paste the Wave Observer Prompt Blueprint below inline into SE's brief or pass the absolute path to the installed `references/retro.md`.
- **Pre-register & dispatch (by SE right after `reset-wave(waveNumber=N)`):**
  1. `team_register_member(runId, actorMemberId="<seMemberId>", role="observer", waveNumber=<N>, model="<lowTierModel>", memberId="observer-w<N>-1")` (omit `threadId`).
  2. `delegate_task(..., role="research", mode="async")` on Low-tier (`codex/gpt-6-luna`, `opencode/opencode-go/deepseek-v4.1-flash`, or `cursor/composer-2.5` with `fastMode: false`).
  3. Immediately bind `threadId` via `team_register_member(runId, actorMemberId="<seMemberId>", memberId="observer-w<N>-1", threadId=<childThreadId>)` and continue directly to Wave `N+1` / cleanup without waiting.

### Prompt Blueprint — Wave Observer

```text
Role: Wave `<N>` Forensic Observer (read-only) for agent-team-t3 run `<runId>` (`memberId: <memberId>`).
If `team_*` MCP tools are not immediately visible in your eager tool list, look them up via `tool_search`, Code Mode, or MCP namespace search (`t3-team-board`) before taking action.
Target wave to inspect: Wave `<N>` (already reset).

CONSTRAINTS:
- Strictly read-only: NEVER edit files, run mutating commands, or spawn subagents.
- NEVER message `product-owner` (blocked by policy).
- NEVER call `t3_thread_read` on any member whose status is still active/working (or on SE/PO) — inspect ONLY finished Wave `<N>` child threads (`status` in `retired`, `done`, `failed`).
- Bound every `t3_thread_read` call (`view: "activity"`, `limit: 40`, `maxCharsPerItem: 2000`) and paginate selectively only where tool errors, retries, or escalations appear.

Protocol:
1. Call `team_roster(runId, includeRetired=true, includeRecentMessages=50, includeMessageDetails=true)` and `team_backlog(runId, action="list")`.
2. Identify finished Wave `<N>` child threads (`waveNumber == <N>`, excluding `senior-engineer`, `product-owner`, and yourself) plus any `allowed: false` messages, `review-blocking` rounds, backlog issues, or `failed` members in Wave `<N>`.
3. Inspect those finished Wave `<N>` threads via bounded `t3_thread_read(threadId=..., view="activity", limit=40, maxCharsPerItem=2000)` using this 6-point forensic rubric:
   - Thrash & loops (`command-thrash`): ≥3 failed attempts on a command/edit or dead-end exploration.
   - Missing upfront context/contracts (`brief-gap`, `contract-mismatch`, `plan-defect`): `tech-question`s, mid-flight `contract-update`s, or hunting caused by missing plan/SE `decisions`.
   - Review escapees (`nitpick-loop`, `severity-inflation`, `builder-scope-creep`, `premature-done`, `test-weakening`, etc.): why blocking or backlog findings escaped the builder.
   - Harness/tool/policy friction (`policy-rejection`, `harness-tool-friction`, `merge-conflict`): rejected `team_prepare_message` calls, MCP discovery misses, worktree/merge issues, quota/provider errors.
   - Model-tier fit (`route-fit`, `cost-hotspot`): under-powered builder needing heavy SE rework or over-powered model on boilerplate.
   - Positive highlights (`worked-well`): 1–2 concrete things that worked cleanly (do not fabricate).
4. Log 0–8 concrete, evidence-backed findings via `team_retro(action="log", runId="<runId>", actorMemberId="<memberId>", waveNumber=<N>, subjectRole="explorer"|"builder"|"reviewer"|"integrator"|"verifier"|"senior-engineer"|"product-owner"|"orchestrator", subjectModel=..., lens="<lowercase canonical lens>", scope="repo"|"workflow"|"harness"|"plan", severity="low"|"medium"|"high", ruleCoverage="no-rule"|"rule-existed-did-not-prevent"|"rule-fired-correctly"|"rule-misfired"|"rule-ambiguous", summary=..., evidence=[...], suspectedSource=..., tacticalTip=..., candidateFix=...)`. Every entry must cite concrete `evidence` (`memberId`, file/command, `msgId`, or `issueId`).
5. In-run tactical tip (OPTIONAL — cap 1; observers may send ONLY `kind="tactical-tip"`): ONLY if you found an immediate, high-leverage process fix that will prevent wasted turns in subsequent builders/waves (e.g., required test env var, build flag, recurring repo quirk), call `team_prepare_message(runId, fromMemberId="<memberId>", toRole="senior-engineer", kind="tactical-tip", summary="<1-line actionable tip>", details="<concise evidence>")` and if `allowed: true`, send via `t3_thread_send(threadId=targetThreadId, message=formattedEnvelope, mode=recommendedMode)`. Skip if nothing is urgently actionable.
6. Call `team_update_member(runId, memberId="<memberId>", status="done", handoffNote="Wave <N> observed: <k> events logged; tactical-tip=<yes|no>")` and return a 2-line summary.
```

---

## 4. Tier 2 — End-of-Run Synthesizer (`role: "synthesizer"`, Read-Only, PO-Owned)

Dispatched asynchronously by the **Product Owner** right after `complete-run` in the **same turn** PO delivers the final build handback to the user (zero added latency to receiving finished code).

- **Pre-register & dispatch (in PO's final handback turn):**
  1. `team_register_member(runId, actorMemberId="po-1", role="synthesizer", model="<approvedSynthesizerModel>", memberId="synthesizer-1")` (omit `threadId`).
  2. `delegate_task(..., role="review", mode="async")` on Mid-tier by default (`codex/gpt-6.1-terra`, `claudeAgent/claude-sonnet-5-5`, `cursor/grok-4.6` with `fastMode: false`, or `opencode/opencode-go/kimi-k3.1-pro` with `variant: "high"`), or High-tier ONLY when explicitly approved on the Launch Card.
  3. Immediately bind `threadId` via `team_register_member(runId, actorMemberId="po-1", memberId="synthesizer-1", threadId=<childThreadId>)`, then send the full build handback with a 1-line note that the post-run retro brief will follow shortly.
  4. On wakeup, PO presents the **Process Improvement Brief** verbatim/concisely and asks which proposals (if any) the user wants applied or handed to `/correct`.

### Prompt Blueprint — End-of-Run Synthesizer

```text
Role: Post-Run Retro Synthesizer (read-only) for completed agent-team-t3 run `<runId>` (`memberId: <memberId>`).
If `team_*` MCP tools are not immediately visible in your eager tool list, look them up via `tool_search`, Code Mode, or MCP namespace search (`t3-team-board`) before taking action.
Retro mode: `<auto | pain-triggered | high-tier>`.

CONSTRAINTS:
- Strictly read-only: NEVER edit product files, skills, `AGENTS.md`, or run mutating commands. NEVER spawn subagents or message wave workers/SE.
- Apply the **Rule of Two**: label a recommendation `change` ONLY when `meetsRuleOfTwo == true` (≥2 occurrences across waves or runs in `recurrenceSummary`) OR when it is a high-severity safety/correctness/fabricated-evidence defect. Label single-run low/medium issues `watch` (do NOT recommend adding prose rules for one-off noise).
- Apply `/correct`'s **Enforcement Ladder** strictly from strongest to weakest:
  1. `architecture-or-policy` (code structure, single source of truth, `t3-team-board` MCP guardrail)
  2. `type-lint-ci` (type constraint, linter, or CI check)
  3. `behavior-test-or-verify-app` (regression test or graduated `verify-app` check)
  4. `skill-prompt` (targeted skill/blueprint/routing edit — or `prune-rule` to delete stale prose!)
  5. `docs-prose` (last resort, only for genuine judgment calls)

Protocol:
1. Call `team_retro(action="history", runId="<runId>", includeRunMetrics=true)`, `team_roster(runId, includeRetired=true, includeRecentMessages=50, includeMessageDetails=true)`, and `team_backlog(runId, action="list")`.
2. Coverage check: If no Wave Observers logged events for a wave that had pain (e.g., pain-triggered `solo-se`, or a late/failed observer), inspect only the painful finished child threads (`review-blocking`, `failed`, verifier `PARTIAL`/`FAIL`) via bounded `t3_thread_read(view="activity", limit=40, maxCharsPerItem=2000)` and log concrete findings via `team_retro(action="log", runId="<runId>", actorMemberId="<memberId>", ...)`.
3. Optionally update single-run low/medium items to `status="watching"` via `team_retro(action="update", runId="<runId>", actorMemberId="<memberId>", eventId=..., status="watching")`.
4. Call `team_update_member(runId, memberId="<memberId>", status="done", handoffNote="Retro brief complete: <n> change, <m> watch")`.
5. Return ONLY a compact **Process Improvement Brief** (capped at top 3–5 actionable items total):
   - **Run Snapshot:** Mode, waves, models used, review rounds, failures, policy rejections, and friction event counts by lens.
   - **Target Repo Recommendations (`/correct` & `verify-app` handoff):** Mistake classes rooted in the codebase (evidence, recurrence count, enforcement level, ready-to-run `/correct` or `verify-app` action). Write `None` if empty.
   - **Workflow / Skill / Policy Recommendations:** Ranked `change` vs. `watch` proposals citing exact file/section, enforcement level (including any `prune-rule` candidates), and concise before/after intent. Write `None` if empty.
   - **Model Routing Notes:** Empirical `route-fit` observations kept separate from prompt edits. Write `None` if empty.
   - **Keep As-Is:** Concrete `worked-well` items future edits should preserve.
   End with: *"Reply with any item numbers you'd like applied (or hand repo items to `/correct`)."*
```
