# Current model-routing validation policy - 2026-11-15

This matrix adds subject-aware model-route checks. It does not replace the 2026-11-14 process-route matrix below. Shared policy: [model routing](model-routing.md). New evidence is recorded in `work/validation/content-aware-model-routing/`. Independent source review and accepted behavioral verification remain later independent gates; this file is not a claim those synthetic cases passed.

| Input / caller | Current model-route obligation |
| --- | --- |
| Coding implementation in any domain, including UI and creative systems | Codex `gpt-6.1-terra` while Claude Code unavailable; once available, Claude Haiku/Sonnet/Opus by complexity; Claude quota/harness fallback is Grok 4.6 |
| Direct creative/media generation | Matching domain skill; Cursor Grok 4.6 only where selected by that workflow |
| Reviewer | Luna simple; Sol complex when Terra is builder; no routine Cursor reviewer route |
| Verifier | Codex Luna simple / Sol complex, collected separately; no routine Cursor verifier route |
| Explicit named provider/model/skill | Explicit choice wins; do not silently switch a locked route |
| Optional GLM/Kimi | Offer `glm-5p3`, `glm-5p3-flash`, `kimi-k3` only if present in the live catalog; not defaults; no billing/quality claim |
| Missing preferred model or required child-task capability | Stop/report; no silent family swap, overage, auth, or quota-fallback use for a recommendation miss |
| Image/video/GUI capability | Check actual tools; a model name is not a capability claim |
| Confirmed usage-limit fallback | Unchanged T3 adapter map; recommendations do not rewrite it |

# Current unified-route validation policy - 2026-11-14

This matrix supersedes the historical Batch E/pass routing expectations below. It specifies current acceptance checks, not a claim that new routes passed in earlier batches. New evidence is recorded in the execution workspace under `work/validation/t3-dynamic-execution-v2/`; independent source review and accepted behavioral verification remain separate gates.

| Input / caller | Current route and obligations |
| --- | --- |
| Ordinary implementation plan | `writing-plans`: bounded context, exact files/interfaces, acceptance criteria and executable checks |
| Complex/cross-system/high-risk/ticketed plan | `writing-plans`: integration seams, evidence-backed unknowns, dependencies/order, migrations/rollback where relevant, failure cases and risk-based validation |
| `plan-create-stories` ordinary or complex story | `writing-plans`, scale detail to risk |
| `plan-architecture` settled direction | `writing-plans` for task planning; preserve unresolved architecture/product boundaries |
| `piv-slice-epic` complex slice | Keep epic decomposition and artifact contract; downstream `writing-plans` |
| `implement-issue` large/risky approved RCA | `writing-plans`, then approved selected executor; small tightly coupled direct path retained |
| Approved Superpowers or legacy PIV artifact | Explicit supported executor first; otherwise prefer `dynamic-plan-execution-t3` with working T3 delegation; outside T3 retain `dynamic-plan-execution` |
| Unapproved/incomplete legacy PIV artifact | Normal approval/context gate; deprecation grants no approval |
| Explicit old planner name | Single announced redirect to `writing-plans`; no recursive or alternate planner |
| Approved creative-system implementation | Selected executor plus exactly one domain skill; planning belongs to `writing-plans` |
| Missing T3 mechanics after selecting T3 | Stop/report blocker; no silent inline execution |

The old seven-axis form, tiering and review-mode expectations govern only `dynamic-plan-execution`; T3 and explicit V2 own their configuration and gates. Check prose, map, scenarios, caller handoffs, writing-plans, discovery and applicable instructions together. Classify remaining PIV mentions as deprecation, approved-artifact compatibility, provenance or historical records; zero unclassified active routes is required.

## Historical validation record (superseded for current routing)

All material below records actual 2026-09-04 results and earlier policy. Its tiering, PIV ownership, paths and seven-axis statements are historical, not current instructions or proof of this rollout.

# Integrated validation — Batch E

**Test date:** 2026-09-04  
**Scope:** Global Cursor skills under `~`, the dynamic
execution command alias, workflow-router references, adopted-skill packages,
Superpowers template availability, and the ast-grep CLI. No application
repository was present at the workspace root. Owned by
[workflow-router](../SKILL.md); inventory and rollback live in
[adoption-manifest.md](adoption-manifest.md).

