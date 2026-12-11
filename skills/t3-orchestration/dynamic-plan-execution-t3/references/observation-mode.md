# Observation Mode

Observe and Guided share a durable log of child behavior and skill friction. At the end the orchestrator produces a ranked retro with proposed skill edits. Read this file only for a locked Observe or Guided run.

## Activation

Observe is activated by a submitted Observe answer, an invocation containing `observe`, or an explicit request for observation. A locked Guided selection also enables the shared log and retro. Record the exact `runMode` and set `observationMode: true` for either mode.

## Ground Rules

- **Observe stays passive.** Apply the normal execution rules and log how they worked. In Observe, child briefs follow the normal skill, and observations use evidence the orchestrator already reads. Guided interventions follow the separately loaded Guided reference.
- **Cheap.** Observation logging requires no extra subagents. Append each observation once.
- **Durable and local.** Append to `<evidence dir>/observations.jsonl` immediately after each gate (child result, triage, escalation, verification, user intervention), so a compaction doesn't lose entries. All observation output stays inside the run's evidence dir; never write to other ledgers, the skill directory, or project docs.
- **Post-compaction schema check.** After context compaction, re-read the Log Schema section below or the last line of `observations.jsonl` before appending new entries so JSON keys (`id, at, unit, pass, role, route, lens, severity, what, evidence, impact, ruleCoverage, suspectedSource, candidateFix`) and `lens` IDs remain strictly canonical.
- **Evidence over impression.** Every entry cites concrete evidence (finding IDs, diff/report paths, command output). Record suspicions as `severity: "low"` with `ruleCoverage: "rule-ambiguous"` rather than overstating them.
- **No in-run skill edits.** The retro is advisory. Any skill change goes through normal user approval afterward.

## Lenses (What to Watch For)

Use these `lens` IDs. Add a new kebab-case ID only when none fits.

**Reviewer**
- `nitpick-loop`: Pass 2/3 findings are mostly low-value items the orchestrator closes as `accept-risk`/preference, or a pass cap is consumed by them.
- `severity-inflation`: preference or edge-case items labeled `defect` (count each time the reclassification gate fires).
- `scope-drift`: re-auditing unchanged code on a scoped re-review, or flagging out-of-scope cleanup.
- `whiplash`: reversing a Pass 1 request or accepted design choice.
- `disproportionate-hardening`: demands outside the project's threat model.
- `malformed-review`: unsubstantiated `NEEDS_CONTEXT`, hallucinated `file:line`, unreproducible claims.

**Builder**
- `false-validation-claim`: reported a passing check that the orchestrator's independent check contradicts.
- `builder-scope-creep`: edits outside owned files, unrequested refactors or infrastructure.
- `test-weakening`: deleted, skipped, or loosened tests to go green.
- `premature-done`: `DONE` with tasks partly finished, or with unaddressed forwarded findings.
- `evidence-free-dispute`: `disputed` without reproduction or evidence.
- `brief-violation`: committed, created a worktree, spawned agents, or broke another brief constraint.

**Verifier**
- `unviewed-visual-claim`: claimed visual verification without evidence that pixels were viewed.
- `tab-leak`: owned tabs left open or cleanup skipped.
- `surface-overreach`: used or requested computer use where Level 1 (CLI) or Level 2 (Browser) was viable, or acted outside approved scope or data.

**Arbiter / final reviewer**
- `hedged-verdict`: multiple or unclear root causes, or recommending a forbidden action (4th pass, edits).

**Orchestrator & skill (self-observation)**
- `rule-misfire`: a rule fired when it shouldn't have, or didn't fire when it should have (e.g., an oscillation trigger missed).
- `brief-gap`: a child guessed or asked for context the blueprint should have supplied.
- `skill-ambiguity`: skill text was unclear, contradictory, or silent, and the orchestrator had to improvise.
- `cost-hotspot`: wasted dispatches or passes, over-budget units, avoidable user interventions, redundant reference reads.
- `route-fit`: a model clearly too weak or too strong for its role (points to `config/models.json`, not prompt text).

