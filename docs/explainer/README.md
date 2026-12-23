# GlyphCalc explainer

An interactive page that explains how GlyphCalc computes. A slider rewrites every section for a reader from age 5 to PhD level. The live demo is set in the real font, and the pipeline, rods, grid and abort sections use real shaping data.

- `index.html` is the page; `fonts/` holds copies of the shipped WOFF2 fonts.
- `build/` holds the generators:
  - `gen.py` and `part_*.py` shape the fonts with uharfbuzz and the budget-override HarfBuzz probes, producing the embedded data.
  - `template-*.html`/`.js` hold the page and all five levels of text.
  - `assemble.py` rebuilds `index.html`.
  - `verify*.py` are the Playwright checks.
- Generated files (truncated fonts, `data.json`, `grid_streams.json`, `explainer-data.json`) go to `WORK` in `common.py`, a scratch folder outside the repo. Set it, and the same path in `assemble.py`, before re-running. A truncated font is rebuilt whenever it is older than the source font.
- `EXPLAINER_FONT_ROOT` (optional) points `common.py` at a folder holding `fonts/` and `build/`, for example a snapshot exported with `git show HEAD:...`. Use it when a build may rewrite `glyphcalc/fonts` in place during the run.
- After a font change, run `gen.py`, `grid_extra.py`, `embed.py` and `assemble.py`, in that order, with a Python that has uharfbuzz and fontTools. Then copy the new WOFF2 files into `fonts/`, so the page shows what the font actually does.
- `measure_idle.py [seconds]` records idle CPU through CDP `Performance.getMetrics`, for the page alone and inside an auto-height host iframe, at each level. It also counts animation frames, timers and layouts.
- The page runs nothing while idle. The pipeline and rods animations start only on a click and stop when their section scrolls out of view or the tab is hidden. GlyphCalc containers are rewritten only when their HTML changes.
- Run `verify.py` and `verify2.py` against a local server on port 8765. They need Playwright and Chrome, and `EXPLAINER_SHOTS` sets where the screenshots go.
- The page currently reflects the v2.1 release fonts (Version 2.100, D55, D55a):
  - division gives exact decimals with a bar over the repeating digits; the hero and the "Dividing, with a bar" section can switch on `ss02` for the remainder form
  - signed chains start after a space or a word (D54)
  - the pending block is drawn crossed (D54)
- The proof figures come from the v2.1 verification run: the orchestrator ran on main (da28fda), with run_all including real Safari, and it was ALL GREEN.
