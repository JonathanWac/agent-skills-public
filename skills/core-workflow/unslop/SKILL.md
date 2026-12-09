---
name: unslop
description: Use only when explicitly invoked via /unslop to cut AI writing tells from prose, docs, PR descriptions, or messages while preserving meaning and tone.
disable-model-invocation: true
---

# Unslop

Rewrite the target text to remove AI writing tells while preserving exact meaning and intended tone.

## Patterns to Strip

- Trailing `-ing` clauses that add no fact (`"highlighting..."`, `"ensuring..."`).
- Vague attributions (`"experts believe"`, `"many developers"`): name the source or delete.
- AI filler vocabulary: *additionally, crucial, delve, enhance, foster, landscape, pivotal, showcase, testament, underscore, vibrant, utilize, leverage* (use plain verbs like *use*, *is*, *has*).
- Inflated verb substitutes (`"serves as"`, `"stands as"`, `"boasts"`, `"features"` → `"is"` / `"has"`).
- Formulaic contrasts (`"not just X, but Y"`), forced rules-of-three, and false ranges (`"from X to Y"` when not on a real scale).
- Overused em/en dashes and mid-sentence connector colons (use a period or comma; reserve colons for lists/examples).
- Decorative emojis, smart quotes, chatbot openers/closers (`"Great question!"`, `"I hope this helps!"`, `"Let me know if..."`), and generic wrap-up paragraphs.
- Redundant bold labels (`"**Performance:** Performance improved..."`) and bolding every proper noun or acronym.
- Abstract metaphor nouns (*substrate, wedge, vector, nexus, primitive, paradigm, ratchet, north star, flywheel*) where a concrete word works.
- Filler phrases (`"in order to"` → `"to"`, delete `"it is important to note that"`), stacked hedges (at most one `"may"`), passive voice without reason, and weak adverbs where a specific number or stronger verb fits.

## Quality Check

- One name per concept, repeated consistently.
- One clear idea per sentence; active voice by default.
- Concrete mechanisms and numbers over vague feelings—cut sentences that could appear unchanged in any other project's docs.
