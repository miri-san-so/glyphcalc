# GlyphCalc explainer

An interactive page that explains how GlyphCalc computes. A slider rewrites every section for a reader from age 5 to PhD level. The live demo is set in the real font, and the pipeline, rods, tiers, grid, long-division, `=?` and abort sections use real shaping data.

- `index.html` is the page; `fonts/` holds copies of the shipped WOFF2 fonts.
- `build/` holds the generators:
  - `copy_fonts.py [FONT_ROOT]` copies `GlyphCalc-{Regular,Strict}.woff2` into `fonts/` (stdlib only; default source `glyphcalc/fonts` of this checkout, or `EXPLAINER_FONT_ROOT`). This is the single font-refresh step.
  - `gen.py` and `part_*.py` shape the fonts with uharfbuzz and the budget-override HarfBuzz probes, producing the embedded data. `gen.py` refuses to run if `fonts/` differs from the built WOFF2, so the page always shows what the font actually does.
  - `part_tiers.py` compares the v2.1 font (taken from the `v2.1` git tag) with the current one: glyph counts, probe ops and median shaping time.
  - `proof_figs.py` reads the proof cards, the abort-engine chart, the `=?` state counts and coverage from `glyphcalc/tests/reports/*.json`.
  - `grid_extra.py` writes the multiplication grid streams and the long-division tables (decoded from the KDIV phase blocks).
  - `embed.py` packs the data; pipeline stages are stored as indices into a glyph-name table, and a stage equal to the one before (a no-op lookup) is stored as 0.
  - `template-*.html`/`.js` hold the page and all five levels of text. `{{NAME}}` placeholders (lookup counts, glyph count, font version, test totals) are filled by `assemble.py` from the font facts and reports; an unknown name stops the build.
  - `assemble.py` rebuilds `index.html`.
  - `verify*.py` are the Playwright checks.
- Generated files (truncated fonts, `data.json`, `grid_streams.json`, `division_tables.json`, `explainer-data.json`) go to `EXPLAINER_WORK` (default: `glyphcalc-explainer` under `GLYPHCALC_SCRATCH` or the system temp folder, see `common.py`; it is kept between runs). A truncated font is rebuilt whenever it is older than the source font.
- `EXPLAINER_PROBE_DIR` points at the budget-override HarfBuzz probe binaries (default `glyphcalc/tests/hb_versions/build/abort/bin`; a fresh worktree has none, so point it at a checkout that built them).
- `EXPLAINER_FONT_ROOT` (optional) points `common.py` and `copy_fonts.py` at a folder holding `fonts/` and `build/`, for example a snapshot exported with `git show HEAD:...`. Use it when a build may rewrite `glyphcalc/fonts` in place during the run.
- After a font change, run `copy_fonts.py`, `gen.py`, `grid_extra.py`, `embed.py` and `assemble.py`, in that order, with a Python that has uharfbuzz and fontTools. Re-running the test suite first refreshes the report figures.
- `measure_idle.py [seconds]` records idle CPU through CDP `Performance.getMetrics`, for the page alone and inside an auto-height host iframe, at each level. It also counts animation frames, timers and layouts.
- The page runs nothing while idle. The pipeline and rods animations start only on a click and stop when their section scrolls out of view or the tab is hidden. GlyphCalc containers are rewritten only when their HTML changes.
- Run `verify.py` and `verify2.py` against a local server on port 8765 (`python3 -m http.server 8765 --bind 127.0.0.1` in this folder). They need Playwright and Chrome; `EXPLAINER_SHOTS` sets where the screenshots go.
- v3.4 refresh: the page is built on the v3.4 fonts (Version 3.400): the multiplication grid is the row ripple (D65, `research/mul-ripple.md`), with four MUL_* lookups (no MUL_CARRY, no `xc` glyphs), 3,970 glyphs, 165 lookups, 2,001 subtables. The test figures and the proof cards still come from the committed v3.3 reports until the v3.4 run is committed. `gen.py` compares `fonts/` with `woff2_bytes` in `glyphcalc/build/*.stats.json`; if the stats file is older than the shipped WOFF2, build from a snapshot with the stats refreshed (`EXPLAINER_FONT_ROOT`).
- The page currently reflects the v3.0 release-candidate fonts (branch `v3-rc`, Version 3.000):
  - tiered rods: a 29-rod short frame, extended to 169 rods only for numbers over 20 digits (D56)
  - the `=?` mark on a recognised expression without its result, and REVEAL_EQ (D57)
  - two-digit divisors through the long-division grid: an exact decimal with a bar, or 8 digits and `…`; `ss02` gives the remainder form (D58)
  - the keycap and VS16 fix (RT6) and the RT7 F1 inert glyph for hidden default-ignorables
  - + / − proven relative to a validated HarfBuzz 15.0 model (D59; `research/v3-proof.md`)
- The test figures come from the final v3.0 RC run on `v3-rc` (bb803a0): `SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --parallel` with real Safari, ALL GREEN, 0 SKIPPED. The proof figures are from `research/v3-proof.md` §15 (n = 8 on the final Regular) and §14 (n = 3).
