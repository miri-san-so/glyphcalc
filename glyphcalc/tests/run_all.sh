#!/bin/sh
# Build the three GlyphCalc fonts and run every test. Stops at the first failing step and prints
# that step's full output.
#   sh tests/run_all.sh              everything (opens and closes one Safari window; ~6 minutes)
#   sh tests/run_all.sh --no-safari  skip Safari (WebKit is still covered by WKWebView)
#   sh tests/run_all.sh --parallel [--jobs=N] ...
#                                    build first, then run the independent steps concurrently (tests/run_parallel.py:
#                                    N worker slots in all, default CPU count - 2; the big per-line loops are sharded
#                                    over GLYPHCALC_JOBS workers); same checks, same reports, output printed in the
#                                    original order at the end, stops at the first failing step
#   sh tests/run_all.sh --quick ...  ITERATION ONLY, NOT A RELEASE CHECK: every 10th exhaustive HarfBuzz line, no
#                                    HarfBuzz version matrix (combine with --parallel)
#   sh tests/run_all.sh --skip-coverage ...
#                                    leave out tests/test_coverage.py (about 80 minutes a style since v3.3) because it
#                                    is run separately, one process per style (--style Regular / --style Strict);
#                                    prints a SKIPPED banner, so the log says where coverage was checked instead
#   sh tests/run_all.sh --tiers-dir DIR ...
#                                    a variant build (research/v3-tiers-v2.md): builds GlyphCalcTiers-{Regular,
#                                    Strict,LCD} into DIR and runs every step on them; W1 is
#                                    $GLYPHCALC_TIER1_DIGITS, default 20 as shipped (0: v2's single frame)
#                                    (GLYPHCALC_TIERS_DIR: constants.font_paths names them, the browser servers
#                                    serve them at the shipped fonts' URLs); reports go to DIR/reports unless
#                                    GLYPHCALC_REPORTS_DIR is set. fonts/, build/ and tests/reports/ are untouched.
#                                    Combines with --parallel and --quick.
# Other arguments go to tests/browser/run_browsers.py.
set -e
TIERS_DIR=""
for argument do
  shift
  if [ "$TIERS_DIR" = "-" ]; then
    mkdir -p "$argument"
    TIERS_DIR=$(cd "$argument" && pwd)
    continue
  fi
  case $argument in
    --tiers-dir) TIERS_DIR="-" ;;
    --tiers-dir=*) mkdir -p "${argument#--tiers-dir=}"; TIERS_DIR=$(cd "${argument#--tiers-dir=}" && pwd) ;;
    *) set -- "$@" "$argument" ;;
  esac
done
if [ "$TIERS_DIR" = "-" ]; then
  echo "usage: sh tests/run_all.sh --tiers-dir DIR [--parallel] [--no-safari] ..."
  exit 2
fi
cd "$(dirname "$0")/.."
mkdir -p build
STEP_LOG=build/run_all-step.log
STYLES="Regular Strict"
FONT_STEM=fonts/GlyphCalc
OTS_OUTPUT=build/ots-check.ttf
STRICT_BUDGET_REPORT=tests/reports/sanitizer_budget-Strict.json
TIER1_DIGITS=${GLYPHCALC_TIER1_DIGITS:-20}
if [ -n "$TIERS_DIR" ]; then
  GLYPHCALC_REPORTS_DIR=${GLYPHCALC_REPORTS_DIR:-$TIERS_DIR/reports}
  export GLYPHCALC_REPORTS_DIR
  mkdir -p "$GLYPHCALC_REPORTS_DIR"
  STEP_LOG=$TIERS_DIR/run_all-step.log
  FONT_STEM=$TIERS_DIR/GlyphCalcTiers
  OTS_OUTPUT=$TIERS_DIR/ots-check.ttf
  STRICT_BUDGET_REPORT=$GLYPHCALC_REPORTS_DIR/sanitizer_budget-Strict.json
