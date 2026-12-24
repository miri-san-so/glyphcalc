#!/bin/sh
# v3 item 2.8, round 2 (research/v3-qmark-v2.md): build the `=?` prototype fonts and a throwaway copy of
# glyphcalc/ whose fonts/ and build/ hold them, so the browser, live-typing and PDF tests (which read fonts/)
# run on the prototype without touching the worktree's shipped fonts.
#
# Usage: sh research/artifacts/v3/qmark-v2/make_test_tree.sh DEST_DIR [wide|stacked|stacked:A..D]   (default wide)
# Then, from anywhere (own port and profiles, so another run may go on at the same time):
#   GLYPHCALC_BROWSER_PORT=18961 GLYPHCALC_BROWSER_SCRATCH=DEST_DIR/../browsers python3 DEST_DIR/tests/browser/run_browsers.py --no-safari
#   GLYPHCALC_TYPING_SCRATCH=DEST_DIR/../typing python3 DEST_DIR/tests/browser/live_typing.py
#   python3 DEST_DIR/tests/test_pdf_text.py --qmark-lines
set -eu
DEST="$1"
QMARK_STYLE="${2:-wide}"
REPO_DIR="$(cd "$(dirname "$0")/../../../.." && pwd)"
SOURCE="$REPO_DIR/glyphcalc"
export SOURCE_DATE_EPOCH=1798000000
rm -rf "$DEST"
mkdir -p "$DEST"
rsync -a --exclude 'tests/reports' --exclude 'tests/hb_versions/build' --exclude 'build' --exclude 'fonts' \
    --exclude '__pycache__' "$SOURCE/" "$DEST/"
mkdir -p "$DEST/fonts" "$DEST/build" "$DEST/tests/reports/screens"
QMARK_BUILD="$DEST/qmark-build"
python3 "$SOURCE/src/build_font.py" --qmark "$QMARK_STYLE" --boundary loose --output-dir "$QMARK_BUILD"
python3 "$SOURCE/src/build_font.py" --qmark "$QMARK_STYLE" --boundary strict --output-dir "$QMARK_BUILD"
python3 "$SOURCE/src/build_font.py" --qmark "$QMARK_STYLE" --boundary loose --colr --output-dir "$QMARK_BUILD"
for style in Regular Strict LCD; do
    cp "$QMARK_BUILD/GlyphCalc-$style.ttf" "$QMARK_BUILD/GlyphCalc-$style.woff2" "$DEST/fonts/"
    cp "$QMARK_BUILD/GlyphCalc-$style.display.json" "$QMARK_BUILD/GlyphCalc-$style.stats.json" \
       "$QMARK_BUILD/GlyphCalc-$style.fea" "$DEST/build/"
done
python3 "$DEST/tests/browser/make_test_page.py"
echo "qmark test tree ($QMARK_STYLE) ready: $DEST"
