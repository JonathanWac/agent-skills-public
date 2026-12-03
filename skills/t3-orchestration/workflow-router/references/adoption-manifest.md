> Current planning/execution adaptation (2026-11-14): new implementation planning at every risk level belongs to `writing-plans`, with proportionate detail. Approved execution prefers `dynamic-plan-execution-t3` with working T3 delegation, preserves explicit supported choices and native execution outside T3. The old `piv-plan-implementation` entrypoint is a deprecated single redirect; approved legacy artifacts remain executable with normal gates. `piv-slice-epic` is retained unchanged except for its downstream planning destination.
>
> The original local planner/resources are archived outside discovery at `~/.agents/retired-skills/piv-plan-implementation/`; source remains `coleam00/skills`, upstream name `piv-plan-implementation`, SHA `fb2e876f057c5356d6603ba0c52d6b4418d893ba`. This local deprecation is not an upstream removal. Rollback snapshots/hashes and scoped diffs are in the execution workspace `work/validation/t3-dynamic-execution-v2/`. Restore only scoped text and the verified original tree, preserving later unrelated edits; retain `piv-slice-epic` and existing plan artifacts. Remove only newly created links after checking targets, never their canonical folders or caches.
>
> Earlier Batch A-E inventories, adopted-package lists, source links and rollback lists below are historical. They do not instruct current selection of the deprecated planner or certify this rollout.

# Batch A adoption manifest

> Current Superpowers installation (2026-11-14): the user selected one shared
> standalone library at `~/.agents/skills`, replacing the
> historical host-plugin discovery arrangement described below. Upstream
> version 7.0.2, commit `22f0b463e7a5e579904dd6211a520321035526f7`;
> 15 skills with per-skill Claude discovery junctions. Codex and Cursor use the
> shared root directly. Provenance and hashes:
> `~/.agents/installations/superpowers.json`.
> Earlier adoption batches remain historical records, not current instructions
> to reactivate a duplicate Superpowers plugin.

<!-- Batch A baseline and rollback record | 2026-09-04 -->

Companion files: [SKILL.md](../SKILL.md), [integrated validation](integrated-validation.md).

## Scope and source

- Scope: global Cursor configuration under `~`; this is not a project repository.
- Upstream: `https://github.com/coleam00/skills`
- Inspected upstream main-tree SHA: `fb2e876f057c5356d6603ba0c52d6b4418d893ba`
- Batch: A — inventory, backup, and workflow router foundation.
- Superpowers `using-superpowers` remains untouched.
- Superpowers source/version context (read-only, not copied or edited):
  - Plugin cache: `~\.cursor\plugins\cache\cursor-public\superpowers\d884ae04edebef577e82ff7c4e143debd0bbec99`
  - Plugin version: `6.2.0` (`.cursor-plugin/plugin.json` and `package.json`)
  - `using-superpowers`: `...\skills\using-superpowers\SKILL.md` under that cache
  - Cache tree id: `d884ae04edebef577e82ff7c4e143debd0bbec99`

## Baseline inventory

### User skills — `.cursor\skills`

Pre-existing local domain, media, and utility skills preserved unchanged at baseline (individual personal skill names omitted from public manifest).

### Cross-agent skills — `.agents\skills`

Pre-existing cross-agent utility and diagramming skills preserved unchanged at baseline.

### Cursor-supplied skills — `.cursor\skills-cursor`

`automate`, `autopilot`, `canvas`, `create-hook`, `create-rule`, `create-skill`, `create-subagent`, `deploy-with-vercel`, `goal`, `loop`, `migrate-to-skills`, `new-repo`, `onboard`, `origin`, `rename-chat`, `review`, `review-bugbot`, `review-security`, `sdk`, `share`, `shell`, `split-to-prs`, `statusline`, `update-cli-config`, `update-cursor-settings`.

### Superpowers plugin skills

`brainstorming`, `dispatching-parallel-agents`, `executing-plans`, `finishing-a-development-branch`, `receiving-code-review`, `requesting-code-review`, `subagent-driven-development`, `systematic-debugging`, `test-driven-development`, `using-git-worktrees`, `using-superpowers`, `verification-before-completion`, `writing-plans`, `writing-skills`.

### Commands

Pre-existing local commands preserved unchanged, plus `subagent-execution-dynamic.md` (converted in Batch C).

## Planned destination collision check

Checked under `.cursor\skills` before creation. Every planned destination was absent and therefore **AVAILABLE** at baseline:

`workflow-router`, `dynamic-plan-execution`, `plan-create-prd`, `plan-architecture`, `piv-slice-epic`, `rules-check-drift`, `opportunity-scan`, `system-execution-report`, `second-brain-audit`, `plan-create-stories`, `piv-plan-implementation`, `prepare-pr`, `investigate-issue`, `implement-issue`, `system-evolution-review`, `ast-grep`.

