# Public agent skills

Reusable agent skills for coding harnesses that read `SKILL.md` folders (Claude Code, Codex, Cursor, Antigravity, OpenCode, T3 Code). Skills are grouped into independently installable collections, so you can take one collection or a compatible set without pulling everything.

## Collections

| Folder | What it is | Install standalone? |
| :--- | :--- | :--- |
| `skills/core-workflow` | Lean default workflow pack: spec and plan authoring, bug diagnosis, completion verification, plus manual-only power tools (`/how`, `/why`, `/blast-radius`, `/sharpen`, `/correct`, `/unslop`, `/improve-codebase-architecture`). | Yes — works with any harness. |
| `skills/t3-orchestration` | Team execution skills: `agent-team-t3` (Product Owner, Senior Engineer, worktree waves, review, verification) and `dynamic-plan-execution-t3` (single-writer milestone executor). | Yes, but designed for T3 Code, where cross-provider delegation tools exist. |
| `skills/workflow-utilities` | Standalone helpers: `verify-app-setup`, `group-pending-commits`, `handoff-session`, `intelligent-critique`, `retro`. | Yes. |
| `skills/superpowers` | Upstream Superpowers skill set, kept intact with its own provenance and license files. | Yes. |
| `skills/superpowers-t3-bridge` | `workflow-router`, which routes between the Superpowers workflow skills and the T3 executors. | Only with `superpowers` and `t3-orchestration`. |

## Suggested install sets

- **Default, low-token workflow:** `core-workflow` + `t3-orchestration` + `workflow-utilities`.
- **Team execution only:** `t3-orchestration` alone, for a harness that already has its own spec, plan, and review habits.
- **Full Superpowers workflow:** `superpowers` + `superpowers-t3-bridge` + `t3-orchestration`. The bridge expects both sides to be present.
- **Utilities only:** `workflow-utilities` alone.

## How the two workflow families differ

`core-workflow` keeps the useful discipline of a written spec and a written plan, but the plan stays architectural: goals, constraints, non-goals, file seams, wave boundaries, and a verification plan. It does not paste implementation code into plans for an executor to transcribe, which keeps planning and execution cheap with capable models.

`superpowers` keeps the original, more prescriptive workflow skills (`brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, and so on). Install it when you want that full ceremony and its always-on skill routing.

The two families are alternatives, not a stack: install one workflow family at a time, and keep `t3-orchestration` and `workflow-utilities` alongside whichever you choose, since both are family-neutral.

## Install

Copy or link the skill folders you want into your harness's skills directory, for example:

```text
~/.agents/skills/<skill-name>   # shared across several harnesses
~/.claude/skills/<skill-name>
~/.cursor/skills/<skill-name>
```

Each `skills/<collection>/<skill-name>/SKILL.md` is self-contained. Manual-only skills declare `disable-model-invocation: true`, so they run only when you invoke them by name.

Skills never install hooks or change harness configuration on their own. Your own bootstrap instructions decide which workflow a session follows.

## Licensing and attribution

Upstream provenance and license files ship with `skills/superpowers`. Adapted skill sources are credited in `skills/core-workflow/ATTRIBUTION.md`.
