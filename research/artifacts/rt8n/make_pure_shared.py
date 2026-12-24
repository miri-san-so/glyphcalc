"""Make the v3.1-shaped shared-names font: the default font with only its post table replaced by the shared one.

The `--post-format shared` build needs `--variant-name`, which also changes the name table ("GlyphCalcShared").
v3.1 ships the shared post under the real family name, so this copies the default font's name table back in.
The result differs from the default build in `post` (and head.checkSumAdjustment) only.

Usage: python3 make_pure_shared.py DEFAULT_DIR SHARED_DIR OUT_DIR
"""

import os
import shutil
import sys

from fontTools.ttLib import TTFont


def make_pure(default_path, shared_path, out_ttf):
    """Write default's tables plus shared's raw post table to out_ttf and a WOFF2 beside it.

    Args:
        default_path: default (unique names) TTF.
        shared_path: shared-names TTF built with --variant-name.
        out_ttf: destination TTF path.
    """
    try:
        from fontTools.ttLib.tables.DefaultTable import DefaultTable

        default_font = TTFont(default_path)
        shared_font = TTFont(shared_path, lazy=True)
        raw_post = DefaultTable("post")
        raw_post.data = shared_font.reader["post"]
        default_font["post"] = raw_post
        default_font.save(out_ttf)
        default_font.close()
        woff_font = TTFont(out_ttf)
        woff_font.flavor = "woff2"
        woff_font.save(os.path.splitext(out_ttf)[0] + ".woff2")
        check_default = TTFont(default_path, lazy=True)
        check_pure = TTFont(out_ttf, lazy=True)
        differing = [tag for tag in check_default.reader.keys()
                     if check_default.reader[tag] != check_pure.reader[tag]]
        return differing
    except Exception as error:
        raise RuntimeError(f"make_pure({default_path}) failed: {error}") from error


def main():
    """Build Regular, Strict and LCD."""
    try:
        default_dir, shared_dir, out_dir = sys.argv[1:4]
        os.makedirs(out_dir, exist_ok=True)
        for style in ("Regular", "Strict", "LCD"):
            out_ttf = os.path.join(out_dir, f"GlyphCalc-{style}.ttf")
            differing = make_pure(os.path.join(default_dir, f"GlyphCalc-{style}.ttf"),
                                  os.path.join(shared_dir, f"GlyphCalcShared-{style}.ttf"), out_ttf)
            for suffix in (".glyphids.json", ".display.json"):
                source = os.path.join(shared_dir if suffix == ".glyphids.json" else default_dir,
                                      ("GlyphCalcShared-" if suffix == ".glyphids.json" else "GlyphCalc-") + style + suffix)
                shutil.copy(source, os.path.join(out_dir, f"GlyphCalc-{style}{suffix}"))
            print(style, "tables differing from default:", differing,
                  "ttf", os.path.getsize(out_ttf), "woff2", os.path.getsize(out_ttf[:-4] + ".woff2"))
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
