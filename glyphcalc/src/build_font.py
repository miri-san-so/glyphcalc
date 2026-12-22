#!/usr/bin/env python3
"""Build GlyphCalc-Regular: an OpenType font that does arithmetic in GSUB at shaping time.

Usage:
    python3 src/build_font.py [--max-digits N] [--output-dir DIR] [--no-colr] [--family-suffix TEXT]

Writes (default locations):
    fonts/GlyphCalc-Regular.ttf, fonts/GlyphCalc-Regular.woff2   the font
    build/GlyphCalc-Regular.fea           the generated GSUB program
    build/GlyphCalc-Regular.display.json  glyph name -> displayed text (test harness)
    build/GlyphCalc-Regular.stats.json    sizes and counts

Every top-level and nested lookup is wrapped in a Type 7 (Extension) lookup (decision D8).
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
from fontTools.ttLib.tables import otTables

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import glyph_outlines as outlines  # noqa: E402
import gsub_program  # noqa: E402


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--max-digits", type=int, default=constants.DEFAULT_MAX_DIGITS,
                            help="maximum digits per operand N (default %(default)s)")
        parser.add_argument("--output-dir", default=None,
                            help="write every output into this directory instead of fonts/ and build/")
        parser.add_argument("--no-colr", action="store_true", help="omit the COLRv0 ghost-8 result layers")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_raw_outline(glyph_name):
    """Return the TrueType glyph for a raw (non-composite) glyph.

    Args:
        glyph_name: raw glyph name.
    """
    try:
        if glyph_name in constants.DIGIT_NAMES:
            return outlines.draw_contours(outlines.digit_contours(constants.DIGIT_NAMES.index(glyph_name)))
        if glyph_name == constants.GLYPH_GHOST:
            return outlines.draw_contours(outlines.ghost_eight_contours())
        return outlines.draw_contours(outlines.symbol_contours(glyph_name))
    except Exception as error:
        raise RuntimeError(f"build_raw_outline({glyph_name}) failed: {error}") from error


def build_composite(component_name, raw_glyphs):
    """Return a TrueType composite glyph that re-uses another glyph's outline unchanged.

    Args:
        component_name: referenced glyph name.
        raw_glyphs: dict of already built raw glyphs (the pen's glyph set).
    """
    try:
        pen = TTGlyphPen(raw_glyphs)
        pen.addComponent(component_name, (1, 0, 0, 1, 0, 0))
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"build_composite({component_name}) failed: {error}") from error


def build_glyphs(glyph_specs):
    """Return the dict of TrueType glyph objects for the whole inventory.

    Args:
        glyph_specs: list of GlyphSpec.
    """
    try:
        raw_glyphs = {spec.name: build_raw_outline(spec.name) for spec in glyph_specs if spec.component is None}
        glyph_objects = {}
        for spec in glyph_specs:
            if spec.component is None:
                glyph_objects[spec.name] = raw_glyphs[spec.name]
            elif spec.component == "":
                glyph_objects[spec.name] = outlines.empty_glyph()
            else:
                glyph_objects[spec.name] = build_composite(spec.component, raw_glyphs)
        return glyph_objects
    except Exception as error:
        raise RuntimeError(f"build_glyphs failed: {error}") from error


def compute_metrics(font, glyph_specs):
    """Return hmtx entries (advance, left side bearing) computed from the glyf table.

    Args:
        font: TTFont with a glyf table.
        glyph_specs: list of GlyphSpec.
    """
    try:
        glyf_table = font["glyf"]
        metrics = {}
        for spec in glyph_specs:
            glyph = glyf_table[spec.name]
            glyph.recalcBounds(glyf_table)
            left_side_bearing = getattr(glyph, "xMin", 0) if glyph.numberOfContours != 0 else 0
            metrics[spec.name] = (spec.advance, left_side_bearing)
        return metrics
    except Exception as error:
        raise RuntimeError(f"compute_metrics failed: {error}") from error


def add_color_layers(font, glyph_specs):
    """Add COLRv0/CPAL: each result glyph = faint ghost '8' + the lit glyph in currentColor.

    Args:
        font: TTFont being built.
        glyph_specs: list of GlyphSpec.
    """
    try:
        layers = {}
        for spec in glyph_specs:
            if spec.is_result:
                layers[spec.name] = [
                    (constants.GLYPH_GHOST, constants.GHOST_PALETTE_INDEX),
                    (inventory.result_layer_glyph(spec), constants.FOREGROUND_PALETTE_INDEX),
                ]
        font["COLR"] = buildCOLR(layers, version=0)
        font["CPAL"] = buildCPAL([[constants.COLOR_GHOST_RGBA]])
        return len(layers)
    except Exception as error:
        raise RuntimeError(f"add_color_layers failed: {error}") from error


def wrap_lookups_in_extension(font):
    """Convert every GSUB lookup into a Type 7 Extension lookup (decision D8).

    Args:
        font: TTFont with a compiled GSUB.
    """
    try:
        lookups = font["GSUB"].table.LookupList.Lookup
        wrapped_count = 0
        for lookup in lookups:
            if lookup.LookupType == constants.EXTENSION_LOOKUP_TYPE:
                continue
            original_type = lookup.LookupType
            wrapped_subtables = []
            for subtable in lookup.SubTable:
                extension = otTables.ExtensionSubst()
                extension.Format = 1
                extension.ExtensionLookupType = original_type
                extension.ExtSubTable = subtable
                wrapped_subtables.append(extension)
            lookup.SubTable = wrapped_subtables
            lookup.LookupType = constants.EXTENSION_LOOKUP_TYPE
            wrapped_count += 1
        return wrapped_count
    except Exception as error:
        raise RuntimeError(f"wrap_lookups_in_extension failed: {error}") from error


def collect_statistics(font_path, writer, max_digits):
    """Read back the compiled font and return counts and sizes.

    Args:
        font_path: path of the saved TTF.
        writer: FeaWriter with per-lookup rule counts.
        max_digits: N.
    """
    try:
        font = TTFont(font_path)
        gsub = font["GSUB"].table
        lookups = gsub.LookupList.Lookup
        inner_types = {}
        for lookup in lookups:
            inner_type = lookup.SubTable[0].ExtensionLookupType if lookup.LookupType == 7 else lookup.LookupType
            inner_types[str(inner_type)] = inner_types.get(str(inner_type), 0) + 1
        feature_lookups = {}
        for feature_record in gsub.FeatureList.FeatureRecord:
            feature_lookups.setdefault(feature_record.FeatureTag, list(feature_record.Feature.LookupListIndex))
        return {
            "max_digits": max_digits,
            "glyph_count": len(font.getGlyphOrder()),
            "lookup_count_total": len(lookups),
            "lookup_count_top_level": len(constants.TOP_LEVEL_LOOKUPS),
            "lookup_types_inside_extension": inner_types,
            "all_lookups_extension": all(lookup.LookupType == 7 for lookup in lookups),
            "subtable_count": sum(lookup.SubTableCount for lookup in lookups),
            "rule_count_total": sum(writer.rule_counts.values()),
            "rule_counts_top_level": {name: writer.rule_counts[name] for name in constants.TOP_LEVEL_LOOKUPS},
            "features": {tag: len(indices) for tag, indices in feature_lookups.items()},
            "gsub_bytes": len(font.reader["GSUB"]),
            "longest_backtrack": 2 * max_digits + 3,
        }
    except Exception as error:
        raise RuntimeError(f"collect_statistics failed: {error}") from error


def output_paths(output_dir):
    """Return the dict of output file paths, honouring an optional single output directory.

    Args:
        output_dir: None for the default fonts/ + build/ layout, else one directory.
    """
    try:
        if output_dir is None:
            return {
                "ttf": constants.TTF_PATH, "woff2": constants.WOFF2_PATH, "fea": constants.FEA_PATH,
                "display": constants.DISPLAY_MAP_PATH, "stats": constants.STATS_PATH,
            }
        return {
            "ttf": os.path.join(output_dir, constants.TTF_FILE_NAME),
            "woff2": os.path.join(output_dir, constants.WOFF2_FILE_NAME),
            "fea": os.path.join(output_dir, constants.FEA_FILE_NAME),
            "display": os.path.join(output_dir, constants.DISPLAY_MAP_FILE_NAME),
            "stats": os.path.join(output_dir, constants.STATS_FILE_NAME),
        }
    except Exception as error:
        raise RuntimeError(f"output_paths failed: {error}") from error


def build_font(max_digits=constants.DEFAULT_MAX_DIGITS, output_dir=None, use_colr=True):
    """Build the font, its WOFF2 and side files; return a statistics dictionary.

    Args:
        max_digits: N, maximum digits per operand.
        output_dir: None for the default layout, else a single output directory.
        use_colr: add the COLRv0 ghost-8 result layers.
    """
    try:
        started = time.perf_counter()
        paths = output_paths(output_dir)
        for path in paths.values():
            os.makedirs(os.path.dirname(path), exist_ok=True)
        glyph_specs = inventory.build_inventory(max_digits)
        glyph_order = [spec.name for spec in glyph_specs]

        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_glyphs(glyph_specs))
        builder.setupHorizontalMetrics(compute_metrics(builder.font, glyph_specs))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupNameTable({
            "familyName": constants.FAMILY_NAME,
            "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{constants.FONT_BASENAME};{constants.FONT_VERSION}",
            "fullName": f"{constants.FAMILY_NAME} {constants.STYLE_NAME}",
            "psName": constants.FONT_BASENAME,
            "version": constants.FONT_VERSION,
            "description": "Arithmetic in OpenType GSUB: type 129+871= and the result appears.",
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT,
                         achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        builder.font["head"].fontRevision = constants.FONT_VERSION_NUMBER

        fea_text, writer = gsub_program.generate_fea(max_digits)
        with open(paths["fea"], "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB"])
        compile_seconds = time.perf_counter() - compile_started
        wrapped_count = wrap_lookups_in_extension(builder.font)
        colr_layer_count = add_color_layers(builder.font, glyph_specs) if use_colr else 0
        builder.save(paths["ttf"])

        woff2_font = TTFont(paths["ttf"])
        woff2_font.flavor = "woff2"
        woff2_font.save(paths["woff2"])

        display_map = {spec.name: spec.display for spec in glyph_specs}
        with open(paths["display"], "w", encoding="utf-8") as display_file:
            json.dump({"max_digits": max_digits, "display": display_map}, display_file, indent=0, ensure_ascii=False)

        stats = collect_statistics(paths["ttf"], writer, max_digits)
        stats.update({
            "colr_result_glyphs": colr_layer_count,
            "lookups_wrapped_in_extension": wrapped_count,
            "ttf_bytes": os.path.getsize(paths["ttf"]),
            "woff2_bytes": os.path.getsize(paths["woff2"]),
            "fea_bytes": len(fea_text.encode("utf-8")),
            "seconds_feaLib_compile": round(compile_seconds, 2),
            "seconds_total": round(time.perf_counter() - started, 2),
            "paths": paths,
        })
        with open(paths["stats"], "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_font(N={max_digits}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        stats = build_font(arguments.max_digits, arguments.output_dir, use_colr=not arguments.no_colr)
        print(json.dumps(stats, indent=2))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
