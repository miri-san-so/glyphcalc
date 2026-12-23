# GlyphCalc explainer

An interactive page that explains how GlyphCalc computes. A slider rewrites every section for a reader from age 5 to PhD level. The live demo is set in the real font, and the pipeline, rods, grid and abort sections use real shaping data.

- `index.html` is the page; `fonts/` holds copies of the shipped WOFF2 fonts.
- `build/` holds the generators:
  - `gen.py` and `part_*.py` shape the fonts with uharfbuzz and the budget-override HarfBuzz probes, producing the embedded data.
  - `template-*.html`/`.js` hold the page and all five levels of text.
  - `assemble.py` rebuilds `index.html`.
  - `verify*.py` are the Playwright checks.
- These scripts were first run from a scratch folder. Check the paths at the top of each script before re-running.
- After a font change, regenerate the data and copy the new fonts in, so the page shows what the font actually does.
