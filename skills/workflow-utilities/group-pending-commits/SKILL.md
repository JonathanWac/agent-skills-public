---
name: group-pending-commits
description: Use when the user asks to group pending commits, organize uncommitted git changes, split a messy working tree into logical commits, plan commits from pending/new/modified files, or review a commit split before staging. Use when they mention grouped commits, commit batches, related-feature commits, or approving a commit plan.
---

# Group pending commits

Turn the current uncommitted work into a **reviewable split plan**, then commit **only after the user approves** the groups and messages.

**Core principle:** Propose first. Mutate git only after explicit approval of this plan.

**Violating the letter of the approval gate is violating the spirit of the gate.**

## When not to use

- The user already named exact files and one message ("commit these as X") — follow that, do not invent extra splits.
- A merge/rebase/cherry-pick is in progress — stop and say so.
- They asked only for a message for **already staged** files as one commit — do not regroup unless they also asked to split.

## 1. Survey (read-only)

Run these in parallel. Do not stage, commit, stash, reset, or checkout.

```bash
git status --porcelain=v1 --branch
git diff --stat
git diff --cached --stat
git log -8 --oneline
```

Also read the effective author identity for this repository with `git var GIT_AUTHOR_IDENT`. This resolves the identity Git will use for a commit, including environment overrides. Show the author name and email in the plan. If Git cannot resolve the identity, report that output or error explicitly; do not guess or change Git configuration.

Then read enough of `git diff`, `git diff --cached`, and untracked file contents to know **why** each path changed. Path + `--stat` is enough when intent is obvious; open the full diff when it is not.

Cover **staged + unstaged + untracked** as one pool. Respect an existing staged set only when it already matches one coherent group; otherwise include those paths in the plan instead of committing them early.

If porcelain is empty, say so and stop.

## 2. Group

A group is **one reviewer-revertible concern** (one feature, one fix, one refactor, one chore), not one file and not the whole week of work.

Keep together:

- Implementation + the tests that cover it
- Schema/API + the code that consumes it
- Dependency manifest + lockfile
- Docs that describe **this** change

Split apart:

- Unrelated single-concern features that happened to sit uncommitted together
- Behavior change vs drive-by refactor/formatting
- Standalone docs, CI, or config with no code reason
- Generated or local-only noise (never a feature group)

Exclude from every group unless the user names them: secrets, `.env*`, credentials, auth tokens or cookie dumps, private keys, local/live config overrides (e.g., `config.local.*`, `config.live.*`), local data directories, debug logs, large binaries, and anything gitignored.

**Mixed-concern files:** When one or more files contain edits spanning multiple concerns, **do not** use `git add -p` / `-i` (interactive staging is unsupported here) and **do not** silently fold them into a clean single-concern group. Instead, **propose a dedicated `[mixed-files]` commit group directly inside the numbered `## Groups` plan**. Clearly label it as a mixed-files commit, list which concerns each file spans, and explain why grouping those files together makes sense (for example, tightly coupled edits or keeping the working tree buildable without manual hunk splitting). At the approval gate, the user can approve the `[mixed-files]` group as proposed, reassign files to another group, drop it, or split the files manually first.

Each group should leave the tree in a buildable state. If reverting group A would break group B, merge them or reorder until that is false.

Commit order: mechanical/refactor → fix → feature → tests-only → docs/chore. Place any `[mixed-files]` group where build and dependency order require it (typically after foundational refactors/fixes and alongside or after the concerns it touches so every commit stays buildable).

Match this repo's recent `git log` voice. If history is Conventional Commits, use `type(scope): summary`. Otherwise match the repo. Subject: imperative, no trailing period, ~72 chars. Body only for **why**, breaking notes, or summarizing the concerns spanned by a `[mixed-files]` commit. Keep `[mixed-files]` as the plan-group label rather than forcing it into the git commit subject unless the repo uses that convention. No invented issue IDs, `Co-authored-by`, or `Generated-by` trailers.

## 3. Present the plan (required shape)

Output **exactly** this structure, then stop. Do not run `git add` or `git commit` in the same turn as the first plan.

```markdown
# Commit plan

Branch: <branch>  Base: <short sha>
Commit author: <name> <<email>>
Pending: N files (staged a / unstaged b / untracked c)

## Groups
### 1. <subject>
Why: <one sentence>
Files:
- path (new|modified|deleted|renamed)
Message:
<full message including optional body>

### 2. [mixed-files] <subject>
Why: <why these mixed-concern files are grouped into one commit>
Concerns spanned: <concern A>, <concern B>
Files:
- path (new|modified|deleted|renamed) — spans: <concern A>, <concern B>
Message:
<full message including optional body describing the spanned concerns>

## Excluded
- path — reason (or None)

Approve groups 1–N, edit a message, move/reassign a file, drop a group, or ask to split any `[mixed-files]` group manually.
```

Include a `[mixed-files]` group whenever one or more pending files span multiple concerns; omit it when every file maps cleanly to a single concern. If everything is one concern, still use this shape with a single group. Do not dump a wall of diffs.

## 4. Approval gate

Approval is explicit: `yes`, `looks good`, `commit`, `do 1 and 3`, or an edited plan they want executed.

Not approval: presenting the plan, silence, a new unrelated question, or "continue coding".

If they edit grouping, reassign/split a `[mixed-files]` file, or change messages, re-show the full plan, then wait again unless they also said to commit the edited version.

| Excuse | Reality |
|--------|---------|
| "They invoked the skill, that's approval" | The skill is for the **plan**. Commits wait. |
| "It's one obvious group" | Still show the plan once. |
| "I'll commit then they can amend" | No silent commits; no amend unless they asked and amend rules allow it. |
| "git add . is faster" | Stage listed paths only. |
| "Hooks will slow us down" | Never `--no-verify`. |
| "Mixed file, I'll patch-stage" | Interactive patch is off-limits; propose a labeled `[mixed-files]` group in the plan and let the user approve, reassign, or split it. |
| "Mixed files can't go in the plan" | Don't leave them stranded outside the numbered plan; propose a labeled `[mixed-files]` group with spanned concerns and rationale. |

## 5. After approval, execute

For each **approved** group, in order:

1. `git add -- <paths>` for that group only (quote paths; include deletions with `git add -u -- <path>` when needed).
2. Check `git diff --cached --name-only` matches **exactly** that group's files. If not, stop; do not commit.
3. Scan staged diff for secrets. If found, unstage and stop.
4. Commit with a HEREDOC / PowerShell here-string (never a one-line `-m` mashed with an unescaped body):

Bash / zsh:

```bash
git commit -m "$(cat <<'EOF'
subject

optional body
EOF
)"
```

PowerShell:

```powershell
git commit -m @'
subject

optional body
'@
```

5. On hook failure, leave the index as git left it, report the error, do not `--no-verify` or amend.

After the last approved group: `git status --porcelain=v1` and list leftover uncommitted paths.

Do not push, amend, rebase, reset, stash, force, skip hooks, rewrite git config, or create a PR unless the user separately asked.

## Red flags — STOP

- About to `git add .` / `git add -A`
- About to commit in the same turn as the first plan
- Interactive `git add -p`, `git rebase -i`, or any `-i` git command
- Bundling unrelated single-concern files because "they're all uncommitted"
- Silently hiding a mixed-concern file inside a single-concern group without labeling it
- Committing excluded local data or secrets "so the working tree is clean"
- Pushing as a courtesy after commits
