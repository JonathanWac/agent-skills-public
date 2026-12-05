# verify-app Schema

Schema Version: `1.0.0`

Contract for `<repo-root>/.agents/skills/verify-app/SKILL.md`, the only project path. Do not mirror, copy, or link it into `.claude/skills/`, `.cursor/skills/`, or any other harness folder.

Exact spellings below are checked by `scripts/check-verify-app.py`. Start from the [complete example](#complete-example) and replace every fact with the target repository's own.

## Frontmatter

| Field | Value |
| --- | --- |
| `name` | `verify-app` |
| `description` | Starts with `Use when`; names triggers, not workflow. Example: `Use when verifying code changes, writing verification plans, or running L0-L3 checks against Acme API` |
| `metadata.schema_version` | `"1.0.0"` (quoted string) |
| `metadata.generator` | `"verify-app-setup"` |

At most 1024 characters. Every `metadata` value is a string. An unquoted value must not contain `: `.

## Headings

One `# Verify <Project Name>` title with 1–2 sentences naming the app and the levels that apply, then these headings, spelled exactly and in this order:

1. `## Verification Levels`
2. `## Launch, Reuse & Readiness`
3. `## Level Procedures`, containing in order:
   - `### Level 0: Unit & Deterministic Gate (Always Required)`
   - `### Level 1: CLI Verification`
   - `### Level 2: Browser Verification`
   - `### Level 3: Native Desktop UI (Computer Use)`
4. `## Fixtures, Test Identity & Data Boundaries`
5. `## Observation & Cleanup`
6. `## Last Confirmed`

Extra project sections are allowed. Aim for 120–250 lines; move heavy tables to `.agents/skills/verify-app/references/`.

## Verification Levels

A table with columns `Level | Status | Primary entrypoint` and exactly one row each for L0, L1, L2, L3.

| Level | Meaning | Allowed status |
| --- | --- | --- |
| L0 | Unit tests, typecheck, lint, build; runs on every change | `Required`, `Required — Baseline Missing` |
| L1 | The real app through CLI, scripts, or local API calls | `Applicable`, `Required`, `Not Applicable` |
| L2 | Localhost UI through browser automation | `Applicable`, `Required`, `Not Applicable` |
| L3 | Native desktop UI through computer use; last resort | `Applicable`, `Required`, `Not Applicable` |

Verify each behavior at the lowest viable level among L1–L3. L0 runs underneath all of them.

## Section Contents

**Launch, Reuse & Readiness:** already-running check (reuse a healthy server instead of starting a second one), cold-launch commands, working directory, required env var names, ports, readiness signal, typical wait. A library or one-shot CLI states `No persistent server required`.

**Level 0:** exact test, lint, typecheck, and build commands with pass criteria. L0 is never `Not Applicable`. If the repository has no deterministic check at all, use status `Required — Baseline Missing` and add a line starting `Gap:` that names the check to add first. Never invent a command.

**Level 1 and Level 2:** exact commands or localhost URLs, preferred smoke flows, expected output or visuals, browser tab cleanup. An inapplicable level keeps its heading, and its text starts `Not Applicable` followed by the reason. The table status and this text must agree: `Not Applicable` in both or in neither.

**Level 3:** the table status and this text must agree. Either the text starts `Not Applicable` with the reason, or it gives, for each desktop-only surface, one pair of lines:

```text
reasonCategory: os-level-ui
browserNotViableReason: The tray menu is drawn by the operating system.
```

Valid `reasonCategory` values: `no-localhost-renderer`, `os-level-ui`, `native-shell-only`, `external-auth-or-hardware`. Browser tool failures, a stopped server, an unknown port, convenience, and model preference are not reasons. Add safe interaction steps and the two-touchpoint permission gate: plan approval only plans desktop checks, and each computer-use dispatch also needs a just-in-time `Allow now`.

**Fixtures, Test Identity & Data Boundaries:** test account or profile names, seed and reset commands, safe directories and databases, protected user data.

**Observation & Cleanup:** log paths, read-only state checks, evidence capture, teardown commands. Leave reused user servers running.

The launch, fixtures, and cleanup `##` sections each need project content. Where one does not apply, write `Not Applicable` followed by the reason. An empty section, or a bare `Not Applicable`, `N/A`, or `None`, fails.

## Last Confirmed

Exactly one line each for L0, L1, L2, L3:

```text
- L1: 2026-01-15, 3f9c2ab, confirmed - `acme --help` printed usage
```

| Field | Rule |
| --- | --- |
| date | A real `YYYY-MM-DD` date: when the state was observed or, if never run, recorded |
| revision | One token without spaces, commas, semicolons, or pipes. New observations follow [Revision Provenance](#revision-provenance); a branch name in an older record stays valid |
| state | `confirmed`, `unconfirmed`, `not applicable`, or `FAILING baseline` |
| detail | The command or surface observed. Required for `confirmed` and `FAILING baseline`; add a short note on the others |

- `confirmed`: that level was run on that date and passed; the revision says what code state was run.
- `FAILING baseline`: it was run and failed before any change by the runner; summarize the failure.
- `unconfirmed`: documented or imported from a legacy map but not observed, or changed since it was observed.
- `not applicable`: the level does not apply. Never valid for L0; use `unconfirmed` for a missing baseline.

One level's evidence never confirms another.

A later audit or upgrade keeps an existing `verify-app` record, with its original date and revision, while what that level runs is unchanged. A new run replaces it. A changed level that was not rerun becomes `unconfirmed`.

### Revision Provenance

For a newly observed record (`confirmed` or `FAILING baseline`), check at observation what was actually run. From the repository root, these cover staged, unstaged, deleted, and untracked changes:

```bash
git rev-parse --short HEAD
git diff --name-status --no-renames HEAD --
git ls-files --others --exclude-standard
```

| Revision | Use when |
| --- | --- |
| `<sha>` | The bare short SHA, only when HEAD resolves and no relevant plumbing differs from it |
| `<sha>-dirty` | HEAD resolves, but relevant plumbing differs from it |
| `unknown` | Cleanliness cannot be established, such as no commit yet or a failed command |
| `no-git` | The project is not a git repository |

- **Relevant:** manifests and lockfiles; launch, build, and dev-server scripts; runtime, port, and env configuration; CLI or server entrypoints, startup, routing, and health code; files the launch section or that level's procedure names; and, if HEAD contains `verify-app`, a changed launch section or level procedure in it.
- **Not relevant:** changes solely to `## Last Confirmed`; files unrelated to launching or reaching that level, including a newly created `verify-app` that HEAD does not contain.

A change you cannot rule out counts as relevant.

The state stays what was observed. A token other than a bare SHA names no commit that reproduces the run, so it is not evidence of freshness. Never backfill: a later commit, stash, or revert does not turn it into a SHA, and only a new run replaces it.

## Secrets and Placeholders

- Write env var **names** and references such as `$API_TOKEN`, never values. No passwords, tokens, cookies, keys, or credential-bearing connection strings, including inside code blocks.
- The secret scan is heuristic: a passing file can still leak. Read it through yourself.
- Outside code fences, leave no `TBD`, `TODO`, `FIXME`, or template slots such as `<project>` or `<exact command>`.

## Migrating from verification-map.md

| Legacy section in `docs/agent/verification-map.md` | Destination |
| --- | --- |
| Launch & Reuse, Readiness signal | Launch, Reuse & Readiness |
| Base Surfaces, Feature Surfaces | Level 1 and Level 2 procedures |
| Surface viability: `rung 1` / `rung 2` | Level 2 / Level 3 (`rung 2` also needs a `reasonCategory`; ask if unclear) |
| Fixtures and test identity | Fixtures, Test Identity & Data Boundaries |
| Observation methods, Cleanup | Observation & Cleanup |
| Last confirmed | Not per level. Levels you did not run are `unconfirmed`; cite the old date and revision in the detail |

The map has no L0 section; discover L0 from the repository.

## Complete Example

A web app with a CLI. Its commands, ports, and dates are illustrative.

<!-- verify-app-example:start -->
````markdown
---
name: verify-app
description: Use when verifying code changes, writing verification plans, or running L0-L3 checks against Taskboard
metadata:
  schema_version: "1.0.0"
  generator: "verify-app-setup"
---

# Verify Taskboard

Taskboard is a task tracker with a CLI, an HTTP API, and a web frontend. L0, L1, and L2 apply.

## Verification Levels

| Level | Status | Primary entrypoint |
| --- | --- | --- |
| L0 (Unit) | Required | `npm test` plus lint, typecheck, build |
| L1 (CLI) | Applicable | `node bin/taskboard.js` and the API on port 3001 |
| L2 (Browser) | Applicable | http://localhost:5173 |
| L3 (Desktop Computer Use) | Not Applicable | no native shell |

## Launch, Reuse & Readiness

Work from the repository root.

- Already running: `curl -fsS http://localhost:3001/api/health`. If it succeeds, reuse that server.
- Cold launch: `npm run dev` starts the API on port 3001 and the web app on port 5173.
- Required env var names: `DATABASE_URL`, `SESSION_SECRET`.
- Ready when the health route returns 200 and the log prints `ready`; typically under 20 seconds.

## Level Procedures

### Level 0: Unit & Deterministic Gate (Always Required)

```bash
npm test
npm run lint
npm run typecheck
npm run build
```

Pass when every command exits 0.

### Level 1: CLI Verification

```bash
node bin/taskboard.js --help
node bin/taskboard.js list --json
curl -fsS -H "Authorization: Bearer $TASKBOARD_TOKEN" http://localhost:3001/api/tasks
```

Help prints usage. `list --json` prints a JSON array. The API call returns 200 with the same task titles.

### Level 2: Browser Verification

1. Open http://localhost:5173/tasks.
2. Create a task named `verify-smoke`, reload, and confirm it is still listed.
3. Inspect the rendered page for layout breakage and check the console for errors.
4. Delete the task and close the tab you opened.

### Level 3: Native Desktop UI (Computer Use)

Not Applicable - web and CLI only, with no native shell or OS-level UI.

## Fixtures, Test Identity & Data Boundaries

- Test identity: `verify-tester@example.test`; its token comes from `TASKBOARD_TOKEN`.
- Seed: `npm run db:seed:test` writes only to the database named by `TEST_DATABASE_URL`.
- Before launching for verification, point `DATABASE_URL` at that test database.
- Never reset, seed, or delete records in any other database.

## Observation & Cleanup

- Logs: `logs/dev.log`.
- State check: `node bin/taskboard.js list --json` is read-only.
- Evidence: screenshot the task list before cleanup.
- Cleanup: delete `verify-smoke` tasks; stop only a server this run started and leave reused servers running.

## Last Confirmed

- L0: 2026-01-15, 3f9c2ab, confirmed - `npm test`, `npm run lint`, `npm run typecheck`, `npm run build` exited 0
- L1: 2026-01-15, 3f9c2ab, confirmed - `node bin/taskboard.js --help` printed usage; `GET /api/health` returned 200
- L2: 2026-01-15, 3f9c2ab, unconfirmed - http://localhost:5173/tasks documented, not driven yet
- L3: 2026-01-15, 3f9c2ab, not applicable - no native shell
````
<!-- verify-app-example:end -->
