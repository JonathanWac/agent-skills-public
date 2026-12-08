---
name: verify-app-setup
description: Use when creating, migrating, auditing, or upgrading a project-local verify-app verification skill in a repository
metadata:
  schema_version: "1.1.1"
---

# Verify App Setup

Maintain `<repo>/.agents/skills/verify-app/SKILL.md`, the repository's L0–L3 verification playbook.

The playbook is a reference, not a checklist. It tells a future agent how to verify at each level: how to run the unit tests (L0), how to launch the app and drive it from the CLI or API (L1), and how to launch it for browser access and drive the UI (L2). The agent then picks the lowest level that proves its change and runs only what that change needs. Computer use (L3) stays `Restricted` unless the user explicitly authorizes it.

**REQUIRED:** Read [references/verify-app-schema.md](references/verify-app-schema.md) before writing. A freeform list of tests and launch steps does not satisfy it.

## 1. Detect Mode

```bash
python <skill-dir>/scripts/check-verify-app.py <repo> --json
```

`<skill-dir>` is this skill's directory. `MISSING` and `INVALID` both exit 1, so read `status`.

**First, whatever the status (even `CURRENT` or `INVALID`),** compare a readable `foundVersion` with `currentVersion`. If the file is newer, edit nothing, including `Last Confirmed`; stop and tell the user to update `verify-app-setup`.

| Status | Mode |
| --- | --- |
| `MISSING`, no `docs/agent/verification-map.md` | **Create** |
| `MISSING`, map exists | **Migrate** with the schema's migration table |
| `OUTDATED` or `INVALID` | **Upgrade / Repair** per [references/changelog.md](references/changelog.md) |
| `CURRENT` | **Audit**: fix drift from the repository, missing routes/subsystems, or stale exclusions |

## 2. Discover (Read-Only)

Inspect manifests, test/lint/build configuration, CI, CLI entrypoints, dev-server scripts and ports, health endpoints, major user-facing routes/subsystems and their local sidecars/workers/bridges, UI or desktop-shell clues, env var names in example files, repo boundary rules (such as `AGENTS.md`), and existing verification notes. When a core subsystem depends on a local sidecar or runtime, check whether it already supports isolated instantiation (separate runtime root, env vars, ephemeral ports) before assuming it must be skipped.

## 3. Confirm Gaps Only

Show each level's status and entrypoint, plus any major subsystem or sidecar that L1/L2 cannot currently run live. Ask only what the repository cannot answer, such as example flows, the test profile, or whether an unprovisioned subsystem should get an isolated verify sandbox or stay an explicit gap. Never silently ban a core local subsystem from L1/L2 without user sign-off. Retire a migrated map only with a yes. If nobody can answer, report open questions.

**L3 defaults to `Restricted`.** Mark it `Applicable` only when the user's request explicitly asks to allow computer use, and record that as `computerUseAuthorized: <date> - <what the user asked for>`. Finding desktop-only surfaces does not authorize it, and neither does a request for UI or browser verification. If you find such surfaces, list them under the `Restricted` L3 and tell the user they can opt in; do not press them to. Mark L3 `Not Applicable` when the app has no desktop shell at all.

## 4. Author or Upgrade

- Write only the canonical path, with `metadata.schema_version: "1.1.1"` and `metadata.generator: "verify-app-setup"`.
- Give all four levels a status and explain each `Not Applicable`. L0 is always required; with no runner, use `Required — Baseline Missing` plus `Gap:`.
- L1 and L2 are `Applicable` or `Not Applicable`, never `Required`. Write each applicable level as **start → exercise → check**: how to launch or reuse the app for that level (including optional flags for heavy local sidecars so unrelated checks stay fast), the commands or UI steps to exercise real user flows, and what a real behavioral pass looks like (state transition, persisted data, or side effect — never just health pings, "no console errors", or a disabled/missing-runtime fallback banner). Add a `Use when:` line saying which changes it suits; a user preference such as "verify every UI change in the browser" belongs there.
- Keep the L2/L3 boundary explicit on both sides: localhost UI routes backed by local daemons or project-local sidecars are **L2**, never downgraded to L3 (`Restricted`) because a verify fixture or sidecar is unprovisioned; treat a missing sandbox dependency as an L2 fixture gap to fix or report.
- Write flows as examples an agent can adapt, not steps it must run on every change.
- Separate sensitive data boundaries into clear tiers when applicable: **Host/External** (forbidden), **Project-local Operator** (read-only inspection or clean binary source; never mutate live DBs/queues), and **Project-local Verify Sandbox** (allowed and expected for live L1/L2). Record any intentional subsystem verification gap explicitly.
- Preserve project-specific commands, ports, routes, fixtures, and recipes.
- Record env var names, never values from `.env` files or old notes.

## 5. Smoke-Check, Record, Validate

1. Run at least one safe, non-destructive L0 command; with no L0 runner, a CLI `--help` or readiness probe. When an isolated verify runtime or sandbox exists, smoke-check L1 and L2 (including one live flow and cleanup/reset) when feasible rather than leaving L2 unconfirmed by default. Read scripts first. No deploys, migrations, resets of real data, or L3 computer use.
2. Keep one `Last Confirmed` line per level: date, revision, state, command or surface.
   - Newly mark `confirmed` only what you ran now and saw pass.
   - A new observation's revision is a bare short SHA only if HEAD resolves and [relevant plumbing](references/verify-app-schema.md#revision-provenance), tracked or untracked, matches it then; otherwise `<sha>-dirty`, `unknown`, or `no-git`. Never backfill.
   - Keep an earlier `verify-app` record, with its original date and revision, if what that level runs is unchanged; if changed and not rerun, `unconfirmed`.
   - Unrun legacy map facts are `unconfirmed`.
   - A `Restricted` L3 records `restricted`.
   - A failing baseline is `FAILING baseline`; report it, don't hide or fix it.
3. Run the validator after your last edit. Finish only on `CURRENT`, exit 0.

Report mode, level states, commands and results, and open questions. Leave commits to the user unless asked.

## Common Mistakes

| Mistake | Instead |
| --- | --- |
| Skipping the validator | Run it; fix every error |
| Inventing an L0 command | Record the `Gap:` |
| Marking L3 `Applicable` because desktop surfaces exist | Keep it `Restricted`; only an explicit user opt-in earns `computerUseAuthorized:` |
| Marking L1 or L2 `Required`, or writing every-change checklists | `Applicable` plus `Use when:`; describe what can be done |
| An L1 that only dry-runs a launcher | Launch or reuse the real app and call it |
| Hollow L1/L2 checks (health/render/missing-runtime fallback only) | Exercise the changed user flow end-to-end and verify the real state transition or effect |
| Silently banning a core local sidecar from the verify sandbox | Separate host (forbidden), operator (read-only/source), and verify sandbox; confirm intentional gaps with the user |
| Punting a localhost UI route to `L3 (Restricted)` for a missing fixture/sidecar | Keep localhost routes in L2 and report or fix the L2 fixture gap |
| Rewriting during upgrade | Migrate in place, version by version |
| Mirroring into `.claude/skills/` or `.cursor/skills/` | One canonical file |