## Deterministic checks

The following PowerShell checks were run from `~`:

```powershell
$adopted = 'workflow-router','dynamic-plan-execution','plan-create-prd',
  'plan-architecture','piv-slice-epic','rules-check-drift','opportunity-scan',
  'system-execution-report','second-brain-audit','plan-create-stories',
  'piv-plan-implementation','prepare-pr','investigate-issue','implement-issue',
  'system-evolution-review','ast-grep'
# Enumerate package files; validate SKILL.md frontmatter and unique names.
# Resolve every relative Markdown link and report missing targets.
# Scan adopted packages and alias for Claude-only required syntax, duplicate
# procedure content, dropped destinations, and unauthorized mutation wording.
```

Results:

- 16 adopted packages and 24 files were present (25 after this validation
  reference was added).
- All 16 `SKILL.md` files had valid `name`/`description` frontmatter; names
  were unique. Batch E originally wrote “15”; that count was wrong.
- Batch E counted five relative-link occurrences in `dynamic-plan-execution`
  and the manifest; that count missed unlinked `model-policy.md` and missing
  `workflow-router/SKILL.md` links to its five references. Corrected in the
  final review-and-fix below.
- The alias was 556 characters, pointed to the exact
  `.cursor\skills\dynamic-plan-execution\SKILL.md` source, and contained no
  copied axes, model tables, or procedure terms.
- No required Claude-only tool syntax, `.claude` output path, POSIX-only
  pipeline, repository-specific validation, or silent external mutation was
  found in the adopted package text. `.claude` occurrences in origin/source
  URLs are descriptive provenance, not required runtime syntax.
- No orphan reference or script file was found in the adopted packages.
- Dropped destinations were absent: `prime-backend`, `prime-frontend`,
  `piv-implement`, `piv-validate`, `piv-fix-review-findings`,
  `piv-review-pr`, and `ablate-ai-layer`.

## Routing scenario matrix

Each scenario has exactly one primary process route. Composition is limited to
the listed optional profile/domain skill; mutation remains local/read-only
unless the scenario explicitly authorizes otherwise. Handoff is the next
owning workflow or report.

