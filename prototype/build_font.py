#!/usr/bin/env python3
"""Build the GlyphCalc arithmetic font (addition and subtraction via GSUB only).

Usage:
    python3 build_font.py [--max-digits N] [--no-colr] [--woff2]

Outputs (in prototype/build/):
    GlyphCalc-N{N}.ttf            the font (post format 2, glyph names kept)
    glyphcalc.fea                 the generated GSUB program (last build)
    GlyphCalc-N{N}.display.json   glyph name -> displayed text (for the test harness)
    GlyphCalc-N{N}.stats.json     size / count / timing metrics
"""

import argparse
import json
import os
import sys
import time

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import constants  # noqa: E402
import fea_generator  # noqa: E402
import glyph_names as names  # noqa: E402
import glyph_outlines as outlines  # noqa: E402

COLOR_GHOST_RGBA = (0.55, 0.55, 0.55, 0.18)
FOREGROUND_PALETTE_INDEX = 0xFFFF


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--max-digits", type=int, default=constants.DEFAULT_MAX_DIGITS,
                            help="maximum operand length N (default %(default)s)")
        parser.add_argument("--no-colr", action="store_true", help="do not add the COLRv0 ghost-8 result glyphs")
        parser.add_argument("--woff2", action="store_true", help="also write a WOFF2 file (needs brotli)")
        parser.add_argument("--padding-glyphs", type=int, default=None,
                            help="HarfBuzz sanitizer padding in glyph ids (default: automatic, 0 = off)")
        parser.add_argument("--output-dir", default=constants.BUILD_DIR, help="output directory")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_raw_outline(glyph_name):
    """Return the TrueType outline glyph for a raw (non-composite) glyph.

    Args:
        glyph_name: raw glyph name.
    """
    try:
        if glyph_name in constants.DIGIT_NAMES:
            return outlines.draw_contours(outlines.digit_contours(constants.DIGIT_NAMES.index(glyph_name)))
        if glyph_name == names.GHOST_GLYPH:
            return outlines.draw_contours(outlines.ghost_eight_contours())
        if glyph_name == constants.GLYPH_BLANK:
            return outlines.empty_glyph()
        return outlines.draw_contours(outlines.symbol_contours(glyph_name))
    except Exception as error:
        raise RuntimeError(f"build_raw_outline({glyph_name}) failed: {error}") from error


def build_composite(component_name, raw_glyphs):
    """Return a TrueType composite glyph that re-uses another glyph's outline unchanged.

    Args:
        component_name: name of the referenced glyph.
        raw_glyphs: dict of already built raw glyphs (the pen's glyph set).
    """
    try:
        pen = TTGlyphPen(raw_glyphs)
        pen.addComponent(component_name, (1, 0, 0, 1, 0, 0))
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"build_composite({component_name}) failed: {error}") from error


def build_glyphs(inventory):
    """Return the dict of TrueType glyph objects for the whole inventory.

    Args:
        inventory: list of GlyphSpec.
    """
    try:
        raw_glyphs = {spec.name: build_raw_outline(spec.name) for spec in inventory if spec.component is None}
        glyph_objects = {}
        for spec in inventory:
            if spec.component is None:
                glyph_objects[spec.name] = raw_glyphs[spec.name]
            else:
                glyph_objects[spec.name] = build_composite(spec.component, raw_glyphs)
        return glyph_objects
    except Exception as error:
        raise RuntimeError(f"build_glyphs failed: {error}") from error


def compute_metrics(font, inventory):
    """Compute hmtx entries (advance, left side bearing) from the compiled glyf table.

    Args:
        font: TTFont with a glyf table.
        inventory: list of GlyphSpec.
    """
    try:
        glyf_table = font["glyf"]
        metrics = {}
        for spec in inventory:
            glyph = glyf_table[spec.name]
            glyph.recalcBounds(glyf_table)
            left_side_bearing = getattr(glyph, "xMin", 0) if glyph.numberOfContours != 0 else 0
            metrics[spec.name] = (spec.advance, left_side_bearing)
        return metrics
    except Exception as error:
        raise RuntimeError(f"compute_metrics failed: {error}") from error


def add_color_layers(font, inventory):
    """Add COLRv0/CPAL so final result digits render as a faint ghost '8' plus the lit digit.

    Args:
        font: TTFont being built.
        inventory: list of GlyphSpec (used to find the final result glyphs).
    """
    try:
        layers = {}
        for digit_value in names.digit_range():
            layers[names.result_final(digit_value)] = [
                (names.GHOST_GLYPH, 0),
                (names.digit_name(digit_value), FOREGROUND_PALETTE_INDEX),
            ]
        font["COLR"] = buildCOLR(layers, version=0)
        font["CPAL"] = buildCPAL([[COLOR_GHOST_RGBA]])
        return len(layers)
    except Exception as error:
        raise RuntimeError(f"add_color_layers failed: {error}") from error


