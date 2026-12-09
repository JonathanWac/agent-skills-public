---
name: improve-codebase-architecture
description: Use only when explicitly invoked via /improve-codebase-architecture to scan a codebase for shallow-module friction, present deepening candidates in a visual HTML report, and grill through the chosen refactor.
disable-model-invocation: true
---

# Improve Codebase Architecture

Surface architectural friction and propose **deepening opportunities**: refactors that turn shallow modules into deep ones to improve testability, locality, and navigability.

## Architecture Vocabulary (Use Consistently)

Use these exact terms throughout the analysis and report—do not drift into *component*, *service*, *unit*, *API*, or *boundary*:

- **Module:** Any unit with an interface and an implementation (function, class, package, or slice).
- **Interface:** Everything a caller or test must know to use the module (signature, invariants, ordering, error modes, config).
- **Implementation / Adapter:** What sits inside the module; call it an **adapter** when discussing what fills a seam.
- **Depth:** Leverage at the interface. **Deep** = small interface hiding lots of behavior; **shallow** = interface nearly as complex as the implementation.
- **Seam:** The location where a module's interface lives—where behavior can be altered or substituted without editing callers.
- **Leverage & Locality:** Leverage = more capability per unit of interface callers learn; Locality = change, bugs, and tests concentrate in one place.

**Guiding rules:**
- *Deletion test:* If deleting a module makes complexity vanish, it was a shallow pass-through; if complexity reappears across N callers, it earns its keep.
- *Interface is the test surface:* Callers and tests cross the same seam.
- *One adapter = hypothetical seam; two adapters = real seam.* Do not invent abstractions without real variation.
- *Testability:* Accept dependencies instead of constructing them inline; prefer returning results over hidden side effects.

## Process

### 1. Explore Hot Spots First (YAGNI)

Deepening pays off most where code actually changes:
- If the user named a subsystem or pain point, scope to that area.
- Otherwise, inspect recent `git log --oneline` history to find hot-spot files/areas and focus there first (widen only if changes are scattered).
- If the repo happens to have a `GLOSSARY.md` or `docs/adr/`, read relevant entries first so suggestions respect existing terminology and decisions.

Explore the scoped area (or dispatch one read-only research subagent for large repos) and look for:
- One concept requiring bounces across many small files.
- Shallow pass-through modules failing the deletion test.
- Pure helpers extracted solely for unit testing while real bugs hide in caller wiring (low locality).
- Tightly coupled modules leaking internals across seams.
- Hard-to-test code lacking a clean seam.

### 2. Present Candidates as a Visual HTML Report

Write a self-contained HTML report to the OS temp directory (`$env:TEMP` on Windows, `${TMPDIR:-/tmp}` on Unix) at `<tmpdir>/architecture-review-<timestamp>.html` so nothing dirties the repo. Open it for the user (or give the exact absolute path if headless).

Follow [HTML-REPORT.md](HTML-REPORT.md) for layout, Tailwind/Mermaid CDN scaffold, before/after diagrams, candidate cards (`Strong` / `Worth exploring` / `Speculative`), and a **Top recommendation** section. If a candidate contradicts an existing ADR (when present), mark it with a warning callout only if the friction genuinely warrants reopening.

Do **not** propose detailed interfaces yet. Ask: *"Which of these would you like to explore?"*

### 3. Grill Through the Chosen Candidate

Once the user picks a candidate, run a focused decision-tree interview (1–3 targeted questions per round, each with a recommended default) covering:
- Constraints, callers, and dependency categories
- Where the seam should sit and what stays hidden behind it
- Target interface shape (minimizing methods and parameters)
- Which existing tests survive vs. get replaced at the new seam

If the repo maintains `GLOSSARY.md` or `docs/adr/` (or the user asks to record a rejected candidate's rationale), offer to update those files inline. When ready to implement, hand off cleanly to `writing-plans` (or save a spec first via `brainstorming` if scope expanded).
