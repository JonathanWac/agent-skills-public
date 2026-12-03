# Guided Mode

Read this reference only after the user submits Guided on the run-mode question or when resuming a run with a persisted Guided selection. Guided uses the shared observation log and retro and authorizes in-scope corrections between child dispatches.

## Parent Model Prerequisite

Before locking Guided, check the current parent’s exact provider, model, and effort against live T3 parent metadata and `guidedParentPolicy` in [config/models.json](../config/models.json). Resolve `resolutionKeys` through `resolution` and include the exact `additionalRoutes`. This qualifies the current orchestrator, independently of the locked child routes. If the route exposes a listed effort option, require a qualified value supported by that route and confirmed in the parent settings. Use a catalog default only when the host confirms it is effective. An eligible route with no configurable effort can qualify by model alone.

If the route or its required effort cannot be confirmed, preserve the other startup answers, explain the eligible live routes and settings, and pause. Let the user select a qualifying parent route in T3 or submit Observe or Off. Resume Guided only after confirming the prerequisite. Record the qualifying parent provider, model, and options at lock, and recheck them before the next Guided dispatch if the parent changed or its settings are uncertain.

## Corrections Between Dispatches

After a child finishes, reconcile its result and writer ownership. If the result conflicts with a requirement, an invariant, or a check, inspect only the relevant diff, source, or test output needed to confirm the issue. Apply the smallest supported correction to the next brief or remaining run steps, name the acceptance criterion or check it serves, and verify its outcome through the existing gates. Prefer stating the required outcome and invariant in corrective briefs; before naming a specific helper or API to call, read its implementation and docstring to confirm it satisfies project invariants.

| Finding | Action |
| --- | --- |
| The builder breaks compatibility with records created before the change. | Ask the builder for a targeted fix and add a focused regression check. |
| A later helper is needed first. | Reorder the remaining steps when the original order is flexible and the approved dependencies, deliverables, and checkpoints still hold. |
| A reviewer proposes a framework migration for a localized bug. | Narrow the next brief if a local fix satisfies the plan. Seek approval if the migration is necessary. |
| An unsupported API operation would require a new background worker. | Pause dependent work and use the plan-amendment card. Include the engineering cost and any smaller option. |
| Authentication blocks required browser verification. | Diagnose the blocker and run independent approved checks. Ask before substituting or waiving the required check. |
| The unit reaches its review-pass cap with a defect open. | Follow the existing escalation path and give the Arbiter the evidence. |

Apply compatible implementation choices, brief clarifications, flexible sequencing, and additional checks within authorized scope automatically. Pause dependent work and use the existing approval path for material changes to approved requirements, acceptance criteria, architecture, committed checkpoints, required verification, or authorized scope. Use the existing approval and escalation paths for route or topology changes, computer use, and commits. Preserve the sole-writer rule, review-pass accounting, and all hard-stop gates. Send project edits through the locked writer and keep the approved plan as the baseline. Keep run-local adjustments in execution evidence.

## Evidence and Retro

Link each intervention to its observation ID in the existing deviation records. Before acting, record the triggering evidence, affected task, correction or approval request, and expected validation. Afterward, record the result and evidence, including whether the correction worked, failed, or remains unverified. On recovery, reconcile pending interventions against the current workspace, child state, and check results before repeating work.

In `observation-retro.md`, summarize the interventions and their verified outcomes alongside the observed issues and any proposed future skill edits. Keep in-run corrections scoped to this execution. Proposed skill changes remain advisory.