| Prompt shape | Primary route | Allowed composition | Mutation boundary | Handoff |
|---|---|---|---|---|
| Vague product idea | Superpowers `brainstorming` | None initially | Conversation only | `plan-create-prd` after intent settles |
| Settled product requirements | `plan-create-prd` | Optional `frontend`/`backend` profile | Local PRD only | `plan-architecture`, slicing, stories, or ordinary planning |
| Requirements with unresolved architecture | `plan-architecture` | At most one context profile | Local decision document only | Slicing, stories, or PIV planning |
| Ordinary localized implementation planning | Superpowers `writing-plans` | Optional one context profile | Local plan only | `dynamic-plan-execution` after approval |
| Complex/cross-system/high-risk/ticketed planning | `piv-plan-implementation` | Optional one context profile | Local PIV plan only | `dynamic-plan-execution` after approval |
| Epic artifact decomposition | `piv-slice-epic` | Optional one context profile | Local epic-slice artifact | PIV or ordinary planning |
| Local backlog from approved PRD/epic | `plan-create-stories` | Optional one context profile | Local backlog only | Superpowers planning or PIV planning |
| Approved Superpowers plan | `dynamic-plan-execution` | Optional matching domain skill | Plan-authorized code only; commits require locked policy | `system-execution-report` |
| Approved PIV plan | `dynamic-plan-execution` | Optional matching domain skill | Same as above | `system-execution-report` |
| Explicit inline execution | Offer Superpowers `executing-plans` | None | Only after user chooses fallback | Superpowers verification/finish |
| Subagent execution unavailable | Offer Superpowers `executing-plans`; wait for user choice | None | No silent workflow switch | Superpowers verification/finish |
| Direct image/video/comic/sprite/tileset generation | Matching existing domain skill | No dynamic executor | Domain-specific generation boundary | Domain skill report |
| Approved planned substantial creative-system implementation | `dynamic-plan-execution` | Exactly one matching creative domain skill | Explicitly authorized implementation; no ordinary media-generation expansion | `system-execution-report` |
| Explicitly named skill/command | Named skill/command | Its documented composition only | Its safety gate | Owning workflow report |
| Specific subagent assignment | Assigned workflow | No router or `using-superpowers` recursion | Assignment scope only | Parent orchestrator |
| Same goal already routed | Existing route | No duplicate process | Existing route boundary | Existing workflow handoff |
| `piv-implement` implied | `dynamic-plan-execution` | None beyond plan/domain rules | Dynamic executor gate | Execution evidence |
| `piv-validate` requested universally | Plan-defined validation | None | No standalone validation mutation | Execution evidence |
| `prime-backend`/`prime-frontend` requested | Planning/diagnosis route plus profile | Corresponding bounded profile | No standalone priming artifact | Parent workflow |
| Existing review feedback | Superpowers `receiving-code-review` | Optional explicit Bugbot or Security Review authority | No tracker mutation by default | Implementer/fix owner |
| PR review/security review request | Explicit Bugbot or Security Review | No imported duplicate review process | Read-only review unless separately authorized | Existing review handoff |
| Destination/artifact collision | Owning route stops `BLOCKED` | None | Preserve existing content; no overwrite | User decision |
| Unproven issue/failure | Superpowers `systematic-debugging` or `investigate-issue` | Optional bounded profile; never both diagnosis skills | Read-only RCA or in-session debug | `implement-issue` or PIV planning |
| Small approved current RCA | `implement-issue` | Optional bounded profile | Narrow code/test scope; no tracker mutation | Validation/report |
| Large/risky approved RCA | `piv-plan-implementation` | Optional bounded profile | Local plan first | `dynamic-plan-execution` |
| Rule/config drift | `rules-check-drift` | Optional bounded profile only if relevant | Advisory; no automatic edits | User-approved minimal change |
| Repeated workflow friction | `opportunity-scan` | Capability inventory only | Advisory; no installs/edits | User decision |
| Notes/memory audit | `second-brain-audit` | Available local/connector evidence | Read-only unless one-location approval | Audit report |
| Execution evidence supplied | `system-execution-report` | None | Local report only | `system-evolution-review` |
| Non-trivial feature process learning | `system-evolution-review` | None | Local review/log; recommendations only | User approval |
| Structural syntax relationship search | `ast-grep` | None | Search-only by default; rewrite requires approval | Search result |
| Local PR preparation | `prepare-pr` | None | Local paste-ready artifact only | Separately authorized shipping workflow |

Negative and collision cases all passed: no recursion, no duplicate planning
route, no standalone prime profile, no `piv-implement`, no universal
`piv-validate`, no imported review workflow, and no overwrite on destination
collision.

## Tiering and ownership checks

- Vague ideas use brainstorming.
- Ordinary established-pattern plans use Superpowers `writing-plans`, then
  dynamic execution after approval.
- Complex/high-risk plans use `piv-plan-implementation`, then dynamic
  execution after approval.
- Both approved plan families route to the same dynamic skill.
- `piv-implement` is never selected.
- Inline `executing-plans` is only an explicit user-chosen or
  subagent-unavailable fallback.
- Review feedback belongs to `receiving-code-review`; Bugbot and Security
  Review remain explicit specialized authorities. No duplicate review workflow
  was imported.
- Ordinary image, video, UI, and media
  generation bypasses dynamic execution. A substantial creative system may
  compose dynamic execution with one matching domain skill only after an
  approved implementation plan.
- Diagnosis is Superpowers `systematic-debugging` for in-session unproven
  failures, or `investigate-issue` for a durable local RCA, never both.
  Only a small approved current RCA can use `implement-issue`; larger or
  riskier RCAs plan before execution.

## Dynamic executor checks

Static inspection passed for:

- one seven-question AskQuestion contract, recommendation before the form, and
  dismissal/close/empty/cancel acceptance;