No pre-existing destination had user-owned content. Future batches must stop and report **BLOCKED** rather than overwrite any destination that appears.

## Batch A results

- Created `~\.cursor\skills\workflow-router\SKILL.md`.
- Created router references: `routing-map.md`, `context-profiles.md`, `routing-scenarios.md`, and this manifest.
- Created exact backup `~\.cursor\commands\subagent-execution-dynamic.pre-skill-backup.md`.
- Original command was not altered.
- No Superpowers plugin-cache files were altered.
- No standalone prime skills were created.
- No commits, pushes, external writes, tracker mutations, or plan/design-spec edits were performed.

## Validation results

- Router package contains exactly five files: `SKILL.md` plus four reference/manifest files.
- Relative-link scan: PASS; no broken relative links found.
- `SKILL.md` frontmatter (`name` and `description`): PASS.
- Anti-recursion, specific-subagent skip, external-write gate, and Fast-model guard wording: PASS.
- Standalone prime skill scan: PASS; no `prime-backend` or `prime-frontend` files created.
- Destination safety recheck: PASS; only `workflow-router` contains the newly created package; all other planned destinations remain absent.
- Backup SHA-256: original and backup both `ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`; byte identity PASS. Both files are 60,104 bytes.
- Original command remained unchanged during Batch A.

## Rollback

If the later conversion is rolled back, remove only the newly created `workflow-router` directory and restore the original command from the exact pre-skill backup:

1. Confirm the backup exists and matches the recorded identity.
2. Copy `subagent-execution-dynamic.pre-skill-backup.md` over `subagent-execution-dynamic.md`.
3. Remove only `.cursor\skills\workflow-router\` and its newly created contents.
4. Re-run the byte identity check and confirm all other user files are unchanged.

Do not remove or restore unrelated skills, commands, or Superpowers plugin-cache files.

## Batch B adoption

- Batch: B — seven approved process-skill adaptations.
- Upstream: `https://github.com/coleam00/skills`
- Inspected upstream tree SHA: `fb2e876f057c5356d6603ba0c52d6b4418d893ba`
- Local destinations:
  - `~\.cursor\skills\plan-create-prd\SKILL.md`
  - `~\.cursor\skills\plan-architecture\SKILL.md`
  - `~\.cursor\skills\piv-slice-epic\SKILL.md`
  - `~\.cursor\skills\rules-check-drift\SKILL.md`
  - `~\.cursor\skills\opportunity-scan\SKILL.md`
  - `~\.cursor\skills\system-execution-report\SKILL.md`
  - `~\.cursor\skills\second-brain-audit\SKILL.md`
- Adaptation summary: Cursor-native terminology and available tools; AGENTS.md and `.cursor/rules` first-class;
  neutral `docs/agent/` output; local/read-only defaults; explicit authorization for external writes; router
  ownership preserved; progressive disclosure retained. The optional upstream second-brain `audit.py` was
  inspected but not copied because no local package wiring requires it.
- Validation: destination absence confirmed before creation; upstream SKILL.md files fetched and read for all seven;
  upstream bundled resource inventory fetched and the second-brain script inspected; frontmatter, relative-link,
  forbidden-token, and scope checks run after creation.

### Batch B rollback

Remove only these seven newly created directories:

