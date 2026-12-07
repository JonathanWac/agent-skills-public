---
name: verify-app-setup
description: Use when creating, migrating, auditing, or upgrading a project-local verify-app verification skill in a repository
metadata:
  schema_version: "1.1.0"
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
| `CURRENT` | **Audit**: fix drift from the repository |

## 2. Discover (Read-Only)

Inspect manifests, test/lint/build configuration, CI, CLI entrypoints, dev-server scripts and ports, health endpoints, UI or desktop-shell clues, env var names in example files, and existing verification notes.

## 3. Confirm Gaps Only

Show each level's status and entrypoint. Ask only what the repository cannot answer, such as example flows or the test profile. Retire a migrated map only with a yes. If nobody can answer, report open questions.

**L3 defaults to `Restricted`.** Mark it `Applicable` only when the user's request explicitly asks to allow computer use, and record that as `computerUseAuthorized: <date> - <what the user asked for>`. Finding desktop-only surfaces does not authorize it, and neither does a request for UI or browser verification. If you find such surfaces, list them under the `Restricted` L3 and tell the user they can opt in; do not press them to. Mark L3 `Not Applicable` when the app has no desktop shell at all.

## 4. Author or Upgrade

- Write only the canonical path, with `metadata.schema_version: "1.1.0"` and `metadata.generator: "verify-app-setup"`.
- Give all four levels a status and explain each `Not Applicable`. L0 is always required; with no runner, use `Required — Baseline Missing` plus `Gap:`.
- L1 and L2 are `Applicable` or `Not Applicable`, never `Required`. Write each applicable level as **start → exercise → check**: how to launch or reuse the app for that level, the commands or UI steps to exercise it, and what a pass looks like. Add a `Use when:` line saying which changes it suits; a user preference such as "verify every UI change in the browser" belongs there.
- Write flows as examples an agent can adapt, not steps it must run on every change.
- Preserve project-specific commands, ports, routes, fixtures, and recipes.
- Record env var names, never values from `.env` files or old notes.

## 5. Smoke-Check, Record, Validate

1. Run at least one safe, non-destructive L0 command; with no L0 runner, a CLI `--help` or readiness probe. Read scripts first. No deploys, migrations, resets of real data, or L3 computer use.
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
| Rewriting during upgrade | Migrate in place, version by version |
| Mirroring into `.claude/skills/` or `.cursor/skills/` | One canonical file |
