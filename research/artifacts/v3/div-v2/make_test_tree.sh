#!/bin/sh
# v3 item 2.1, option (c) (research/v3-div-v2.md): a throwaway copy of glyphcalc/ in which the multi-digit
# division grid is the default build (constants.DEFAULT_DIV_DIGITS = K), so run_all.sh and every test in it
# build and check the K-digit fonts under the shipped names (fonts/GlyphCalc-*.ttf), as v3-rc will.
# The worktree's own fonts/, build/ and tests/reports/ are never touched.
#
# Usage: sh research/artifacts/v3/div-v2/make_test_tree.sh DEST_DIR [K]   (default K = 2)
# Then:  sh DEST_DIR/tests/run_all.sh --parallel --jobs=3 --no-safari
set -eu
DEST="$1"
DIV_DIGITS="${2:-2}"
REPO_DIR="$(cd "$(dirname "$0")/../../../.." && pwd)"
SOURCE="$REPO_DIR/glyphcalc"
rm -rf "$DEST"
mkdir -p "$DEST"
rsync -a --exclude 'tests/reports' --exclude 'tests/hb_versions/build' --exclude 'build' --exclude 'fonts' \
    --exclude '__pycache__' "$SOURCE/" "$DEST/"
mkdir -p "$DEST/fonts" "$DEST/build" "$DEST/tests/reports/screens" "$DEST/tests/hb_versions"
# The HarfBuzz version drivers and abort probes are big and read-only: share them.
if [ -d "$SOURCE/tests/hb_versions/build" ]; then
    ln -s "$(cd "$SOURCE/tests/hb_versions/build" && pwd -P)" "$DEST/tests/hb_versions/build"
fi
sed -i '' "s/^DEFAULT_DIV_DIGITS = None$/DEFAULT_DIV_DIGITS = $DIV_DIGITS/" "$DEST/src/constants.py"
grep -q "^DEFAULT_DIV_DIGITS = $DIV_DIGITS$" "$DEST/src/constants.py"
echo "div test tree (K = $DIV_DIGITS) ready: $DEST"