`plan-create-prd`, `plan-architecture`, `piv-slice-epic`, `rules-check-drift`, `opportunity-scan`,
`system-execution-report`, and `second-brain-audit` under `~\.cursor\skills\`.

Do not remove or restore the router, its prior references, commands, design spec, Superpowers plugin-cache files,
or unrelated user skills.

## Batch C adoption

- Batch: C — convert dynamic subagent execution from a command into a global skill.
- Scope: `~`; no Git repository was assumed and no commits were created.
- Files added:
  - `~\.cursor\skills\dynamic-plan-execution\SKILL.md`
  - `~\.cursor\skills\dynamic-plan-execution\references\model-policy.md`
  - `~\.cursor\skills\dynamic-plan-execution\references\review-and-execution.md`
  - `~\.cursor\skills\dynamic-plan-execution\references\prompt-blueprints.md`
  - `~\.cursor\skills\dynamic-plan-execution\references\evidence-contract.md`
- File replaced with thin alias:
  - `~\.cursor\commands\subagent-execution-dynamic.md`
- Preserved unchanged:
  - `~\.cursor\commands\subagent-execution-dynamic.pre-skill-backup.md`
  - Superpowers plugin-cache files, the implementation plan, and the design spec.
- Adaptation: retained startup/template loading, plan preflight and contract
  detection, all seven axes and aliases, non-Fast explicit model dispatch with
  same-generation Grok resolution, dependency-ordered unit execution, review
  scope/timing/architecture/loop semantics, local/cross-cutting fixes, main
  orchestrator commit policy, no-worktree/no-parallel-implementer safety,
  durable execution evidence, and the task-linked deviation ledger. Both the
  slash command and workflow-router route point to the same skill source.

### Batch C validation

- Backup SHA-256 remains
  `ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`.
- Alias is concise, names the exact skill path, requires all linked references,
  and contains no copied model tables, axes, or prompt blueprints.
- All five skill files are linked from `SKILL.md`; relative links resolve.
- Frontmatter is present for the skill and alias; no Fast model is offered as a
  default or dispatch; explicit model, seven axes, aliases, review scope,
  final-only/no-duplicate-gate, commit, and worktree rules are present.
- Plan compatibility/preflight, durable workspace/evidence, deviation ledger,
  and `system-execution-report` handoff are present.
- Conceptual route check: approved Superpowers and PIV plans select
  `dynamic-plan-execution`; the command alias reads that same skill.
- No commits, external writes, subagent dispatches, plugin-cache edits, plan
  edits, or design-spec edits were performed.

### Batch C rollback

1. Confirm the preserved backup exists and matches the recorded SHA-256.
2. Restore `subagent-execution-dynamic.md` from
   `subagent-execution-dynamic.pre-skill-backup.md`.
3. Remove only `.cursor\skills\dynamic-plan-execution\` and its five newly
   created files.
4. Leave the workflow router, Batch A/B artifacts, plan, design spec,
   Superpowers plugin cache, and unrelated user files unchanged.

## Batch D adoption

- Batch: D — bounded context profiles and seven local workflow skills.
- Upstream: `https://github.com/coleam00/skills`
- Inspected upstream tree SHA: `fb2e876f057c5356d6603ba0c52d6b4418d893ba`.
- Inspected source skills: `prime-backend`, `prime-frontend`,
  `plan-create-stories`, `piv-plan-implementation`, `piv-create-pr`,
  `piv-investigate-issue`, `piv-implement-issue`, `system-evolution-review`,
  and `ast-grep`; the upstream ast-grep `references/rule_reference.md` was
  inspected and not copied.
- Profile update:
  `~\.cursor\skills\workflow-router\references\context-profiles.md`
  now defines bounded inputs/surfaces, concise outputs, stop/skip conditions,
  orientation-only use, and attachment to planning, diagnosis, and
  implementation preparation. Prime skills remain absent.
- Files created:
  - `~\.cursor\skills\plan-create-stories\SKILL.md`
  - `~\.cursor\skills\piv-plan-implementation\SKILL.md`
  - `~\.cursor\skills\prepare-pr\SKILL.md`
  - `~\.cursor\skills\investigate-issue\SKILL.md`
  - `~\.cursor\skills\implement-issue\SKILL.md`
  - `~\.cursor\skills\system-evolution-review\SKILL.md`
  - `~\.cursor\skills\ast-grep\SKILL.md`
- CLI evidence: exact approved command
  `npm install -g @ast-grep/cli@0.45.3` succeeded. Both
  `~\AppData\Roaming\npm\ast-grep.ps1` and
  `~\AppData\Roaming\npm\sg.ps1` are available and report
  `ast-grep 0.45.3`; `sg` additionally reports its deprecation warning.
- Adaptation: local `docs/agent/` artifacts, Cursor-native terminology,
  Windows-safe procedures, focused searches, explicit approval gates, and
  no automatic external writes. Every new skill records its upstream name,
  URL/SHA, retained/removed behavior, and local safety constraints.
- Validation: frontmatter and required boundary scan passed; relative-link
  scan passed (no new relative links); forbidden legacy destination scan
  passed; review authorities remain receiving-code-review, Bugbot, and
  Security Review; no commits, pushes, tracker mutations, plan/design-spec
  edits, or Superpowers plugin-cache edits were performed.

### Batch D rollback