**Team / process (shared with `agent-team-t3` and `/retro`)**
- `command-thrash`: ≥3 repeated failing commands or edit-revert loops on the same issue.
- `contract-mismatch`: missing or drifted shared interface contract forcing rework or mid-flight adjustment.
- `merge-conflict`: overlapping ownership or semantic integration friction.
- `policy-rejection`: repeated board/policy guardrail rejections signaling unclear prompts or tool friction.
- `harness-tool-friction`: MCP discovery miss, provider/quota outage, worktree, or host-environment quirk.
- `verification-gap`: `PARTIAL`/`NOT RUN` check, missing fixture, or repeatable live catch worth graduating to L0.
- `plan-defect`: stale assumption or poor task/milestone boundary in the source plan.

**Positive**
- `worked-well`: a rule, brief, or route that clearly prevented a problem or worked smoothly. These feed the retro's "keep as-is" list.

## Log Schema (`<evidence dir>/observations.jsonl`)

One JSON object per line:

```json
{"id":"OBS-007","at":"2026-11-29T14:02Z","unit":"milestone-2","pass":3,"role":"reviewer",
 "route":"codex/gpt-6.1-terra","lens":"nitpick-loop","severity":"medium",
 "what":"Pass 3 raised 4 findings; orchestrator closed all 4 as accept-risk (naming, log wording, unlikely Windows path edge).",
 "evidence":["diffs/milestone-2-pass3.diff","findings F2-F5 in review record"],
 "impact":{"passesWasted":1,"dispatchesWasted":1},
 "ruleCoverage":"rule-existed-did-not-prevent",
 "suspectedSource":"references/prompt-blueprints.md#scoped-re-reviewer",
 "candidateFix":"Scoped re-reviewer: return PASS when only preference/low-risk items remain."}
```

- `role`: `builder`, `reviewer`, `verifier`, `arbiter`, `final-reviewer`, `questioner`, `orchestrator`.
- `severity`: `low`, `medium`, `high` (high = wrong outcome risk, fabricated evidence, or ≥1 pass/dispatch wasted repeatedly).
- `ruleCoverage`: `no-rule`, `rule-existed-did-not-prevent`, `rule-fired-correctly`, `rule-misfired`, `rule-ambiguous`.
- `suspectedSource`: a skill file + section anchor, `config/models.json#<key>`, `plan-quality`, `host-tooling`, or `model-specific`.
- `impact`: any measurable cost (`passesWasted`, `dispatchesWasted`, `userInterventions`, `minutesLost`), or `{}`.

Keep `metrics.json` `observationCounts` in sync (counts by `lens`).

## End-of-Run Retro (Phase 6)

After the normal handoff, write `<evidence dir>/observation-retro.md` and print a condensed version as the final section of the run report:

1. **Run snapshot.** Strategy, locked routes, passes per unit, escalations, observation counts by lens.
2. **Problems observed (ranked by impact × recurrence).** For each: what happened, evidence (observation IDs and paths), cost, `ruleCoverage`, and attributed source.
3. **Proposed skill changes.** For each: exact file and section, before/after wording snippet, the observation IDs it addresses, and confidence. Label it `change` when it is recurring within the run, high-severity, or a fabricated-evidence or safety issue. Label one-off, low-impact items `watch`.
4. **Routing suggestions.** `route-fit` items, kept separate from prompt or rule fixes (e.g., "Terra reviewer at medium effort nitpicked on 3/3 units → consider Mid reviewer at high effort").
5. **Keep as-is.** Items from `worked-well` that a future edit should not regress.
6. **Plan-quality, repo (`/correct`), and host-tooling notes.** Separate issues rooted in the target repository (candidates for `/correct` mechanical guards or `verify-app` checks) from plan-quality or host-tooling issues, so none are misdirected into skill edits.

If no problems were observed, say so plainly and still list the `worked-well` items. Never apply proposed changes; offer to take skill items into a skill-editing session or hand repo items to `/correct` afterward.
