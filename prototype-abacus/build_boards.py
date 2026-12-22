"""Build the multi-board fixed-frame font (W = boards x board_width, 2*boards + 6 passes).

Usage:
    python3.12 build_boards.py --boards 4 --board-width 16 [--out-dir build]
Then test it with the generic harness (total width W = boards x board_width):
    python3.12 test_font.py --width 64 --font build/AbacusBoards-4x16.ttf
"""

import argparse
import json
import os
import sys
import time

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder

import build_font
import constants as const
import fea_boards
import glyph_outlines as outlines


def build_boards_glyphs(boards, board_width):
    """Return (glyphs, advances): the split variant's glyphs plus empty per-board rods."""
    try:
        frame_width = boards * board_width
        glyphs, advances = build_font.build_glyphs(frame_width, const.VARIANT_SPLIT)
        for glyph_name in fea_boards.board_glyphs(boards):
            glyphs[glyph_name] = outlines.glyph_from_rectangles([])
            advances[glyph_name] = const.ADVANCE_WIDTH
        return glyphs, advances
    except Exception as error:
        raise RuntimeError(f"build_boards_glyphs({boards}, {board_width}) failed: {error}") from error


def build_boards_font(boards, board_width, out_dir):
    """Build the multi-board font into `out_dir` and return its stats dict."""
    try:
        os.makedirs(out_dir, exist_ok=True)
        order = fea_boards.boards_glyph_order(boards, board_width)
        glyphs, advances = build_boards_glyphs(boards, board_width)
        builder = FontBuilder(const.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(order)
        builder.setupCharacterMap(build_font.character_map())
        builder.setupGlyf({glyph_name: glyphs[glyph_name] for glyph_name in order})
        builder.setupHorizontalMetrics({glyph_name: (advances[glyph_name], getattr(glyphs[glyph_name], "xMin", 0))
                                        for glyph_name in order})
        builder.setupHorizontalHeader(ascent=const.ASCENT, descent=const.DESCENT)
        builder.setupNameTable({"familyName": const.BOARDS_FAMILY_NAME, "styleName": const.STYLE_NAME,
                                "version": const.FONT_VERSION})
        builder.setupOS2(sTypoAscender=const.ASCENT, sTypoDescender=const.DESCENT,
                         usWinAscent=const.ASCENT, usWinDescent=-const.DESCENT)
        builder.setupPost()
        fea_text = fea_boards.generate_boards_fea(boards, board_width)
        file_arguments = {"boards": boards, "board_width": board_width}
        fea_path = os.path.join(out_dir, const.BOARDS_FEA_FILE_TEMPLATE.format(**file_arguments))
        with open(fea_path, "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        generated = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, filename=fea_path)
        compiled = time.perf_counter()
        font_path = os.path.join(out_dir, const.BOARDS_FONT_FILE_TEMPLATE.format(**file_arguments))
        builder.save(font_path)
        lookups = build_font.lookup_statistics(builder.font)
        stats = {
            "boards": boards,
            "board_width": board_width,
            "frame_width": boards * board_width,
            "glyph_count": len(order),
            "lookup_count": len(lookups),
            "top_level_passes": len(fea_boards.boards_lookup_order(boards)),
            "subtable_count": sum(row["subtables"] for row in lookups),
            "file_size_bytes": os.path.getsize(font_path),
            "seconds_feaLib": round(compiled - generated, 3),
            "font_path": font_path,
            "lookups": lookups,
        }
        stats_path = os.path.join(out_dir, const.BOARDS_STATS_FILE_TEMPLATE.format(**file_arguments))
        with open(stats_path, "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_boards_font({boards}, {board_width}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--boards", type=int, default=2)
        parser.add_argument("--board-width", type=int, default=8)
        parser.add_argument("--out-dir", default=const.BUILD_DIR)
        arguments = parser.parse_args()
        stats = build_boards_font(arguments.boards, arguments.board_width, arguments.out_dir)
        print(json.dumps({key: value for key, value in stats.items() if key != "lookups"}, indent=2))
        return 0
    except Exception as error:
        print(f"build failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
