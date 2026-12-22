#!/bin/sh
# Build GlyphCalc and run every test. Stops at the first failing step.
#   sh tests/run_all.sh            everything (opens and closes one Safari window)
#   sh tests/run_all.sh --no-safari
set -e
cd "$(dirname "$0")/.."
python3 src/build_font.py > /dev/null
python3 -m ots fonts/GlyphCalc-Regular.woff2 build/ots-check.ttf
python3 tests/test_canary.py
python3 tests/test_harfbuzz.py --exhaustive
python3 tests/test_coretext.py
python3 tests/measure_sanitizer_budget.py 2>/dev/null | grep -E '"(extra_full_aliases_until_gsub_dropped|binding_limit_at_drop|subtable_cap_used_percent)"'
python3 tests/browser/run_browsers.py "$@"
echo "ALL GREEN"
