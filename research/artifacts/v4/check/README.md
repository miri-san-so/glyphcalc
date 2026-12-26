# v4.0 checkers

Independent checks of the v4.0 fonts against v3.4 and against a Python oracle of the long-division display.
Spec and decisions: `long-div-spec.md`, `decisions.md`. Labels in every report: MEASURED (run) or ESTIMATE (argued).

| file | what |
|---|---|
| `check4.py` | visible-output comparison: `mul-equal`, `div-equal`, `div-long`, `regression` |
| `cut4.py` | forced budget cuts on HarfBuzz 2.6.4 .. 15.2.0, no lookup names needed |
| `long_div_oracle.py` | the decided display of A / B for a 4..20-digit divisor (pure Python) |
| `lib4.py`, `repo_location.py` | shared code; the repository is found from the file location, `$GLYPHCALC_REPO` or the current git checkout |

Requirements: `uharfbuzz`, `fontTools`, the repository's `glyphcalc/tests` (testlib) and `research/artifacts/v3.4/check/check_lib.py`.
cut4 also needs the abort probes `glyphcalc/tests/hb_versions/build/abort/bin/rt4probe-<version>` (see `tests/hb_versions/build_abort_probes.sh`).
At most 3 worker processes (`--jobs`; use 2 on a shared machine). Nothing is written into the repository; temporary files go to the
system temp directory.

Fonts (`--old`, `--new`, `--font`): a directory with `GlyphCalc-<style>.ttf` (also found under `fonts/`, `build/`), one TTF, or
`git:v3.4` (the tag's fonts and maps are extracted with `git show` into a temp directory). The `.display.json` and `.glyphids.json`
are looked for beside the font, in `build/` and `../build/`.

```
python3 check4.py --old git:v3.4 --new glyphcalc/fonts --jobs 2                 # all modes, both styles
python3 check4.py --old git:v3.4 --new glyphcalc/fonts --mode div-long --styles Regular
python3 cut4.py --font glyphcalc/fonts --jobs 2 --report /tmp/cut4.json
python3 long_div_oracle.py "1/12345="                                            # what the oracle expects
```

Pass: check4 prints PASS (0 differ and 0 wrong in `mul-equal` / `div-equal`; `regression`: 0 differ; `div-long`: 0 wrong, 0 none,
0 outline mismatch). cut4 prints PASS (0 WRONG, 0 MISLEADING, 0 FALSE_MARK, no pending block before HarfBuzz 15.2).

Self-tests on v3.4 (`--old git:v3.4 --new git:v3.4`): `--mode mul-equal,div-equal` equal; `--mode div-long --expect-none` PASS (v3.4 shows
nothing for long divisors); `--mode div-long --fake exact|round|dropcut|nothing` tests the oracle with fabricated outputs; negative
controls `--doctor swap38|dropcut|droplast|dupdigit` (check4) and `--doctor swap38|droplast` (cut4) must FAIL.

Run times (MEASURED, shared machine, 3 workers): old against old, Regular, full A x B 0..999 for x and /: 4.2M lines in 866 s
(old = new shapes once); old against new about 1.2 ms per line, so both styles in full is about 1 hour (ESTIMATE).
cut4 on v3.4 Regular, 5 engines, plain and ss02, default settings: 145,092 cuts in 158 s.
