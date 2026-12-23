#!/usr/bin/env python3
"""Build the GlyphCalc fonts: OpenType fonts that do arithmetic in GSUB at shaping time.

Usage:
    python3 src/build_font.py                      # all three: Regular, Strict, LCD
    python3 src/build_font.py --boundary strict    # one font (style picked from the options)
    python3 src/build_font.py --boundary loose --colr --max-digits 4 --output-dir /tmp/x
    python3 src/build_font.py --boundary loose --div-digits 4 --output-dir /tmp/div
                                                   # v3 item 2.1 prototype (research/v3-div-v2.md):
                                                   # B of 2..K digits, family "GlyphCalc Div"

Fonts (decisions RT1-1 and RT1-6):
    GlyphCalc-Regular  loose left boundary (`129+871=`), no COLR, underlined result digits
    GlyphCalc-Strict   strict left boundary (`=129+871=` or a space before A), no COLR
    GlyphCalc-LCD      Regular plus COLRv0 "ghost 8" layers behind the result (optional style)

Writes per font (default locations):
    fonts/<name>.ttf, fonts/<name>.woff2   the font
    build/<name>.fea           the generated GSUB program
    build/<name>.display.json  glyph name -> displayed text (test harness)
    build/<name>.stats.json    sizes and counts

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

import bead_glyphs  # noqa: E402
import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import glyph_outlines as outlines  # noqa: E402
import gsub_program  # noqa: E402
import segment_glyphs  # noqa: E402

# Default build: (style, boundary mode, COLR layers).
DEFAULT_VARIANTS = (
    (constants.STYLE_REGULAR, constants.BOUNDARY_LOOSE, False),
    (constants.STYLE_STRICT, constants.BOUNDARY_STRICT, False),
    (constants.STYLE_LCD, constants.BOUNDARY_LOOSE, True),
)


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--max-digits", type=int, default=constants.DEFAULT_MAX_DIGITS,
                            help="maximum digits per operand of x and / (N, default %(default)s)")
        parser.add_argument("--addsub-digits", type=int, default=constants.DEFAULT_ADDSUB_DIGITS,
                            help="maximum digits per operand of + and - (W, default %(default)s)")
        parser.add_argument("--output-dir", default=None,
                            help="write every output into this directory instead of fonts/ and build/")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=None,
                            help="build one font with this left-boundary rule (default: build all fonts)")
        parser.add_argument("--colr", action="store_true",
                            help="with --boundary: add the COLRv0 ghost-8 result layers (the LCD style)")
        parser.add_argument("--div-digits", type=int, default=constants.DEFAULT_DIV_DIGITS,
                            help="v3 prototype: divide by a divisor of up to K digits on a Type 8 grid "
                                 "(research/v3-div-v2.md; default: off, main's one-digit division)")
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
        if bead_glyphs.bead_digit_value(glyph_name) is not None:
            return outlines.draw_contours(bead_glyphs.bead_contours(bead_glyphs.bead_digit_value(glyph_name)))
        if glyph_name == constants.GLYPH_GHOST:
            return outlines.draw_contours(outlines.ghost_eight_contours())
        if glyph_name == inventory.GLYPH_UNDERBAR:
            return outlines.draw_contours(outlines.underbar_contours())
        if glyph_name == constants.GLYPH_PENDING_BLOCK:
            return outlines.draw_contours(outlines.pending_block_contours())
        if glyph_name == inventory.GLYPH_OVERBAR:
            return outlines.draw_contours(outlines.overbar_contours())
        if glyph_name == constants.GLYPH_PENDING_CUT:
            return outlines.draw_contours(outlines.pending_cut_contours())
        if glyph_name in constants.TEXT_GLYPH_CHARS or glyph_name == constants.GLYPH_COMBINING_MARK:
            return outlines.draw_contours(segment_glyphs.text_glyph_contours(glyph_name))
        return outlines.draw_contours(outlines.symbol_contours(glyph_name))
    except Exception as error:
        raise RuntimeError(f"build_raw_outline({glyph_name}) failed: {error}") from error


def build_composite(component_names, raw_glyphs):
    """Return a TrueType composite glyph that re-uses other glyphs' outlines unchanged.

    Args:
        component_names: referenced glyph name, or a tuple of names (drawn on top of each other).
        raw_glyphs: dict of already built raw glyphs (the pen's glyph set).
    """
    try:
        pen = TTGlyphPen(raw_glyphs)
        names = component_names if isinstance(component_names, tuple) else (component_names,)
        for component_name in names:
            pen.addComponent(component_name, (1, 0, 0, 1, 0, 0))
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"build_composite({component_names}) failed: {error}") from error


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


def compute_vertical_metrics(font, glyph_specs):
    """Return vmtx entries (advance height, top side bearing) for every glyph (RT4-C C-7).

    A glyph with a horizontal advance gets a 1 em vertical advance; an internal glyph (horizontal
    advance 0, D33) gets 0, so the rods and grid cells take no room in upright vertical text and
    the result sits right after the '='.

    Args:
        font: TTFont with a glyf table whose bounds are computed.
        glyph_specs: list of GlyphSpec.
    """
    try:
        glyf_table = font["glyf"]
        metrics = {}
        for spec in glyph_specs:
            glyph = glyf_table[spec.name]
            has_outline = glyph.numberOfContours != 0 and hasattr(glyph, "yMax")
            top_side_bearing = constants.ASCENT - glyph.yMax if has_outline else 0
            advance_height = constants.VERTICAL_ADVANCE if spec.advance > 0 else 0
            metrics[spec.name] = (advance_height, top_side_bearing)
        return metrics
    except Exception as error:
        raise RuntimeError(f"compute_vertical_metrics failed: {error}") from error


def export_name_map(glyph_specs):
    """Return {internal name: shipped post-table name} for every glyph the cmap does not reach.

    The name tells Quartz-made PDFs (Safari, WebKit, Firefox on macOS) which character the glyph
    stands for: a state glyph of a typed character gets that character, anything else (rods,
    padding, grid cells, result digits) gets U+0020. See constants.export_glyph_name (RT4-C C-1).

    Args:
        glyph_specs: list of GlyphSpec.
    """
    try:
        cmap_glyphs = set(constants.CMAP_ENTRIES.values())
        renames = {}
        for spec in glyph_specs:
            if spec.name in cmap_glyphs or spec.name == constants.NOTDEF:
                continue
            code_point = constants.EXPORT_FILLER_CODE_POINT
            if (not spec.is_result and len(spec.display) == 1
                    and ord(spec.display) in constants.CMAP_ENTRIES):
                code_point = ord(spec.display)
            renames[spec.name] = constants.export_glyph_name(code_point, spec.name)
        return renames
    except Exception as error:
        raise RuntimeError(f"export_name_map failed: {error}") from error


def apply_export_names(font_path, glyph_specs):
    """Rewrite the saved font's post table with the export names; every other table stays byte-identical.

    Args:
        font_path: path of the saved TTF (rewritten in place).
        glyph_specs: list of GlyphSpec.
    """
    try:
        renames = export_name_map(glyph_specs)
        font = TTFont(font_path)
        internal_order = font.getGlyphOrder()
        post_table = font[constants.TABLE_POST]
        post_table.formatType = constants.POST_FORMAT_NAMES
        # Drop the decompiled internal names, or fontTools keeps them as unused extra names.
        post_table.extraNames = []
        post_table.mapping = {}
        font.setGlyphOrder([renames.get(name, name) for name in internal_order])
        font.save(font_path)
        font.close()
        return len(renames)
    except Exception as error:
        raise RuntimeError(f"apply_export_names({font_path}) failed: {error}") from error


def add_color_layers(font, glyph_specs):
    """Add COLRv0/CPAL: each result glyph = faint ghost '8' + the lit glyph in currentColor.

    Args:
        font: TTFont being built.
        glyph_specs: list of GlyphSpec.
    """
    try:
        layers = {}
        for spec in glyph_specs:
            # Bead rods (raw outlines, D39) keep their own look in every font: no LCD ghost layer. A barred
            # digit lights its bar too (D55).
            if inventory.has_color_layers(spec):
                layers[spec.name] = [(constants.GLYPH_GHOST, constants.GHOST_PALETTE_INDEX)] + [
                    (layer_glyph, constants.FOREGROUND_PALETTE_INDEX)
                    for layer_glyph in inventory.result_layer_glyphs(spec)]
        font["COLR"] = buildCOLR(layers, version=0)
        font["CPAL"] = buildCPAL([[constants.COLOR_GHOST_RGBA]])
        return len(layers)
    except Exception as error:
        raise RuntimeError(f"add_color_layers failed: {error}") from error


def disable_rtl_scripts(font):
    """Register every right-to-left script with an empty default language system (Strict, D41).

    A run whose script has its own ScriptRecord never falls back to DFLT, so with no features
    nothing in the font runs there: no computation in RTL-script runs on any engine.

    Args:
        font: TTFont with a compiled GSUB.
    """
    try:
        script_list = font["GSUB"].table.ScriptList
        existing = {record.ScriptTag for record in script_list.ScriptRecord}
        for script_tag in constants.RTL_SCRIPT_TAGS:
            if script_tag in existing:
                continue
            language_system = otTables.LangSys()
            language_system.LookupOrder = None
            language_system.ReqFeatureIndex = constants.NO_REQUIRED_FEATURE
            language_system.FeatureIndex = []
            language_system.FeatureCount = 0
            script = otTables.Script()
            script.DefaultLangSys = language_system
            script.LangSysRecord = []
            script.LangSysCount = 0
            record = otTables.ScriptRecord()
            record.ScriptTag = script_tag
            record.Script = script
            script_list.ScriptRecord.append(record)
        script_list.ScriptRecord.sort(key=lambda script_record: script_record.ScriptTag)
        script_list.ScriptCount = len(script_list.ScriptRecord)
        return len(constants.RTL_SCRIPT_TAGS)
    except Exception as error:
        raise RuntimeError(f"disable_rtl_scripts failed: {error}") from error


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


def div_growth_ratio(max_digits, div_digits, dividend_digits):
    """Return the CoreText growth (glyphs out / characters in) of a grid division with |B| = 2.

    Glyphs (display option (c)): A padded to N, the operator, |A| + F phase blocks of 5K+15 glyphs and
    N-|A| null slots, B padded to K, '=', N quotient rods, the point rod, F fraction rods and the marker
    rod (the ss02 layout has K+1 rods instead of F+2, never more).

    Args:
        max_digits: N.
        div_digits: K.
        dividend_digits: |A|.
    """
    try:
        block = 5 * div_digits + 15
        fraction = constants.KDIV_FRACTION_DIGITS
        glyphs = (max_digits + 1 + (dividend_digits + fraction) * block + (max_digits - dividend_digits)
                  + div_digits + 1 + max_digits + fraction + 2)
        return round(glyphs / (dividend_digits + 1 + constants.KDIV_MIN_DIVISOR_DIGITS + 1), 2)
    except Exception as error:
        raise RuntimeError(f"div_growth_ratio failed: {error}") from error


def collect_statistics(font_path, writer, max_digits, addsub_digits, div_digits=None):
    """Read back the compiled font and return counts and sizes.

    Args:
        font_path: path of the saved TTF.
        writer: FeaWriter with per-lookup rule counts.
        max_digits: N (operand digits of x and /).
        addsub_digits: W (operand digits of + and -).
        div_digits: K of the multi-digit division prototype, or None (main).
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
        chain_rods = gsub_program.rod_count(addsub_digits)
        chain_backtrack = chain_rods + constants.DEFAULT_CHAIN_OPERANDS + 1
        top_level = constants.top_level_lookups(div_digits)
        grid_statistics = {} if div_digits is None else {
            constants.DISPLAY_KEY_DIV_DIGITS: div_digits,
            "growth_ratio_div_shortest": div_growth_ratio(max_digits, div_digits, 1),
            "growth_ratio_div_widest": div_growth_ratio(max_digits, div_digits, max_digits),
            # Glyphs in one grid rule (backtrack + input + lookahead): KDIV_RREAD 2N+K+3, KDIV_FREAD's marker
            # rod 2N+2F+3, KDIV_EQ8 8(K+3)+1 (each in its own filtered view).
            "longest_div_context": max(2 * max_digits + div_digits + 3,
                                       2 * max_digits + 2 * constants.KDIV_FRACTION_DIGITS + 3,
                                       constants.KDIV_FRACTION_DIGITS * (div_digits + 3) + 1),
        }
        return {
            "max_digits": max_digits,
            "addsub_digits": addsub_digits,
            "glyph_count": len(font.getGlyphOrder()),
            "lookup_count_total": len(lookups),
            "lookup_count_top_level": len(top_level),
            "lookup_types_inside_extension": inner_types,
            "all_lookups_extension": all(lookup.LookupType == 7 for lookup in lookups),
            "subtable_count": sum(lookup.SubTableCount for lookup in lookups),
            "rule_count_total": sum(writer.rule_counts.values()),
            "rule_counts_top_level": {name: writer.rule_counts[name] for name in top_level},
            "features": {tag: len(indices) for tag, indices in feature_lookups.items()},
            "gsub_bytes": len(font.reader["GSUB"]),
            "fraction_digits": constants.DEFAULT_FRACTION_DIGITS,
            "chain_operands": constants.DEFAULT_CHAIN_OPERANDS,
            # FETCH_M: R+M+1 wildcards and the digit (R = W+F+1 rods, D-CHAIN); x and / need N+4 at most.
            "longest_backtrack": max(chain_backtrack, max_digits + 4),
            "longest_context": max(chain_backtrack + 1, max_digits + 5),
            # CoreText growth of the shortest + expression `1+1=` (D29 cap 128x, target 64x): the
            # typed 4 glyphs, F+1 padding glyphs per operand, the sign slot, the top rod and R rods.
            "worst_growth_ratio_addsub": round(
                (4 + 2 * (constants.DEFAULT_FRACTION_DIGITS + 1) + 2 + chain_rods) / 4, 2),
            **grid_statistics,
        }
    except Exception as error:
        raise RuntimeError(f"collect_statistics failed: {error}") from error


def output_paths(style_name, output_dir):
    """Return the dict of output file paths, honouring an optional single output directory.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
        output_dir: None for the default fonts/ + build/ layout, else one directory.
    """
    try:
        default_paths = constants.font_paths(style_name)
        paths = {
            "ttf": default_paths["ttf"], "woff2": default_paths["woff2"], "fea": default_paths["fea"],
            "display": default_paths["display_map"], "stats": default_paths["stats"],
        }
        if output_dir is not None:
            paths = {key: os.path.join(output_dir, os.path.basename(path)) for key, path in paths.items()}
        return paths
    except Exception as error:
        raise RuntimeError(f"output_paths failed: {error}") from error


def style_for(boundary_mode, use_colr):
    """Return the style name for a boundary mode and COLR choice.

    Args:
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        use_colr: True for the COLR (LCD) look.
    """
    try:
        if use_colr:
            return constants.STYLE_LCD if boundary_mode == constants.BOUNDARY_LOOSE else constants.STYLE_STRICT + constants.STYLE_LCD
        return constants.BOUNDARY_STYLE_NAMES[boundary_mode]
    except Exception as error:
        raise RuntimeError(f"style_for({boundary_mode}) failed: {error}") from error


def build_font(max_digits=constants.DEFAULT_MAX_DIGITS, output_dir=None, use_colr=False,
               boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=constants.DEFAULT_ADDSUB_DIGITS,
               div_digits=constants.DEFAULT_DIV_DIGITS):
    """Build one font, its WOFF2 and side files; return a statistics dictionary.

    Args:
        max_digits: N, maximum digits per operand of x and /.
        addsub_digits: W, maximum digits per operand of + and -.
        output_dir: None for the default layout, else a single output directory.
        use_colr: add the COLRv0 ghost-8 result layers (LCD style).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT (left boundary rule of operand A).
        div_digits: K of the multi-digit division prototype (research/v3-div-v2.md), or None (main). A
            prototype build (K other than constants.DEFAULT_DIV_DIGITS) is named GlyphCalc Div and needs
            output_dir, so it never replaces a shipped font; a build with the default K is the shipped font
            (a test tree that sets DEFAULT_DIV_DIGITS, research/artifacts/v3/div-v2/make_test_tree.sh).
    """
    try:
        started = time.perf_counter()
        style_name = style_for(boundary_mode, use_colr)
        basename = constants.font_basename(style_name)
        family_base = constants.FAMILY_NAME
        is_prototype = div_digits is not None and div_digits != constants.DEFAULT_DIV_DIGITS
        if is_prototype:
            if output_dir is None:
                raise ValueError("a multi-digit division prototype build needs --output-dir (it never replaces fonts/)")
            if div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
                raise ValueError(f"--div-digits must be at least {constants.KDIV_MIN_DIVISOR_DIGITS}")
            basename = constants.div_basename(style_name)
            family_base = f"{constants.FAMILY_NAME} {constants.DIV_FAMILY_SUFFIX}"
        family_name = family_base if style_name == constants.STYLE_REGULAR else f"{family_base} {style_name}"
        paths = output_paths(style_name, output_dir)
        if is_prototype:
            paths = {key: os.path.join(output_dir, os.path.basename(path).replace(constants.font_basename(style_name),
                                                                                  basename))
                     for key, path in paths.items()}
        for path in paths.values():
            os.makedirs(os.path.dirname(path), exist_ok=True)
        glyph_specs = inventory.build_inventory(max_digits, div_digits=div_digits)
        glyph_order = [spec.name for spec in glyph_specs]

        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_glyphs(glyph_specs))
        builder.setupHorizontalMetrics(compute_metrics(builder.font, glyph_specs))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupVerticalMetrics(compute_vertical_metrics(builder.font, glyph_specs))
        builder.setupVerticalHeader(ascent=constants.VERTICAL_ASCENT, descent=constants.VERTICAL_DESCENT)
        builder.setupNameTable({
            "familyName": family_name,
            "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{basename};{constants.FONT_VERSION}",
            "fullName": f"{family_name} {constants.STYLE_NAME}",
            "psName": basename,
            "version": constants.FONT_VERSION,
            "description": "Arithmetic in OpenType GSUB: type 129+871= and the result appears.",
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT,
                         achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        builder.font["head"].fontRevision = constants.FONT_VERSION_NUMBER

        fea_text, writer = gsub_program.generate_fea(max_digits, boundary_mode, addsub_digits, div_digits)
        with open(paths["fea"], "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB", "GDEF"])
        compile_seconds = time.perf_counter() - compile_started
        wrapped_count = wrap_lookups_in_extension(builder.font)
        if boundary_mode == constants.BOUNDARY_STRICT:
            disable_rtl_scripts(builder.font)
        colr_layer_count = add_color_layers(builder.font, glyph_specs) if use_colr else 0
        builder.save(paths["ttf"])
        export_named_count = apply_export_names(paths["ttf"], glyph_specs)

        woff2_font = TTFont(paths["ttf"])
        woff2_font.flavor = "woff2"
        woff2_font.save(paths["woff2"])

        display_map = {spec.name: spec.display for spec in glyph_specs}
        with open(paths["display"], "w", encoding="utf-8") as display_file:
            json.dump({"max_digits": max_digits, "addsub_digits": addsub_digits,
                       "fraction_digits": constants.DEFAULT_FRACTION_DIGITS,
                       "chain_operands": constants.DEFAULT_CHAIN_OPERANDS,
                       "boundary": boundary_mode, "style": style_name,
                       constants.DIVISION_FORM_KEY: constants.DIVISION_FORM_DECIMAL,
                       **({} if div_digits is None else {
                           constants.DISPLAY_KEY_DIV_DIGITS: div_digits,
                           constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS: list(constants.top_level_lookups(div_digits))}),
                       "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                       "display": display_map}, display_file, indent=0, ensure_ascii=False)

        stats = collect_statistics(paths["ttf"], writer, max_digits, addsub_digits, div_digits)
        stats.update({
            "style": style_name,
            "boundary": boundary_mode,
            "colr_result_glyphs": colr_layer_count,
            "export_named_glyphs": export_named_count,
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
        if arguments.boundary is None:
            variants = DEFAULT_VARIANTS
        else:
            variants = ((None, arguments.boundary, arguments.colr),)
        for _style, boundary_mode, use_colr in variants:
            stats = build_font(arguments.max_digits, arguments.output_dir, use_colr=use_colr,
                               boundary_mode=boundary_mode, addsub_digits=arguments.addsub_digits,
                               div_digits=arguments.div_digits)
            summary_keys = ("style", "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes",
                            "ttf_bytes", "woff2_bytes", "colr_result_glyphs", "seconds_total")
            print(json.dumps({key: stats[key] for key in summary_keys}))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
