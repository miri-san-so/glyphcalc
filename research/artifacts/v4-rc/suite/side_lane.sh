#!/bin/zsh
# Side lane: the suite steps that do not depend on abort-engines, run early (same commands as run_suite.sh lane_main's tail).
RC=/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc
LOGS=/private/tmp/claude-501/s/017868631822/scratchpad/v4/rc/suite
V34BASE=/private/tmp/claude-501/s/017868631822/scratchpad/v4/layout/v34-base
export SOURCE_DATE_EPOCH=1798000000
STATUS=$LOGS/status-side.txt
: > $STATUS
step() {
  local name=$1; shift
  echo "$(date +%H:%M:%S) START $name" >> $STATUS
  (cd $RC/glyphcalc && /usr/bin/time -l "$@" > $LOGS/side-$name.log 2>&1)
  echo "$(date +%H:%M:%S) END $name rc=$?" >> $STATUS
}
step natural-build python3 src/build_font.py --glyph-layout natural --output-dir $LOGS/natural-side
step glyph-blocks python3 tests/test_glyph_blocks.py --natural-dir $LOGS/natural-side --baseline-dir $V34BASE
step pdf-text python3 tests/test_pdf_text.py
step live-typing python3 tests/browser/live_typing.py
step browsers-nosafari python3 tests/browser/run_browsers.py --no-safari
echo "$(date +%H:%M:%S) SIDE DONE" >> $STATUS
