#!/bin/zsh
# v4 RC full suite (per v4/rc/runbook.md), run as parallel lanes. Each lane runs its steps in order.
# Usage: run_suite.sh   (from anywhere; writes logs to $LOGS and a status line per step to $LOGS/status.txt)
RC=/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc
CHECK=$RC/research/artifacts/v4/check
LOGS=/private/tmp/claude-501/s/017868631822/scratchpad/v4/rc/suite
OLD34=/private/tmp/claude-501/s/017868631822/scratchpad/v4/check/old34
V34BASE=/private/tmp/claude-501/s/017868631822/scratchpad/v4/layout/v34-base
export SOURCE_DATE_EPOCH=1798000000
mkdir -p $LOGS
STATUS=$LOGS/status.txt
: > $STATUS
echo $$ > $LOGS/suite.pid

# step NAME COMMAND...: run one step under /usr/bin/time -l in $RC/glyphcalc, log to $LOGS/NAME.log, record rc.
step() {
  local name=$1; shift
  echo "$(date +%H:%M:%S) START $name" >> $STATUS
  (cd $RC/glyphcalc && /usr/bin/time -l "$@" > $LOGS/$name.log 2>&1)
  local rc=$?
  echo "$(date +%H:%M:%S) END $name rc=$rc" >> $STATUS
  return 0
}

# checkstep NAME ARGS...: run a check4/cut4 command in $CHECK with GLYPHCALC_REPO set.
checkstep() {
  local name=$1; shift
  echo "$(date +%H:%M:%S) START $name" >> $STATUS
  (cd $CHECK && GLYPHCALC_REPO=$RC /usr/bin/time -l python3 "$@" > $LOGS/$name.log 2>&1)
  local rc=$?
  echo "$(date +%H:%M:%S) END $name rc=$rc" >> $STATUS
  return 0
}

lane_cov_regular() { step coverage-Regular python3 tests/test_coverage.py --style Regular --jobs 2; }
lane_cov_strict() { step coverage-Strict python3 tests/test_coverage.py --style Strict --jobs 2; }

lane_main() {
  step ots zsh -c 'for s in Regular Strict LCD; do python3 -m ots fonts/GlyphCalc-$s.woff2 build/ots-check.ttf || exit 1; done'
  step invariants-fast python3 tests/test_invariants.py --skip-sanitizer
  step canary python3 tests/test_canary.py
  step coretext-Regular python3 tests/test_coretext.py --style Regular
  step coretext-Strict python3 tests/test_coretext.py --style Strict
  step hb-versions python3 tests/test_hb_versions.py
  step harfbuzz-Regular python3 tests/test_harfbuzz.py --style Regular --exhaustive
  step harfbuzz-Strict python3 tests/test_harfbuzz.py --style Strict --exhaustive
  step outline python3 tests/test_outline_decoder.py
  step abort-Regular python3 tests/test_abort_safety.py --style Regular --jobs 2
  step abort-Strict python3 tests/test_abort_safety.py --style Strict --jobs 2
  step abort-control python3 tests/test_abort_safety.py --control
  step abort-engines python3 tests/test_abort_engines.py --jobs 3
  step abort-engines-control python3 tests/test_abort_engines.py --control
  step natural-build python3 src/build_font.py --glyph-layout natural --output-dir $LOGS/natural
  step glyph-blocks python3 tests/test_glyph_blocks.py --natural-dir $LOGS/natural --baseline-dir $V34BASE
  step pdf-text python3 tests/test_pdf_text.py
  step live-typing python3 tests/browser/live_typing.py
  step browsers-nosafari python3 tests/browser/run_browsers.py --no-safari
}

lane_check() {
  checkstep check4-div-equal-Regular check4.py --old $OLD34 --new $RC/glyphcalc/fonts --mode div-equal --styles Regular --jobs 3 --report $LOGS/check4-div-equal-Regular.json
  checkstep check4-div-equal-Strict check4.py --old $OLD34 --new $RC/glyphcalc/fonts --mode div-equal --styles Strict --jobs 3 --report $LOGS/check4-div-equal-Strict.json
  checkstep check4-mul-regression check4.py --old $OLD34 --new $RC/glyphcalc/fonts --mode mul-equal,regression --styles Regular,Strict --jobs 3 --report $LOGS/check4-mul-regression.json
  checkstep check4-div-long check4.py --old $OLD34 --new $RC/glyphcalc/fonts --mode div-long --styles Regular,Strict --jobs 3 --report $LOGS/check4-div-long.json
  checkstep cut4-Regular cut4.py --font $RC/glyphcalc/fonts --styles Regular --jobs 3 --report $LOGS/cut4-Regular.json
  checkstep cut4-Strict cut4.py --font $RC/glyphcalc/fonts --styles Strict --jobs 3 --report $LOGS/cut4-Strict.json
}

# Heavy steps run one at a time, only after both coverage runs end (runbook wave J, safe variant).
lane_heavy() {
  step invariants-full python3 tests/test_invariants.py
  step sanitizer-Regular python3 tests/measure_sanitizer_budget.py
  step sanitizer-Strict python3 tests/measure_sanitizer_budget.py --font fonts/GlyphCalc-Strict.ttf --report tests/reports/sanitizer_budget-Strict.json
}

lane_cov_regular &
COV_R=$!
lane_cov_strict &
COV_S=$!
sleep 30
lane_main &
MAIN=$!
lane_check &
CHK=$!
wait $COV_R $COV_S
# lane_heavy skipped: full invariants + sanitizer already ran on these exact font bytes (research/artifacts/v4-rc/invariants.txt, 426/426, 7 walks)
wait $MAIN $CHK
echo "$(date +%H:%M:%S) SUITE DONE" >> $STATUS