- aliases and Fast-model remapping/ban;
- explicit non-Fast model on every blueprint dispatch;
- same-generation Grok resolution, fallback, and per-run caching;
- single, batched, and per-task scopes;
- per-unit, final-only, and none timing;
- `per-unit` review scope equals the implementer unit; `final-only` is exactly
  one plan-scoped gate after all implementation;
- combined, separate, and review-and-fix architectures;
- maximum three review passes;
- local and cross-cutting fix handling;
- no parallel implementers/reviewers and no worktrees;
- main-orchestrator-only commit policy;
- plan contract/preflight, dependency order, task validation evidence,
  deviation ledger, and durable `system-execution-report` handoff.

The installed Superpowers directory contains:

- `SKILL.md`
- `implementer-prompt.md`
- `task-reviewer-prompt.md`
- `re-review-prompt.md`

The original command named absent `spec-reviewer-prompt.md` and
`code-quality-reviewer-prompt.md`. The dynamic skill was minimally repaired to
read the available templates and use its retained local prompt blueprints for
those missing architecture-specific templates. No plugin-cache file changed.

## Dependency and CLI checks

- `gh` was not required or installed by these skills; no GitHub CLI install was
  attempted.
- `akm` was not required or installed by these skills; no AKM install was
  attempted.
- `ast-grep` and `sg` both reported `ast-grep 0.45.3`; `sg` emitted only its
  documented deprecation warning.
- A PowerShell-safe temporary JavaScript fixture was searched with:

```powershell
ast-grep run --pattern 'console.log($$$ARGS)' --lang javascript --json <fixture>
```

The search returned one match at line 0, column 18. The fixture was removed
and `Test-Path` confirmed it no longer existed.

## Immutability and rollback

The exact pre-skill backup SHA-256 remained:

`ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`

No commit, push, PR, tracker mutation, or subagent dispatch occurred. The
Superpowers cache was not edited. This run changed only the dynamic skill
repair, this validation reference, and the adoption manifest.

Rollback: restore `subagent-execution-dynamic.md` from the exact
`.pre-skill-backup.md`, remove the Batch C/D adopted skill directories and this
validation reference, and restore the manifest to its pre-Batch-E content.
Do not remove unrelated user skills or edit Superpowers cache files. Before
restoring, verify the backup SHA-256 above.

## Limitations and final status

No live subagent dispatch, AskQuestion UI invocation, or external connector
call was performed because Batch E explicitly forbids dispatch and external
mutation. The routing and executor behavior were therefore validated by
deterministic static checks and scenario review, not an end-to-end dispatch.
The workspace is not a Git repository, so repository diff-based immutability
proof is unavailable; the backup hash and targeted file checks are the
available evidence.

**Final status after Batch E: DONE_WITH_CONCERNS** — all safe deterministic
checks passed and the one discovered template-path defect was repaired, but live
dispatch/UI and repository-level plugin immutability evidence were intentionally
unavailable. Batch E also under-counted required package links (see below).

## Final review-and-fix (2026-09-04)

This pass re-read adopted files and commands; it did not trust Batch E claims.
It did not dispatch additional subagents, edit Superpowers cache files, edit
the backup, or create commits.

Repairs in authorized files only:

- `workflow-router/SKILL.md` now links all five references and states the
  six-step precedence, subagent skip of both router and `using-superpowers`,
  `systematic-debugging` vs `investigate-issue`, and `prepare-pr` vs
  `finishing-a-development-branch`.
- Router map/scenarios/profiles gained coherent sibling links and the missing
  positive/collision rows; approved-plan wording replaced “complete plan”.
- `adoption-manifest.md` records Superpowers 6.2.0 cache path/version, current
  adopted families, and a unified rollback that removes only created assets
  and restores the command.
- `dynamic-plan-execution/SKILL.md` links `model-policy.md` and includes the
  seven-question AskQuestion form. Evidence contract names compaction
  survival. Prompt blueprints no longer require absent Superpowers
  architecture-specific filenames.
- `ast-grep/SKILL.md` records both `ast-grep` and `sg` 0.45.3 verification.

Re-verification of this pass is recorded in the parent review report. Live
AskQuestion UI and live subagent dispatch remain unexercised limitations.

