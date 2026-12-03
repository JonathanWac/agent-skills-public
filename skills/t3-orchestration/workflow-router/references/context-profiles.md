# Context profiles

Profiles are reusable, bounded orientation contracts. They attach to planning,
diagnosis, or implementation preparation; they are never standalone skills,
workflow stages, or separate priming reports. Use at most one profile when it
materially narrows the requested work. Owned by [workflow-router](../SKILL.md);
see also [routing map](routing-map.md).

## Backend profile

**Inputs:** repository root; goal or approved artifact; service/package
boundary; runtime, persistence, API, or issue hints; and named files or
integrations.

**Bounded surfaces:** only the named service/domain slice and its direct
neighbors: entry point, route/handler registration, schemas/contracts,
services/domain logic, persistence/migrations, configuration, focused tests,
and directly referenced integrations. Follow imports/calls one hop at a time.
Do not inventory unrelated apps, generated output, or the whole repository.

**Concise output:** exact file links for entry points; request/data/control
flow; ownership and integration seams; patterns to mirror; focused tests and
validation commands; and unresolved questions. Return orientation in the
parent workflow, not a new artifact.

**Stop/skip:** stop when the bounded slice and its direct dependencies are
understood, or when further exploration would leave the named surface. Skip
for frontend-only, media-generation, documentation-only, or already
file-scoped work. Never duplicate an RCA, plan, implementation, or review.

## Frontend profile

**Inputs:** repository root; goal or approved artifact; app/package boundary;
route, screen, or component hint; state/data-fetching hint; and visual,
interaction, or accessibility requirements.

**Bounded surfaces:** only the named route/screen slice and direct neighbors:
render entry points, components, state/data fetching, styles/tokens,
accessibility behavior, build configuration, and focused tests/stories. Follow
component/data imports one hop at a time. Do not scan unrelated apps,
generated assets, or the whole repository.

**Concise output:** exact file links for render and route entry points;
component/state/data flow; styling and interaction conventions;
accessibility constraints; focused tests and validation commands; and
unknowns. Return orientation in the parent workflow, not a new artifact.

**Stop/skip:** stop when the named slice and direct dependencies are
understood. Skip for backend-only, media-generation, documentation-only, or
already file-scoped work. Do not turn the profile into a UI/UX review or
planning stage.

## Optional orientation-only use

For “where is this?”, “how is this organized?”, or a narrowly scoped overview,
apply the smallest useful profile and return only concise orientation. Do not
invent a PRD, backlog, plan, diagnosis, or priming report. If the user
materially changes the goal to build or fix, route that new goal once.
