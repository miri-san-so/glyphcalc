# v4 RC full suite: runbook (combined font on `v4-rc`)

Worktree: `/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc` (branch `v4-rc`, read at `f053102`). Every command
below runs from `$RC/glyphcalc` unless it says otherwise. Labels: MEASURED (a log on this machine, source given), ESTIMATE
(argued from the nearest measurement).

```sh
RC=/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc
CHECK=/private/tmp/claude-501/s/017868631822/scratchpad/v4/check
LOGS=/private/tmp/claude-501/s/017868631822/scratchpad/v4/rc/suite      # mkdir -p $LOGS
OLD34=$CHECK/old34
export SOURCE_DATE_EPOCH=1798000000
T="/usr/bin/time -l"     # prefix: records wall time and "maximum resident set size" (bytes) in each log
```

Prerequisites:
- `v4-rc` contains `v4-div` `d0f63b8`: `coverage_serial.py` with `confirm_lines()`, which closes the 16 CONFIRM gaps.
- The HarfBuzz version binaries and abort probes are linked: `tests/hb_versions/build/bin/hbshape-*` and
  `tests/hb_versions/build/abort/bin/rt4probe-*`. Both are present on `v4-rc`; never commit them.
- Run the Safari step only while the user is at the machine. It opens and closes one Safari window.
- Every step writes `tests/reports/*.json`, except check4 and cut4, which write the `--report` path.

## 1. Steps

The table lists run_all.sh's steps in its order, then the extra RC steps. "Par." says whether the step can run beside
others. "Lane" names steps that must run one after the other, as `run_parallel.py`'s lanes do: Chrome, OTS, CoreText, and
invariants before hb-versions.

