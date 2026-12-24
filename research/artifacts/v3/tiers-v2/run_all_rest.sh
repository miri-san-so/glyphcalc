#!/bin/sh
# Continue tests/run_all.sh --tiers-dir after the browser step (run_all stops at the first failure; the
# browser step failed once on Firefox "no report received" and passed on its single re-run). Same steps and
# commands as run_all.sh from "PDF text layer" on, same stop-at-first-failure rule.
set -e
cd "$(dirname "$0")"
cd /Users/miri/Desktop/apps/font-calculator/.claude/worktrees/agent-a9018f95c07238b77/glyphcalc
STEP_LOG=$GLYPHCALC_TIERS_DIR/run_all-step.log
step() {
  title=$1; lines=$2; shift 2
  echo "== $title"
  if ! "$@" > "$STEP_LOG" 2>&1; then
    cat "$STEP_LOG"
    echo "FAILED: $title"
    exit 1
  fi
  tail -n "$lines" "$STEP_LOG"
}
step "PDF text layer (Chrome, WebKit, Firefox print to PDF)" 8 python3 tests/test_pdf_text.py
step "Chrome live typing (CDP) with GLUE-less negative control" 1 python3 tests/browser/live_typing.py
step "HarfBuzz version matrix (2.6.4 ... 15.2.0: sanitizer budget, correctness, packed lines, Arabic)" 4 python3 tests/test_hb_versions.py
step "abort sweep on real HarfBuzz versions (2.6.4 ... 15.2.0; every op of SEAL and REVEAL; D50)" 14 \
  python3 tests/test_abort_engines.py
step "abort sweep negative control (pre-D50 font must show WRONG on HarfBuzz >= 15.2)" 1 \
  python3 tests/test_abort_engines.py --control
echo "ALL GREEN"
