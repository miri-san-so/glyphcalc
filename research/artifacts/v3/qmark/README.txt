v3 `=?` prototype (research/artifacts/v3/qmark). Run from the repo root. Nothing under glyphcalc/ is modified.

Build (in-memory patches of glyphcalc/src, output under build/):
  python3 research/artifacts/v3/qmark/build_qmark_font.py --baseline --style both   # shipping font -> build/baseline
  python3 research/artifacts/v3/qmark/build_qmark_font.py --style both              # `=?` font      -> build/qmark
  python3 research/artifacts/v3/qmark/build_qmark_font.py --style Regular --addsub-digits 700 --output-dir research/artifacts/v3/qmark/build/qmark-w700   # CoreText growth-cap font

Measure (one CPU-heavy process at a time; each writes results/*.json):
  python3 research/artifacts/v3/qmark/qmark_normal.py --style Regular --exhaustive     # a. normal shaping, 262k lines (also --style Strict)
  python3 research/artifacts/v3/qmark/qmark_overlimit.py --style Regular               # a. which over-limit classes show =? vs bare =
  python3 research/artifacts/v3/qmark/qmark_abort.py --style Regular                   # b. forced-abort sweep (also --style Strict)
  python3 research/artifacts/v3/qmark/qmark_abort.py --style Regular --short           # b. short lines, every burner count 0..8191
  python3 research/artifacts/v3/qmark/qmark_abort.py --style Regular --packed          # b. packed multi-expression lines
  python3 research/artifacts/v3/qmark/qmark_versions.py --style Regular                # c. six HarfBuzz builds: 200 lines + packed family
  python3 research/artifacts/v3/qmark/qmark_burn.py --style Regular                    # c. forced nested-call exhaustion on 2.6.4 / 3.4.0
  python3 research/artifacts/v3/qmark/qmark_coretext.py --style Regular                # d. CoreText vs oracle and HarfBuzz
  python3 research/artifacts/v3/qmark/qmark_coretext.py --style Regular --cap-font research/artifacts/v3/qmark/build/qmark-w700/GlyphCalc-Regular.ttf --cap-display research/artifacts/v3/qmark/build/qmark-w700/GlyphCalc-Regular.display.json --report research/artifacts/v3/qmark/results/coretext-capfont-w700.json
  python3 research/artifacts/v3/qmark/qmark_measure.py                                 # e. sizes, sanitizer budget x 6 versions, timing

Render (f): hb-view on build/qmark/GlyphCalc-Regular.ttf (see results/qmark-render.png; the aborted line uses
build/render/burner.ttf from test_abort_safety.build_burner_font with features cv01..cv13).
