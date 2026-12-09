# Attribution & Licenses

Skills in `skills/core-workflow/` are custom, lean adaptations built for standalone multi-harness use and clean handoff to `t3-orchestration` executors. Several skills adapt ideas, structures, or checklists from MIT-licensed upstream projects:

| Upstream Project | Author / Organization | License | Adapted In |
| :--- | :--- | :--- | :--- |
| [obra/superpowers](https://github.com/obra/superpowers) | Jesse Vincent (`obra`) | MIT | `brainstorming` (local spec persistence & approach comparison), `writing-plans` (proportional plan structure, Review Focus, Self-Review, verification block), `verification-before-completion` (fresh-evidence iron law), `diagnosing-bugs` (3-strike architecture circuit breaker & multi-component boundary trace) |
| [cursor/plugins — `pstack`](https://github.com/cursor/plugins/tree/main/pstack) | Lauren Tan (`@poteto`) / Cursor | MIT | `how`, `why`, `blast-radius`, `sharpen`, `correct`, `unslop` (adapted to be harness-agnostic and self-contained with zero Cursor-only or model-slug coupling) |
| [mattpocock/skills](https://github.com/mattpocock/skills) | Matt Pocock | MIT | `diagnosing-bugs` (6-phase feedback-loop debugging discipline), `improve-codebase-architecture` (hot-spot deepening audit, inline deep-module vocabulary, `HTML-REPORT.md`), `brainstorming` (decision-tree grilling cadence) |

All upstream works are licensed under the MIT License; original copyright and permission notices apply to adapted portions.
