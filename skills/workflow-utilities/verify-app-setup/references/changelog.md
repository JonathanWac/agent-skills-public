# verify-app Schema Changelog

## Versioning Policy

SemVer, compared by `scripts/check-verify-app.py` against each file's `metadata.schema_version`:

| Release | Meaning | Validator result for an older file |
| --- | --- | --- |
| PATCH | Compatible clarifications; no upgrade needed | exit `0`, `patchBehind: true` |
| MINOR | Additive fields or guidance; upgrade suggested, non-blocking | exit `2`, `breaking: false` |
| MAJOR | Required sections or contract changed; upgrade before relying on the file | exit `2`, `breaking: true` |

## Upgrade Procedure

1. Note the file's `schema_version`.
2. Apply the migration steps of **every** intermediate version, oldest first, up to the current one. Do not skip to the latest.
3. Preserve all project-specific content: commands, ports, routes, fixtures, custom recipes, extra sections, and referenced files. Change only what a migration step requires.
4. Keep each `Last Confirmed` line unless a step or an edit changed what that level runs; then record it as `unconfirmed` until observed again.
5. Only then set `metadata.schema_version` to the current version.
6. Re-run `check-verify-app.py`; it must exit `0`.

**Repair** (`INVALID`): fix each reported error under the same preservation rule. A file with no readable `schema_version` (for example, hand-written) is restructured to the current schema in [verify-app-schema.md](verify-app-schema.md).

A file whose version is **newer** than this changelog means `verify-app-setup` is out of date, even if the validator reports `CURRENT` or `INVALID`. Edit nothing in it, never downgrade it, and update `verify-app-setup` first.

## 1.1.1

Compatible guidance clarifications preventing hollow live verification, silent sidecar exclusions, and L2-to-L3 misrouting. No structural schema changes; existing `1.1.0` playbooks remain `CURRENT` (exit `0`, `patchBehind: true`).

- Discovery and `Audit` mode check major routes, subsystems, and local sidecars for coverage drift and stale exclusions; core local subsystems are never silently banned from L1/L2 without user sign-off.
- Data boundaries clarify the three-tier isolation pattern: Host/External (forbidden), Project-local Operator (read-only/clean binary source), and Project-local Verify Sandbox (allowed and expected for live L1/L2).
- L1 and L2 procedures require exercising real user flows end-to-end and asserting real state transitions/side effects — never accepting a disabled or missing-runtime fallback screen as live proof.
- L3 invalid reasons explicitly exclude unprovisioned local sidecars and missing verify fixtures; localhost web UI routes remain L2 surfaces.
- Setup smoke-checks L1 and L2 (including one live flow and cleanup) when an isolated verify sandbox exists.

Migration steps from 1.1.0: none required (optional audit recommended for repos with local sidecars or isolated verify runtimes).

## 1.1.0

The playbook becomes a reference an agent picks from, and computer use is opt-in.

- L3 gains the status `Restricted`, the default. `Applicable` requires a `computerUseAuthorized: YYYY-MM-DD - ...` line recording the user's explicit opt-in. A `Restricted` L3 may still list its `reasonCategory` surfaces.
- `Last Confirmed` gains the state `restricted`, used for L3 exactly when it is `Restricted`.
- L1 and L2 drop `Required`; each applicable one needs a `Use when:` line and is written as start → exercise → check.
- The title intro says the playbook is a reference: pick the lowest level that proves the change, and never use a `Restricted` level.
- L0 also documents how to run a narrower set.

These rules apply to files declaring `1.1.0` or later; a valid `1.0.0` file reports `OUTDATED` (non-breaking).

Migration steps from 1.0.0:

1. Add the usage guidance to the intro under the `# Verify` title.
2. L3 `Applicable` or `Required`: ask the user whether to keep computer use. On an explicit yes, mark it `Applicable` and add `computerUseAuthorized:` with today's date and their words. Otherwise mark it `Restricted`, start the text with `Restricted - computer use is not authorized`, keep the `reasonCategory` pairs, drop interaction steps, and set its `Last Confirmed` state to `restricted`.
3. L1 or L2 `Required`: change to `Applicable` and keep the intent as a `Use when:` line. Add a `Use when:` line to every other applicable L1 or L2.
4. Restructure applicable L1/L2 text into start → exercise → check, keeping every command, port, route, and recipe. An L1 that only dry-runs a launcher gains how to launch or reuse the real app and call it.
5. Keep `Last Confirmed` records whose level still runs the same thing; a level whose commands changed becomes `unconfirmed`.

## 1.0.0

Initial schema.

- Frontmatter `name: verify-app` with string `metadata.schema_version` and `metadata.generator`.
- Four-level ladder: L0 Unit (always required), L1 CLI, L2 Browser, L3 Desktop Computer Use.
- Fixed `##` and `###` headings, per-level status table, and per-level `Last Confirmed` records.
- Launch, fixtures, and cleanup sections need content or an explained `Not Applicable`; L1/L2 table status matches the subsection.
- L0 `Required — Baseline Missing` with `Gap:`; L3 `reasonCategory` with `browserNotViableReason`.
- No secrets or unfilled placeholders.

Migration steps: none.