def build_font(max_digits, use_colr=True, write_woff2=False, output_dir=constants.BUILD_DIR, padding_glyphs=None):
    """Build the font and its side files; return a statistics dictionary.

    Args:
        max_digits: maximum operand length N.
        use_colr: add COLRv0 result glyphs.
        write_woff2: also write WOFF2.
        output_dir: directory for all outputs.
        padding_glyphs: sanitizer padding (None = automatic, 0 = off).
    """
    try:
        started = time.perf_counter()
        os.makedirs(output_dir, exist_ok=True)
        inventory = names.build_inventory()
        glyph_order = [spec.name for spec in inventory]

        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_glyphs(inventory))
        builder.setupHorizontalMetrics(compute_metrics(builder.font, inventory))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupNameTable({
            "familyName": constants.FAMILY_NAME,
            "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{constants.FAMILY_NAME}-N{max_digits}",
            "fullName": f"{constants.FAMILY_NAME} N{max_digits}",
            "psName": f"{constants.FAMILY_NAME}-N{max_digits}",
            "version": constants.FONT_VERSION,
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT,
                         achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True)
        outline_seconds = time.perf_counter() - started

        fea_started = time.perf_counter()
        fea_text, writer = fea_generator.generate_fea(max_digits, padding_glyphs)
        fea_path = os.path.join(output_dir, constants.FEA_FILE_NAME)
        with open(fea_path, "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        generate_seconds = time.perf_counter() - fea_started

        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB"])
        compile_seconds = time.perf_counter() - compile_started

        colr_layers = add_color_layers(builder.font, inventory) if use_colr else 0
        font_path = os.path.join(output_dir, constants.FONT_FILE_TEMPLATE.format(max_digits=max_digits))
        save_started = time.perf_counter()
        builder.save(font_path)
        save_seconds = time.perf_counter() - save_started

        woff2_size = None
        if write_woff2:
            woff2_font = TTFont(font_path)
            woff2_font.flavor = "woff2"
            woff2_path = os.path.join(output_dir, constants.WOFF2_FILE_TEMPLATE.format(max_digits=max_digits))
            woff2_font.save(woff2_path)
            woff2_size = os.path.getsize(woff2_path)

        display_map = {spec.name: spec.display for spec in inventory}
        display_path = os.path.join(output_dir, constants.DISPLAY_MAP_TEMPLATE.format(max_digits=max_digits))
        with open(display_path, "w", encoding="utf-8") as display_file:
            json.dump({"max_digits": max_digits, "display": display_map}, display_file, indent=0, ensure_ascii=False)

        stats = collect_statistics(font_path, writer, max_digits)
        stats.update({
            "colr_layers": colr_layers,
            "ttf_bytes": os.path.getsize(font_path),
            "woff2_bytes": woff2_size,
            "fea_bytes": len(fea_text.encode("utf-8")),
            "seconds_outlines": round(outline_seconds, 3),
            "seconds_generate_fea": round(generate_seconds, 3),
            "seconds_feaLib_compile": round(compile_seconds, 3),
            "seconds_save": round(save_seconds, 3),
            "seconds_total": round(time.perf_counter() - started, 3),
            "font_path": font_path,
        })
        stats_path = os.path.join(output_dir, constants.STATS_FILE_TEMPLATE.format(max_digits=max_digits))
        with open(stats_path, "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_font(N={max_digits}) failed: {error}") from error


def collect_statistics(font_path, writer, max_digits):
    """Read back the compiled font and count glyphs, lookups, subtables and rules.

    Args:
        font_path: path of the saved TTF.
        writer: FeaWriter with per-lookup rule counts.
        max_digits: N.
    """
    try:
        font = TTFont(font_path)
        gsub = font["GSUB"].table
        lookups = gsub.LookupList.Lookup
        subtable_count = sum(lookup.SubTableCount for lookup in lookups)
        type_histogram = {}
        for lookup in lookups:
            type_histogram[str(lookup.LookupType)] = type_histogram.get(str(lookup.LookupType), 0) + 1
        feature_lookup_indices = {}
        for feature_record in gsub.FeatureList.FeatureRecord:
            indices = list(feature_record.Feature.LookupListIndex)
            feature_lookup_indices.setdefault(feature_record.FeatureTag, indices)
        indices_unique = all(len(set(indices)) == len(indices) for indices in feature_lookup_indices.values())
        return {
            "max_digits": max_digits,
            "glyph_count": len(font.getGlyphOrder()),
            "lookup_count_total": len(lookups),
            "lookup_count_in_feature": len(writer.top_level_lookups),
            "lookup_types": type_histogram,
            "subtable_count": subtable_count,
            "rule_count_total": sum(writer.rule_counts.values()),
            "rule_count_feature_lookups": sum(writer.rule_counts[name] for name in writer.top_level_lookups),
            "feature_lookup_indices_unique": indices_unique,
            "gsub_bytes": len(font.reader["GSUB"]),
            "sanitizer_padding_glyphs": writer.padding_glyphs,
        }
    except Exception as error:
        raise RuntimeError(f"collect_statistics failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        stats = build_font(arguments.max_digits, use_colr=not arguments.no_colr,
                           write_woff2=arguments.woff2, output_dir=arguments.output_dir,
                           padding_glyphs=arguments.padding_glyphs)
        print(json.dumps(stats, indent=2))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
