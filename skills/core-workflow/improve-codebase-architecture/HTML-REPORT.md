# HTML Report Format

Render the architectural review as a single self-contained HTML file in the OS temp directory. Load Tailwind and Mermaid from CDNs. Use Mermaid for graph-shaped dependency/call flows, and hand-built HTML/inline SVG for editorial visuals (mass diagrams, cross-sections, collapsed boxes). Mix diagram styles so cards stay readable.

## Scaffold

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Architecture review for {{repo name}}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script type="module">
      import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
      mermaid.initialize({ startOnLoad: true, theme: "neutral", securityLevel: "strict" });
    </script>
    <style>
      .seam { stroke-dasharray: 4 4; }
      .leak { stroke: #dc2626; }
      .deep { background: linear-gradient(135deg, #0f172a, #1e293b); }
    </style>
  </head>
  <body class="bg-stone-50 text-slate-900 font-sans">
    <main class="max-w-5xl mx-auto px-6 py-12 space-y-12">
      <header>...</header>
      <section id="candidates" class="space-y-10">...</section>
      <section id="top-recommendation">...</section>
    </main>
  </body>
</html>
```

## Header

Include repo name, date, and a compact legend: solid box = module, dashed line = seam, red arrow = leakage, thick dark box = deep module. Skip intro paragraphs—go straight to candidates.

## Candidate Card

Let diagrams carry the weight. Keep prose sparse and stick strictly to the Architecture Vocabulary in `SKILL.md` (`module`, `interface`, `implementation`, `depth`, `deep`, `shallow`, `seam`, `adapter`, `leverage`, `locality`).

Each candidate is one `<article>`:
- **Title:** Short name for the deepening (e.g., *"Collapse the Order intake pipeline"*).
- **Badge row:** Recommendation strength (`Strong` = emerald, `Worth exploring` = amber, `Speculative` = slate) + dependency category (`in-process`, `local-substitutable`, `ports & adapters`, `mock`).
- **Files:** Monospaced list (`font-mono text-sm`).
- **Before / After diagram:** Two columns side by side (~320px tall).
- **Problem:** One sentence on what hurts.
- **Solution:** One sentence on what changes.
- **Wins:** Concise bullets (≤6 words each) framed in vocabulary terms (e.g., *"Locality: bugs concentrate in one module"*, *"Leverage: one interface for N callers"*).
- **ADR callout (optional):** One amber-tinted line only when genuinely contradicting a repo ADR.

## Diagram Patterns

- **Mermaid graph:** Use `flowchart LR` / `sequenceDiagram` inside a clean white card; style leakage edges red (`stroke:#dc2626`).
- **Boxes & arrows:** HTML `<div>` modules with inline SVG arrows to emphasize one thick-bordered deep module with faded internals.
- **Cross-section:** Stacked horizontal bands showing 5–6 thin pass-through layers collapsing into 1 consolidated module.
- **Mass diagram:** Two rectangles per module comparing interface height vs. implementation height (tall interface = shallow; short interface + tall implementation = deep).

## Top Recommendation Section

One larger card at the bottom: candidate name, one sentence on why to tackle it first, and an anchor link to its card.