fi
PARALLEL=0
QUICK=0
SKIP_COVERAGE=0
QUICK_SAMPLE_EVERY=10
HARFBUZZ_SAMPLE_ARGS=""
JOB_SLOTS=""
QUEUE=""
for argument do
  shift
  case $argument in
    --parallel) PARALLEL=1 ;;
    --quick) QUICK=1; HARFBUZZ_SAMPLE_ARGS="--sample-every $QUICK_SAMPLE_EVERY" ;;
    --jobs=*) JOB_SLOTS=${argument#--jobs=} ;;
    --skip-coverage) SKIP_COVERAGE=1 ;;
    *) set -- "$@" "$argument" ;;
  esac
done
QUICK_BANNER="!!!!!! QUICK MODE: every ${QUICK_SAMPLE_EVERY}th exhaustive line, no HarfBuzz version matrix - NOT A RELEASE CHECK !!!!!!"
[ "$QUICK" = 1 ] && echo "$QUICK_BANNER"

# step TITLE LINES COMMAND...: run COMMAND, stop with its full log if it fails, else show its last LINES lines.
# Under --parallel (after the build) the step is only queued for tests/run_parallel.py.
step() {
  title=$1; lines=$2; shift 2
  if [ -n "$QUEUE" ]; then
    printf '%s\0' "$title" "$lines" "$#" "$@" >> "$QUEUE"
    return 0
  fi
  echo "== $title"
  step_started=$(date +%s)
  if ! "$@" > "$STEP_LOG" 2>&1; then
    cat "$STEP_LOG"
    echo "FAILED: $title"
    exit 1
  fi
  tail -n "$lines" "$STEP_LOG"
  echo "-- step seconds: $(( $(date +%s) - step_started ))"
}

# note TEXT: print TEXT, or under --parallel queue it to be printed in its place among the steps.
note() {
  if [ -n "$QUEUE" ]; then
    printf '%s\0' "$1" "-" "0" >> "$QUEUE"
  else
    echo "$1"
  fi
}

if [ -n "$TIERS_DIR" ]; then
  step "build tiers W1=$TIER1_DIGITS (Regular loose, Strict, LCD) into $TIERS_DIR" 3 \
    python3 src/build_font.py --tier1-digits "$TIER1_DIGITS" --variant-name Tiers --output-dir "$TIERS_DIR"
  GLYPHCALC_TIERS_DIR=$TIERS_DIR
  export GLYPHCALC_TIERS_DIR
else
  step "build (Regular loose, Strict, LCD)" 3 python3 src/build_font.py
fi
if [ "$PARALLEL" = 1 ]; then
  RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/glyphcalc-run_all.XXXXXX")
  QUEUE="$RUN_DIR/steps"
  : > "$QUEUE"
fi
for font in "$FONT_STEM-Regular.woff2" "$FONT_STEM-Strict.woff2" "$FONT_STEM-LCD.woff2"; do
  step "OTS sanitizer $font" 1 python3 -m ots "$font" "$OTS_OUTPUT"
done
# Fast structural check of the `docs/invariants.md` invariants (feature registration, lookup order, GDEF,
# zero advances, wildcard ID ranges, ...). The sanitizer budget steps below cover check 9 for the
# shipped fonts, so it is skipped here; LCD's GSUB is byte-identical to Regular's (check 8).
step "structural invariants (features, lookup order, tables, advances, ID ranges, GDEF, RTL scripts, LCD == Regular)" 1 \
  python3 tests/test_invariants.py --skip-sanitizer
step "canary (HarfBuzz, WOFF2, hb-shape, OTS, outline, pyftsubset, hb-subset, CoreText)" 1 python3 tests/test_canary.py
for style in $STYLES; do
  step "HarfBuzz $style (exhaustive)" 1 python3 tests/test_harfbuzz.py --style "$style" --exhaustive $HARFBUZZ_SAMPLE_ARGS
  step "CoreText $style" 1 python3 tests/test_coretext.py --style "$style"
  step "forced-abort safety $style" 1 python3 tests/test_abort_safety.py --style "$style"