Remove only the seven newly created directories:
`plan-create-stories`, `piv-plan-implementation`, `prepare-pr`,
`investigate-issue`, `implement-issue`, `system-evolution-review`, and
`ast-grep` under `~\.cursor\skills\`. Restore
`context-profiles.md` from the Batch A baseline content (or the prior state
recorded before Batch D). Leave all other skills, router files, plan,
design-spec, commands, and Superpowers plugin-cache files unchanged. The
global npm CLI installation is separately removable only if the user
explicitly authorizes package removal.

## Batch E integrated validation

- Batch: E — integrated validation and minimal repair.
- Validation reference:
  [integrated-validation.md](integrated-validation.md).
- Final status for every adopted skill: `DONE_WITH_CONCERNS`. Each package
  passed deterministic frontmatter, uniqueness, link, boundary, routing, and
  dropped-candidate checks. `dynamic-plan-execution` received one minimal
  repair so its startup names the installed Superpowers templates and falls
  back to retained local blueprints when architecture-specific templates are
  absent.
- The thin command alias and automatic router route both use
  `.cursor\skills\dynamic-plan-execution\SKILL.md` as their source of truth.
- No Superpowers plugin-cache file, backup, implementation plan, or design
  specification was modified. No commits, pushes, external writes, tracker
  mutations, or subagent dispatches occurred.
- Remaining concerns are documented in the validation reference: live
  AskQuestion/dispatch behavior and repository-level plugin-cache immutability
  could not be exercised in this non-repository workspace under the
  no-dispatch constraint.

### Batch E rollback

1. Verify the backup SHA-256 remains
   `ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`.
2. Restore `subagent-execution-dynamic.md` from
   `subagent-execution-dynamic.pre-skill-backup.md` if reverting the Batch C
   conversion.
3. Remove only the Batch C/D adopted skill directories, the Batch E
   `integrated-validation.md` reference, and the Batch E manifest section.
4. Restore `adoption-manifest.md` to its pre-Batch-E content.
5. Leave all unrelated user skills, the router baseline, plan, design
   specification, backup, and Superpowers plugin-cache files unchanged.

## Current adopted families

User process skills added by this adoption (in addition to the Batch A baseline
domain skills): `workflow-router`, `dynamic-plan-execution`, `plan-create-prd`,
`plan-architecture`, `piv-slice-epic`, `rules-check-drift`, `opportunity-scan`,
`system-execution-report`, `second-brain-audit`, `plan-create-stories`,
`piv-plan-implementation`, `prepare-pr`, `investigate-issue`, `implement-issue`,
`system-evolution-review`, `ast-grep`.

Exact backup (unchanged): `~\.cursor\commands\subagent-execution-dynamic.pre-skill-backup.md`
SHA-256 `ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`.

## Unified rollback

Remove only newly created assets and restore the command. Do not touch
pre-existing user skills, Superpowers plugin-cache files, the implementation
plan, or the design spec.

1. Confirm the backup exists and matches SHA-256
   `ED36EFB6A5DC6E02812816F6792C81BACCD7DEC472E51AD14DDE5E5FA3B87B54`.
2. Copy `subagent-execution-dynamic.pre-skill-backup.md` over
   `subagent-execution-dynamic.md`.
3. Remove only these directories under `~\.cursor\skills\`:
   `workflow-router`, `dynamic-plan-execution`, `plan-create-prd`,
   `plan-architecture`, `piv-slice-epic`, `rules-check-drift`,
   `opportunity-scan`, `system-execution-report`, `second-brain-audit`,
   `plan-create-stories`, `piv-plan-implementation`, `prepare-pr`,
   `investigate-issue`, `implement-issue`, `system-evolution-review`,
   `ast-grep`.
4. Leave the global `@ast-grep/cli@0.45.3` install in place unless the user
   explicitly authorizes package removal.
5. Re-check backup identity and that unrelated user files remain.

## Final review-and-fix (2026-09-04)

- Reviewer: configured Grok dispatch of the adoption plan; no additional
  subagents created.
- Repairs: router required-reference links and diagnosis/PR trigger
  boundaries; Superpowers source/version context; unified rollback;
  `dynamic-plan-execution` link to `model-policy.md` plus compact AskQuestion
  form; compaction note; local blueprint fallback wording; ast-grep/sg
  0.45.3 note; honest validation corrections.
- Validation reference: [integrated-validation.md](integrated-validation.md).
- Pass 1 status: `DONE_WITH_CONCERNS` — live AskQuestion/dispatch remains
  unexercised by design.

## Pass 2 review-and-fix (2026-09-04)

- Independent re-read; did not rubber-stamp pass 1.
- Repairs: router `messages` authorization; unavailable-subagent scenario;
  SDD override at dynamic startup; axis-scoped aliases and batch grouping;
  Superpowers implementer commit/brief-file override in blueprints; `loop=no`
  re-verification; SKILL.md count 16; ast-grep fixture extension guidance.
- Validation reference: [integrated-validation.md](integrated-validation.md).
- Status: `DONE_WITH_CONCERNS` — live AskQuestion/dispatch still unexercised.

## Pass 3 review-and-fix (2026-09-04)

- Independent breaker re-read; did not rubber-stamp pass 1 or 2.
- Repairs: `final-only` vs implementer-scope contradiction; approved-plan
  creative-system route; one seven-question AskQuestion payload; cross-cutting
  full requirements; comments/PRs authorization; `grok medium` override (not a
  silent High swap); `after-review` remap when review is `none`.
- Validation reference: [integrated-validation.md](integrated-validation.md).
- Status: `DONE_WITH_CONCERNS` — live AskQuestion/dispatch still unexercised.