| # | Step | Command | Time | Peak RSS | Par. |
|---|---|---|---|---|---|
| 0 | Build (3 styles) | `$T python3 src/build_font.py > $LOGS/build.log 2>&1` | 50-60 s MEASURED (v4-div layout build 50 s; v4-rc with M + D labels: planner "seconds", ESTIMATE 60-90 s) | < 1 GB ESTIMATE | no: everything else reads its output |
| 1 | OTS x 3 WOFF2 | `for s in Regular Strict LCD; do python3 -m ots fonts/GlyphCalc-$s.woff2 build/ots-check.ttf \|\| break; done > $LOGS/ots.log 2>&1` | about 3 s ESTIMATE (run_parallel 1 s each) | < 200 MB | yes; lane OTS (one output file) |
| 2 | Structural invariants | `$T python3 tests/test_invariants.py --skip-sanitizer > $LOGS/invariants-fast.log 2>&1` | 10.5 s MEASURED (v4-div, 370 lookups) | about 1 GB ESTIMATE | yes, but before 13 (hb-versions reads its report) |
| 3 | Canary | `$T python3 tests/test_canary.py > $LOGS/canary.log 2>&1` | 41 s (v3.4 estimate in run_parallel), ESTIMATE 60-90 s on v4 | < 1 GB | yes; lane CoreText (shares build/ctbatch) |
| 4R / 4S | HarfBuzz exhaustive | `$T python3 tests/test_harfbuzz.py --style Regular --exhaustive > $LOGS/harfbuzz-Regular.log 2>&1` (and `--style Strict`) | 191 s / 225 s MEASURED single process (v4-div); v4-mul similar; ESTIMATE 4-5 min each on v4-rc | < 600 MB per process ESTIMATE | yes; `GLYPHCALC_JOBS=2` shards it |
| 5R / 5S | CoreText (growth <= 64x) | `$T python3 tests/test_coretext.py --style Regular > $LOGS/coretext-Regular.log 2>&1` (and Strict) | 20 s / 14 s MEASURED (v4-mul) | < 500 MB | yes; lane CoreText |
| 6R / 6S | Forced-abort safety | `$T python3 tests/test_abort_safety.py --style Regular --jobs 2 > $LOGS/abort-Regular.log 2>&1` (and Strict) | 454 s / 426 s MEASURED with `--jobs 2` (v4-mul); ESTIMATE 8-12 min each on v4-rc (serial division lines are longer) | 2 x 500 MB ESTIMATE | yes (2 workers each) |
| 7 | Abort negative control | `$T python3 tests/test_abort_safety.py --control > $LOGS/abort-control.log 2>&1` | under 1 min ESTIMATE (v1 font) | < 500 MB | yes |
| 8 | Outline decoder | `$T python3 tests/test_outline_decoder.py > $LOGS/outline.log 2>&1` | 210 s (v3.4 estimate), ESTIMATE 4-6 min | < 1 GB | yes (sharded) |
| 9R / 9S | Coverage, one process per style | `$T python3 tests/test_coverage.py --style Regular --jobs 2 > $LOGS/coverage-Regular.log 2>&1` (and Strict) | v4-mul: 85.6 min (`--jobs 1`) and 82.3 min (`--jobs 2`) MEASURED; v4-div serial: 38.9 min Regular `--jobs 1` MEASURED. ESTIMATE on v4-rc: 70-120 min per style. **Critical path.** | ESTIMATE 2-3 GB per process. Unmeasured. The serial model's transducer and the defined-mapping sets dominate. `seal_family` is capped at K = 3, which fixed the earlier OOM. | yes: start both first, as separate processes |
| 10 | Sanitizer budget Regular | `$T python3 tests/measure_sanitizer_budget.py > $LOGS/sanitizer-Regular.log 2>&1` | 126 s MEASURED (v4-div, 9 aliases); ESTIMATE 3-4 min on v4-rc | about 5 GB on 400+ lookups (lead's figure) | **heavy: one at a time with 11 and 2b** |
| 11 | Sanitizer budget Strict | `$T python3 tests/measure_sanitizer_budget.py --font fonts/GlyphCalc-Strict.ttf --report tests/reports/sanitizer_budget-Strict.json > $LOGS/sanitizer-Strict.log 2>&1` | as 10 | as 10 | heavy |
| 2b | Full invariants (sanitizer included) | `$T python3 tests/test_invariants.py > $LOGS/invariants-full.log 2>&1` | 269 s MEASURED (v4-div; it runs check 9's budget on 3 styles); ESTIMATE 5-7 min on v4-rc | about 5 GB | heavy |
| 12 | Browsers + Safari + demo screenshots | `$T python3 tests/browser/run_browsers.py > $LOGS/browsers.log 2>&1` (`--no-safari` when the user is away; Safari later alone) | 50 s (v3.4 estimate), ESTIMATE 1-3 min | 1.5 GB (run_parallel estimate) | lane Chrome |
| 12s | Safari, if 12 ran `--no-safari` | `run_browsers.py` has no Safari-only flag (only `--no-safari`, `--no-demo`): re-run `$T python3 tests/browser/run_browsers.py --no-demo > $LOGS/browsers-safari.log 2>&1` with the user present | ESTIMATE 1-2 min | 1.5 GB | needs the user; lane Chrome |
| 13 | HarfBuzz version matrix | `$T python3 tests/test_hb_versions.py > $LOGS/hb-versions.log 2>&1` | 233 s MEASURED (v4-mul); ESTIMATE 4-6 min | < 1 GB | yes, after 2 |
| 14 | Abort sweep on real engines (D50) | `$T python3 tests/test_abort_engines.py --jobs 4 > $LOGS/abort-engines.log 2>&1` | 300 s with 6 jobs (v3.4 estimate); ESTIMATE 6-10 min with 4 jobs on v4-rc | 4 x 300 MB ESTIMATE | yes |
| 15 | Abort sweep negative control | `$T python3 tests/test_abort_engines.py --control > $LOGS/abort-engines-control.log 2>&1` | ESTIMATE 1-2 min | < 1 GB | yes |
| 16 | PDF text layer | `$T python3 tests/test_pdf_text.py > $LOGS/pdf-text.log 2>&1` | 40 s (v3.4 estimate), ESTIMATE 1 min | 1.5 GB | lane Chrome |
| 17 | Chrome live typing | `$T python3 tests/browser/live_typing.py > $LOGS/live-typing.log 2>&1` | 85 s (v3.4 estimate) | 1.5 GB | lane Chrome |
| 18 | test_glyph_blocks (layout partition, same output, prose walks) | `$T python3 tests/test_glyph_blocks.py --natural-dir $LOGS/natural --baseline-dir /private/tmp/claude-501/s/017868631822/scratchpad/v4/layout/v34-base > $LOGS/glyph-blocks.log 2>&1`; first `python3 src/build_font.py --glyph-layout natural --output-dir $LOGS/natural` (about 50 s) | 90 s MEASURED (v4-div) | < 1 GB | yes |
| 19 | check4 equal output (all 4 modes, both styles) | `cd $CHECK && GLYPHCALC_REPO=$RC $T python3 check4.py --old $OLD34 --new $RC/glyphcalc/fonts --mode div-equal --styles Regular --jobs 3 --report $LOGS/check4-div-equal-Regular.json > $LOGS/check4-div-equal-Regular.log 2>&1`; the same for Strict, then `--mode mul-equal,regression` (both styles in one run), then `--mode div-long` (both styles) | div-equal 767-1,015 s per style MEASURED (v4-div, 3 workers); mul-equal + regression, both styles: 775 s MEASURED (v4-mul, 3 workers); div-long 18-33 s per style MEASURED. Total about 45-55 min. | 3 x 400 MB + parent ESTIMATE | yes; at most 3 workers (check4's own limit) |
| 20 | cut4 on 5 engines | `cd $CHECK && GLYPHCALC_REPO=$RC $T python3 cut4.py --font $RC/glyphcalc/fonts --styles Regular --jobs 3 --report $LOGS/cut4-Regular.json > $LOGS/cut4-Regular.log 2>&1` (then Strict) | 209 s / 257 s MEASURED (v4-div); v4-mul both styles 854 s MEASURED. ESTIMATE 8-15 min each on v4-rc | 3 x 400 MB ESTIMATE | yes |

Notes:
- **GLYPHCALC_REPO:** check4 and cut4 must run with `GLYPHCALC_REPO=$RC`. Otherwise they import the main repo's v3.4 testlib, and
  the v4 glyph names do not decode (every line comes out "wrong").
- **Equal output and cuts:** run_all.sh has no check4 or cut4 step; they are the extra RC steps 19 and 20.
- **Peak RSS:** the `/usr/bin/time -l` prefix records each step's real peak (`maximum resident set size`, in bytes) in its log. After
  the run, copy those figures into this table and replace the ESTIMATEs.

## 2. Schedule for this machine

The machine has 10 CPUs and 16 GB, and other agents are running (free memory was 40-120 MB at times today). Budget for the suite:
- **CPUs:** at most 8 busy processes.
- **Memory:** at most about 9 GB. Check `vm_stat` before each wave.
- **Heavy steps:** at most one heavy step at a time (10, 11, 2b).
- **Critical path:** coverage, ESTIMATE 70-120 min per style. Everything else fits beside it, so the target wall time is the
  coverage time plus the build and about 10 min.

| Wave | Start when | Steps (processes) | Approx. memory |
|---|---|---|---|
| A | t = 0 | 0 build (alone, about 1 min) | < 1 GB |
| B | build done | 9R coverage Regular `--jobs 2` (3 processes); 9S coverage Strict `--jobs 2` (3) | 4-6 GB |
| C | with B | lane 1: 1 OTS, then 2 invariants-fast, then 3 canary, then 5R, 5S CoreText, then 13 hb-versions (1 process each, about 8 min) | < 1 GB |
| D | with B, after C's first 30 s | 19 check4 div-equal Regular (3 workers + parent) | 1.6 GB |
| | | **CPU now about 8 busy; nothing else starts until D or C ends** | |
| E | lane 1 done (about t+9 min) | 4R HarfBuzz exhaustive (1 process), then 4S, then 8 outline decoder | < 1 GB |
| F | check4 div-equal Regular done (about t+15) | check4 div-equal Strict; then mul-equal + regression (both styles); then div-long | 1.6 GB |
| G | E done (about t+20) | 6R abort safety `--jobs 2`; then 6S; then 7 control | 1 GB |
| H | F done (about t+50) | 20 cut4 Regular `--jobs 3`, then Strict | 1.6 GB |
| I | G done (about t+40) | 14 abort engines `--jobs 4`, then 15 control (CPU: B 6 + I 4 = 10, so hold H until I ends if both are ready) | 1.2 GB |
| J | H and I done (about t+70) | heavy, one at a time: 2b full invariants, then 10 sanitizer Regular, then 11 sanitizer Strict (about 15 min) | 5 GB (with B: 9-11 GB, so only when `vm_stat` shows 6 GB or more free) |
| K | J done (about t+85) | 18 natural build + test_glyph_blocks; then the Chrome lane: 16 PDF, 17 live typing, 12 browsers (with Safari if the user is there) | 1.5 GB |
| end | B done (ESTIMATE t+75..125 min) | collect logs and RSS; Safari (12s) if 12 ran `--no-safari` | |

Rules while it runs:
- **Order:** start coverage first. It is the only step longer than about 15 min.
- **When a wave cannot start:** if free memory drops below 1 GB, start nothing new. Wait for a running step to finish, and never kill a
  coverage run to make room. If memory gets that low during wave J, run J only after coverage ends. That adds about 15 min to the
  wall time and makes the run safe.
- **Stopping:** stop only your own PIDs (`ps -o pid,etime,command`), never by pattern.
- **Expected wall time:** about 1 h 25 min to 2 h 15 min (ESTIMATE). Without the coverage it would be about 85 min, so coverage sets
  the end. For a shorter wall time, give each coverage process `--jobs 3` if CPUs are free after wave I. The measured gain from
  `--jobs 2` was small on v4-mul (82 against 86 min), so expect little.

## 3. Pass criteria (what to check in each log)

| Step | Pass |
|---|---|
| OTS | no error |
| invariants | `PASS: n/n` (fast and full) |
| canary | exit 0 |
| harfbuzz | `TOTAL <style>: x/x passed, 0 aborts` |
| CoreText | exit 0, growth <= 64x (HarfBuzz peak included) |
| abort safety | exit 0; the control must report UNSAFE |
| outline | exit 0 |
| coverage | exit 0: 0 wrong, 0 aborted, reachability failures 0 (observed U unreachable == defined) |
| sanitizer | `extra_full_aliases_until_gsub_dropped >= 8` |
| browsers / PDF / live typing | exit 0 |
| hb-versions | exit 0 |
| abort engines | exit 0; the control shows WRONG on >= 15.2 |
| glyph_blocks | all PASS (check 5 prose walks) |
| check4 | `verdict PASS` in every mode; div-long `alt(judgement) 0`, wrong 0 |
| cut4 | `WRONG 0, MISLEADING 0, FALSE_MARK 0, pending<15.2 0 => PASS` |