Deterministic re-verify after repairs: 16 adopted packages, 25 files, unique
frontmatter names, 31 relative Markdown links all resolving, zero orphans,
dropped destinations still absent, backup SHA-256 unchanged
`ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`, alias
still a thin 556-character pointer with no copied axes, `@ast-grep/cli@0.45.3`
with both `ast-grep` and `sg` reporting that version, and a PowerShell-safe
fixture search returning one `console.log` match.

**Final status after pass 1: DONE_WITH_CONCERNS**

## Pass 2 review-and-fix (2026-09-04)

Independent re-read of the current tree; did not rubber-stamp pass 1. No
subagent dispatch, backup edit, Superpowers cache edit, plan/spec edit, or
commit.

Repairs in authorized files only:

- Router authorization now includes messages; scenarios and this matrix add
  the unavailable-subagent → `executing-plans` wait path.
- `dynamic-plan-execution` startup now overrides Superpowers SDD worktree,
  implementer-commit, POSIX script, always-per-task, extra final-review, and
  5-round loop defaults.
- Axis-scoped aliases; `end` is review_when-only; recommendation template
  includes proposed batch grouping; AskQuestion must not be replaced by a
  prose list when the UI exists.
- Prompt blueprints embed full requirements, forbid commit/subagent/router,
  and override Superpowers implementer “commit your work” / brief-file usage.
- `loop=no` requires in-session re-verification for all architectures.
- This file corrects the SKILL.md count from 15 to 16.
- `ast-grep` fixture guidance no longer prefers `New-TemporaryFile` (`.tmp`
  is not parsed even with `--lang`); a `.js` fixture matched `console.log`.

Live AskQuestion UI and live subagent dispatch remain unexercised
limitations.

Deterministic re-verify after pass 2 repairs: 16 adopted packages, 25 files,
16 unique `SKILL.md` names, 32 relative Markdown links all resolving, zero
orphans, dropped destinations still absent, backup SHA-256 unchanged
`ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54` (60,104
bytes), alias still a thin 556-character pointer with no copied axes,
`@ast-grep/cli@0.45.3` with both `ast-grep` and `sg` reporting that version.
A `.js` fixture search with `console.log($$$ARGS)` returned one match at
line 0, column 18; the same content in a `New-TemporaryFile` `.tmp` path
returned zero matches. The fixture was removed.

**Final status: DONE_WITH_CONCERNS**

## Pass 3 review-and-fix (2026-09-04)

Independent breaker re-read of the current tree; did not rubber-stamp pass 1
or 2. No subagent dispatch, backup edit, Superpowers cache edit, plan/spec
edit, or commit.

Repairs in authorized files only:

- `review-and-execution`, scenarios, and this file now distinguish `per-unit`
  scope from `final-only`'s one plan-scoped gate (no delayed per-unit fan-out).
- Creative-system execution requires an approved plan plus exactly one domain
  skill; dynamic scope no longer treats an unapproved "planned" system as an
  entry.
- `dynamic-plan-execution` includes one seven-question AskQuestion payload;
  aliases that are not form options (including `grok medium`) lock as announced
  overrides; `after-review` remaps when review is `none`.
- Cross-cutting and loop blueprints carry full requirements / no-commit /
  no-subagent / skip-router / required status wording; authorization lists
  PRs and comments.

Live AskQuestion UI and live subagent dispatch remain unexercised
limitations.

Deterministic re-verify after pass 3 repairs: 16 adopted packages, 25 files,
16 unique `SKILL.md` names, 33 relative Markdown links all resolving (32 plus
the new pass-3 manifest pointer to this file), zero orphans, dropped
destinations still absent, backup SHA-256 unchanged
`ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54` (60,104
bytes), alias still a thin 556-character pointer with no copied axes,
`@ast-grep/cli@0.45.3` with both `ast-grep` and `sg` reporting that version.
A `.js` fixture search with `console.log($$$ARGS)` returned one match; the
same content in a `New-TemporaryFile` `.tmp` path returned zero matches. The
fixture was removed. `gh` and `akm` remain absent and unrequired. No lints.

**Final status: DONE_WITH_CONCERNS**
