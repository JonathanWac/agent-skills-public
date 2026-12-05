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

## 1.0.0

Initial schema.

- Frontmatter `name: verify-app` with string `metadata.schema_version` and `metadata.generator`.
- Four-level ladder: L0 Unit (always required), L1 CLI, L2 Browser, L3 Desktop Computer Use.
- Fixed `##` and `###` headings, per-level status table, and per-level `Last Confirmed` records.
- Launch, fixtures, and cleanup sections need content or an explained `Not Applicable`; L1/L2 table status matches the subsection.
- L0 `Required — Baseline Missing` with `Gap:`; L3 `reasonCategory` with `browserNotViableReason`.
- No secrets or unfilled placeholders.

Migration steps: none.
