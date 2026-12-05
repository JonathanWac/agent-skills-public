# Evidence Contract & Metrics Schema

Store durable local records under `docs/agent/execution/<plan-slug>/` (project plan) or `work/execution/<plan-slug>/` (projectless workspace) to survive compaction. Read this schema in Phase 1 so `metrics.json` is initialized at route lock and updated at every gate.

## Required Records

- **Plan & sanity scan:** source plan path, approval state, requirements, acceptance criteria, allowed files, validation commands, and Plan Sanity Scan rulings.
- **Locked topology & quota:** optional `harness-usage` snapshot when installed (Weekly + Five-hour remaining %; never credentials), strategy + `strategyRationale` (uncertainty, coupling, failure cost, checkability), locked modifiers with named IDs, submitted card answers (`builderFamily`, `reviewerFamily`, `tierPreset`, `verification`, `modifiers`) + resolved `{providerInstanceId, model, options}` routes, question tool limits, commit policy, and every child record `{taskId, childThreadId, link, providerInstanceId, requestedModel, configuredModel, executedModel, options, unit, role}` (`executedModel` is separately attested or `null`).
- **Lineage & review:** `currentBuilder`, immutable `builderLineage` (including `milestone-reset`, `usage-limit`, and `capability-upgrade` events with predecessor stop confirmations), unit diff package paths (`diffs/run-start`, `diffs/<unit>-pass<N>.diff`), deterministic gate results, per-unit `reviewPassCount`, findings by category (`defect`, `risk`, `preference`, `disputed`) + disposition + rationale for `accept-risk`/disputes, and Arbiter verdicts (`rootCause`, evidence, action).
- **Checkpointed builder dispatch:** Record the milestone title and `clientRequestId` before dispatch. On acceptance, persist the child record and returned run ID, and set `currentBuilder`. For each transition after the first milestone, append one `milestone-reset` lineage event with predecessor terminal evidence and the successor child/run IDs. Use the accepted child/run to reconcile retries. Record the verified handoff used by the successor or its evidence path.
- **Verification & preflight:** `verificationSource`, `verifyAppSchemaVersion`, `verify-app` validation status (`CURRENT`, `OUTDATED` + `breaking`, `INVALID`, `MISSING`, or unvalidated), L0 gate commands/results or `Gap:`, proposal, decision, accepted scope/repeats, verifier ID, per-check `{id, surface: "cli"|"browser"|"desktop", browserNotViableReason}`, every `computerUsePermission` card `{askedAt, answer, checkIds}`, check statuses (`VERIFIED`, `FAILED`, `DEFERRED`, `NOT_APPLICABLE`, `BLOCKED` with reasons), skipped required-check waiver decision (if any), evidence/screenshot paths, data effects, cleanup result, preflight status + `preflightFailureStage`, per targeted level its freshness basis (recorded revision, resolved SHA, relevant changes since, verdict), any probe command and output, outcome (observed ready, failed, or not observed, with reason), and cleanliness at observation (HEAD SHA, relevant differences, or why unknown), `verify-app` `Last Confirmed` action (`read`, `updated`, `none`) and any plumbing drift, and `verification-map.md` action (`read`, `created`, `updated`, `none`).
- **Deviations & commits:** per deviation record task IDs, assumption vs. reality, class (`minor compatible`, `material`, `blocking`), decision, affected paths, validation impact; record commit authorization and action/ID or blocker.
- **Run mode:** Record the locked `runMode` and what selected it (card or explicit Observe invocation) at route lock. For Observe and Guided, keep `observations.jsonl` and `observation-retro.md` inside the evidence dir per [observation-mode](observation-mode.md). For Guided, save intervention records with the existing evidence.

## Comparison Metrics (`<evidence dir>/metrics.json`)

Create when routes lock and update at every gate (probe, preflight, milestone dispatch, review, escalation, verification, replacement, run end). *(Values below are illustrative non-normative examples; populate routes from locked `config/models.json` resolutions.)*

```json
{
  "patternSignature": {
    "strategy": "Standard",
    "tierPreset": "workhorse-mid-review",
    "modifiers": ["probe-first"],
    "routes": {
      "builder": "<providerInstanceId/model>",
      "reviewer": "<providerInstanceId/model>",
      "verifier": "<providerInstanceId/model>",
      "arbiter": "<providerInstanceId/model>",
      "finalReviewer": null,
      "upgrade": "<providerInstanceId/model or null>"
    }
  },
  "quotaSnapshot": { "capturedAt": null, "weekly": {}, "fiveHour": {} },
  "strategyRationale": { "uncertainty": "", "coupling": "", "failureCost": "", "checkability": "" },
  "experimentTag": null,
  "units": [
    {
      "unit": "plan",
      "reviewPasses": 0,
      "findings": { "defect": 0, "risk": 0, "preference": 0, "disputed": 0 },
      "dispositions": { "fixed": 0, "investigated": 0, "acceptedRisk": 0, "rejected": 0 }
    }
  ],
  "builderContextResets": 0,
  "builderReplacements": [{ "from": "", "to": "", "reason": "usage-limit" }],
  "escalations": [
    {
      "unit": "milestone-2",
      "trigger": "oscillation",
      "arbiterModel": "<providerInstanceId/model>",
      "rootCause": "plan-defect",
      "action": "paused-for-plan-amendment"
    }
  ],
  "probes": [{ "assumption": "", "status": "CONFIRMED" }],
  "verificationSource": "verify-app",
  "verifyAppSchemaVersion": "1.0.0",
  "preflight": "SKIPPED_VERIFY_APP_FRESH",
  "preflightFailureStage": null,
  "verificationChecks": { "VERIFIED": 0, "FAILED": 0, "DEFERRED": 0, "NOT_APPLICABLE": 0, "BLOCKED": 0 },
  "verificationSurfaces": { "cli": 0, "browser": 0, "desktop": 0 },
  "computerUsePermissions": { "asked": 0, "allowed": 0, "declined": 0 },
  "graduationCandidates": [],
  "runMode": "off",
  "observationMode": false,
  "observationCounts": {},
  "userInterventions": 0,
  "usage": null,
  "startedAt": "",
  "endedAt": null,
  "finalStatus": null
}
```

