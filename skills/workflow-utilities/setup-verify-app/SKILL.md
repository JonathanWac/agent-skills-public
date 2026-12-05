---
name: setup-verify-app
description: Use when creating, migrating, auditing, or upgrading a project-local verify-app verification skill in a repository
metadata:
  schema_version: "1.0.0"
---

# Setup Verify App

Maintain `<repo>/.agents/skills/verify-app/SKILL.md`, the repository's L0–L3 verification playbook.

**REQUIRED:** Read [references/verify-app-schema.md](references/verify-app-schema.md) before writing. A freeform list of tests and launch steps does not satisfy it.

## 1. Detect Mode

```bash
python <skill-dir>/scripts/check-verify-app.py <repo> --json
```

`<skill-dir>` is this skill's directory. `MISSING` and `INVALID` both exit 1, so read `status`.

**First, whatever the status (even `CURRENT` or `INVALID`),** compare a readable `foundVersion` with `currentVersion`. If the file is newer, edit nothing, including `Last Confirmed`; stop and tell the user to update `setup-verify-app`.

| Status | Mode |
| --- | --- |
| `MISSING`, no `docs/agent/verification-map.md` | **Create** |
| `MISSING`, map exists | **Migrate** with the schema's migration table |
| `OUTDATED` or `INVALID` | **Upgrade / Repair** per [references/changelog.md](references/changelog.md) |
| `CURRENT` | **Audit**: fix drift from the repository |

## 2. Discover (Read-Only)

Inspect manifests, test/lint/build configuration, CI, CLI entrypoints, dev-server scripts and ports, health endpoints, UI or desktop-shell clues, env var names in example files, and existing verification notes.

## 3. Confirm Gaps Only

Show each level's status and entrypoint. Ask only what the repository cannot answer, such as smoke journeys or the test profile. Retire a migrated map only with a yes. If nobody can answer, report open questions.

## 4. Author or Upgrade

- Write only the canonical path, with `metadata.schema_version: "1.0.0"` and `metadata.generator: "setup-verify-app"`.
- Give all four levels a status and explain each `Not Applicable`. L0 is always required; with no runner, use `Required — Baseline Missing` plus `Gap:`.
- Preserve project-specific commands, ports, routes, fixtures, and recipes.
- Record env var names, never values from `.env` files or old notes.

## 5. Smoke-Check, Record, Validate

1. Run at least one safe, non-destructive L0 command; with no L0 runner, a CLI `--help` or readiness probe. Read scripts first. No deploys, migrations, resets of real data, or L3 computer use.
2. Keep one `Last Confirmed` line per level: date, revision, state, command or surface.
   - Newly mark `confirmed` only what you ran now and saw pass.
   - A new observation's revision is a bare short SHA only if HEAD resolves and [relevant plumbing](references/verify-app-schema.md#revision-provenance), tracked or untracked, matches it then; otherwise `<sha>-dirty`, `unknown`, or `no-git`. Never backfill.
   - Keep an earlier `verify-app` record, with its original date and revision, if what that level runs is unchanged; if changed and not rerun, `unconfirmed`.
   - Unrun legacy map facts are `unconfirmed`.
   - A failing baseline is `FAILING baseline`; report it, don't hide or fix it.
3. Run the validator after your last edit. Finish only on `CURRENT`, exit 0.

Report mode, level states, commands and results, and open questions. Leave commits to the user unless asked.

## Common Mistakes

| Mistake | Instead |
| --- | --- |
| Skipping the validator | Run it; fix every error |
| Inventing an L0 command | Record the `Gap:` |
| Rewriting during upgrade | Migrate in place, version by version |
| Mirroring into `.claude/skills/` or `.cursor/skills/` | One canonical file |