done
step "forced-abort negative control (pre-rework v1 font must be UNSAFE)" 1 python3 tests/test_abort_safety.py --control
step "independent outline decoder (full fonts, subsets, letter shapes)" 9 python3 tests/test_outline_decoder.py
if [ "$SKIP_COVERAGE" = 1 ]; then
  note "!!!!!! SKIPPED: --skip-coverage (tests/test_coverage.py run separately, one process per style) !!!!!!"
else
  step "lookup / rule coverage and (|A|,|B|) length pairs" 12 python3 tests/test_coverage.py
fi
step "sanitizer budget Regular" 16 python3 tests/measure_sanitizer_budget.py
step "sanitizer budget Strict" 16 python3 tests/measure_sanitizer_budget.py --font "$FONT_STEM-Strict.ttf" \
  --report "$STRICT_BUDGET_REPORT"
step "browsers (Chrome, Firefox, WebKit, Safari) and demo screenshots" 5 python3 tests/browser/run_browsers.py "$@"
step "PDF text layer (Chrome, WebKit, Firefox print to PDF)" 8 python3 tests/test_pdf_text.py
step "Chrome live typing (CDP) with GLUE-less negative control" 1 python3 tests/browser/live_typing.py
if [ "$QUICK" = 1 ]; then
  note "== HarfBuzz version matrix"
  note "!!!!!! SKIPPED: --quick (NOT A RELEASE CHECK) !!!!!!"
elif [ -x tests/hb_versions/build/bin/hbshape-2.6.4 ]; then
  step "HarfBuzz version matrix (2.6.4 ... 15.2.0: sanitizer budget, correctness, packed lines, Arabic)" 4 python3 tests/test_hb_versions.py
else
  note "== HarfBuzz version matrix"
  note "!!!!!! SKIPPED: tests/hb_versions/build/bin/hbshape-* not built (run tests/hb_versions/build_harfbuzz.sh) !!!!!!"
fi
# D50 (RT4-B F1): the abort sweep at every op of SEAL and REVEAL on the real engines, whose abort semantics
# differ (<= 11.x refuses nested calls, 12-15.1 finish Type 8 passes, >= 15.2 stop every pass). The probes are
# built by tests/hb_versions/build_abort_probes.sh (after build_harfbuzz.sh has downloaded the tarballs).
# ls exits non-zero if ANY listed path is missing, so count matches instead (the probes may live in only one
# of the three places).
if [ "$(ls tests/hb_versions/build/abort/bin/rt4probe-* ../research/artifacts/rt4/build/bin/rt4probe-* \
    ${GLYPHCALC_ABORT_PROBES_DIR:+"$GLYPHCALC_ABORT_PROBES_DIR"/rt4probe-*} 2> /dev/null | wc -l)" -gt 0 ]; then
  step "abort sweep on real HarfBuzz versions (2.6.4 ... 15.2.0; every op of SEAL and REVEAL; D50)" 14 \
    python3 tests/test_abort_engines.py
  step "abort sweep negative control (pre-D50 font must show WRONG on HarfBuzz >= 15.2)" 1 \
    python3 tests/test_abort_engines.py --control
else
  note "== abort sweep on real HarfBuzz versions"
  note "!!!!!! SKIPPED: no rt4probe-* built (run tests/hb_versions/build_abort_probes.sh) !!!!!!"
fi
if [ -n "$QUEUE" ]; then
  python3 tests/run_parallel.py "$QUEUE" "$RUN_DIR" ${JOB_SLOTS:+--jobs "$JOB_SLOTS"} || exit 1
fi
if [ "$QUICK" = 1 ]; then
  echo "$QUICK_BANNER"
  echo "ALL GREEN (QUICK MODE - NOT A RELEASE CHECK)"
else
  echo "ALL GREEN"
fi