- `builderContextResets`: count each accepted `milestone-reset` transition once, excluding the initial milestone dispatch and retries. `builderReplacements` tracks `usage-limit` and `capability-upgrade` events separately.
- `verificationSource`: `"verify-app"`, `"verification-map"`, or `"none"`: the source resolved in Phase 1.
- `verifyAppSchemaVersion`: the declared `schema_version` string when the source is `verify-app` and it is readable; otherwise `null`.
- Runs recorded before these two fields existed remain valid without them.
- `preflight` values: `READY`, `NOT_READY`, `DEFERRED_TO_POST_BUILD`, `SKIPPED`, `SKIPPED_MAP_FRESH`, `SKIPPED_VERIFY_APP_FRESH`, `NOT_APPLICABLE`.
- A preflight result is run-level, over the targeted levels that already exist: `READY` if and only if each is already fresh or was observed ready; `NOT_READY` with a failure stage if any failed; `DEFERRED_TO_POST_BUILD` with `preflightFailureStage: null` if none failed but at least one non-fresh level was not observed (including no safe documented probe). A deferral the user chooses on the `NOT_READY` card keeps that failure's stage. Per-level outcomes live in the records above, not in new metrics keys.
- `verificationSurfaces` counts live checks only: `cli` = L1, `browser` = L2, `desktop` = L3. L0 is not counted.
- `preflightFailureStage`: `launch`, `readiness`, `tool-discovery`, `surface-missing`, `auth`, or `null`.
- `escalations[].trigger`: `oscillation`, `non-shrinking`, `same-defect`, `dispute`, `cross-milestone`, `pass-cap`.
- `escalations[].rootCause`: `plan-defect`, `builder-defect`, `reviewer-defect`, `missing-context`.
- `experimentTag`: user-supplied string or `null` (never invented). `usage`: host-reported readings only or `null`.
- `runMode`: `off`, `observe`, or `guided`. `observationMode` remains the compatibility boolean and is true for Observe and Guided. For a run already locked before this field existed, derive Observe or Off from its prior observation flag and persist that value. A legacy run never becomes Guided on recovery.
- `observationCounts`: counts keyed by observation `lens` (e.g., `{"nitpick-loop": 2}`), or `{}` when the mode is Off.

## Final Report & Completion Rules

At Phase 6, finalize `<evidence dir>/metrics.json`, write `<evidence dir>/execution-report.md`, and print a concise summary with exact artifact paths in chat. Do not infer completion from a claim when resulting files or command output are available; if any evidence is missing, state so explicitly rather than fabricating test, model, or review results.

### Final Report Contract (`<evidence dir>/execution-report.md`)

Record these 8 sections directly from actual run artifacts and `metrics.json`:

1. **Source plan & approval:** source plan path, approval state, and strategy + `strategyRationale`.
2. **Locked configuration & topology:** optional quota snapshot (when captured), `tierPreset`, locked modifiers, commit policy, and exact resolved/executed `{providerInstanceId, model, options}` routes per role.
3. **Planned vs. actual tasks & files:** planned tasks against actual completed/partial tasks and changed files by task/unit (linking diff packages).
4. **Validation commands & results:** exact L0 (deterministic) and L1–L3 (behavioral) verification commands/outputs, any L0 `Gap:`, explicitly labeling live, simulated, static, unrun, and blocked evidence separately.
5. **Deviations & rulings:** deviations (class, assumption vs. reality, decision, affected paths), plan sanity rulings, and corrected or stale assumptions.
6. **Review, arbitration & lineage:** review pass counts, findings by category and disposition, escalations/arbiter root causes (`plan-defect`, `builder-defect`, `reviewer-defect`, `missing-context`), builder context resets/replacements, and fixes (evidence only, not a new review).
7. **Pattern metrics & graduation candidates:** summary from `metrics.json` including `verificationSource`/`verifyAppSchemaVersion`, `preflight`/`preflightFailureStage`, `verificationSurfaces`, `computerUsePermissions`, and `graduationCandidates` for repeatable live checks worth codifying into automated tests.
8. **Unresolved items, commits & final status:** unresolved issues, `verify-app` drift or upgrade recommendations, skipped items/waivers, commit actions/SHAs (if explicitly authorized), and final status (`DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`).

### Completion & Recovery Gates

- Required `FAILED`, `BLOCKED`, overdue `DEFERRED`, or unresolved **skipped required checks** (without an explicit user waiver/amendment of the approved plan requirement) prohibit both `DONE` and `DONE_WITH_CONCERNS`.
- For recovery after compaction or parent stop, reload the locked mode and durable evidence, including `observations.jsonl` for Observe and Guided, and reconcile live children before acting.
- For Observe and Guided, write `observation-retro.md` after writing `execution-report.md` and print its condensed version as the final section of the run report.
