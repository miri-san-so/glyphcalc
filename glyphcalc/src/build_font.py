#!/usr/bin/env python3
"""Build the GlyphCalc fonts: OpenType fonts that do arithmetic in GSUB at shaping time.

Usage:
    python3 src/build_font.py                      # all three: Regular, Strict, LCD
    python3 src/build_font.py --boundary strict    # one font (style picked from the options)
    python3 src/build_font.py --boundary loose --colr --max-digits 4 --output-dir /tmp/x
    python3 src/build_font.py --tier1-digits 0 --variant-name Chain --output-dir /tmp/chain
                                                   # a variant engine under its own family name: here
                                                   # v2's single + / - frame ("GlyphCalc Chain"); the
                                                   # shipped fonts have tiered rods, W1 = 20 (D56)
    python3 src/build_font.py --qmark off --variant-name Plain --output-dir /tmp/plain
                                                   # no `=?` (v2.1's '=', "GlyphCalc Plain"); the shipped
                                                   # fonts draw `=?` as stacked:D until the result shows (D57)
    python3 src/build_font.py --div-digits 0 --variant-name OneDigitDiv --output-dir /tmp/onediv
                                                   # one-digit division only (no grid); the shipped fonts
                                                   # divide by up to K = 2 digits on the grid (D58)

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
import struct
import sys
import time

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.DefaultTable import DefaultTable
from fontTools.ttLib.tables import otTables

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bead_glyphs  # noqa: E402
import constants  # noqa: E402
import div_serial  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import glyph_outlines as outlines  # noqa: E402
import gsub_compact  # noqa: E402
import gsub_program  # noqa: E402
import mul_register  # noqa: E402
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
        parser.add_argument("--tier1-digits", type=int, default=constants.DEFAULT_TIER1_DIGITS,
                            help="tiered + / - rods with a short tier of W1 integer digits (D56, "
                                 "research/v3-tiers-v2.md; default %(default)s); 0: v2's single frame. "
                                 "Anything but the default needs --variant-name")
        parser.add_argument("--qmark", default=constants.DEFAULT_QMARK_STYLE, choices=constants.QMARK_ARGUMENTS,
                            help="a recognised '=' draws `=?` until its result is revealed (v3 item 2.8, D57, "
                                 "research/v3-qmark-v2.md): the drawing (default %(default)s; stacked:A..C, "
                                 "stacked and wide are the other designs of section 13), or off for v2.1's '='. "
                                 "Anything but the default needs --variant-name")
        parser.add_argument("--div-digits", type=int, default=constants.DEFAULT_DIV_DIGITS,
                            help="divide by a divisor of up to K digits on a Type 8 grid (v3 item 2.1, D58, "
                                 "research/v3-div-v2.md; default %(default)s); 0: one-digit division only. "
                                 "Anything but the default needs --variant-name")
        parser.add_argument("--div-trim", action=argparse.BooleanOptionalAction, default=constants.DEFAULT_DIV_TRIM,
                            help="the grid trims of research/v3-compact.md (default on since v3.1): a grid division's "
                                 "A is not padded and no phase has a dividend glyph (row 1's c_0 carries it). "
                                 "--no-div-trim needs --variant-name")
        parser.add_argument("--div-path", default=constants.DEFAULT_DIV_PATH, choices=constants.DIV_PATH_CHOICES,
                            help="v4 division (research/v4-div-serial.md, D68; default %(default)s): serial runs every "
                                 "divisor of 2..20 typed digits on one long-division register; grid builds v4-merge80's "
                                 "K grid (2..3 digits) byte for byte")
        parser.add_argument("--div-grid", default=constants.DEFAULT_DIV_GRID, choices=constants.DIV_GRID_CHOICES,
                            help="grid-a / speed-dummy (research/grid-a.md, research/speed-dummy.md; default %(default)s): "
                                 "shared runs a 2-digit divisor inside the K = 3 lookups with the top column a dummy "
                                 "(K = 3 with the trims; any other grid build falls back to uniform); uniform runs every "
                                 "grid division on the K grid (v3.2); sized runs a 2-digit divisor on its own K = 2 "
                                 "blocks and passes. Anything but the default needs --variant-name")
        parser.add_argument("--grid-order", default=constants.DEFAULT_GRID_ORDER, choices=constants.GRID_ORDER_CHOICES,
                            help="the order of KDIV_CASCADE's mutually exclusive subtables (research/grid-b.md, B0; "
                                 "default %(default)s): frequency tries the most often met carries and digits first. "
                                 "Anything but the default needs --variant-name")
        parser.add_argument("--copy-null", default=constants.DEFAULT_COPY_NULL, choices=constants.COPY_NULL_CHOICES,
                            help="how a grid division's null slots are made (research/speed-copy.md; default "
                                 "%(default)s): prepass adds KDIV_NULLS before KDIV_COPY (one walk per slot instead "
                                 "of eleven); chain also nulls a slot right after a null slot with no walk. "
                                 "Anything but the default needs --variant-name")
        parser.add_argument("--compact-gsub", default=constants.DEFAULT_COMPACT_GSUB, choices=constants.COMPACT_CHOICES,
                            help="merge GSUB subtables after feaLib (src/gsub_compact.py, research/v3-compact.md; "
                                 "default %(default)s): reverse = same-context Type 8 merges, all = also Type 6 "
                                 "format 3 runs into format 2, v3 = those two only (v3.4's layout), all = v3 plus the v4 merges of nested "
                                 "single lookups and one-position Type 8 unions (research/v4-merge80.md). Anything "
                                 "but the default needs --variant-name")
        parser.add_argument("--post-format", default=constants.DEFAULT_POST_FORMAT,
                            choices=constants.POST_FORMAT_ARGUMENTS,
                            help="post table (research/v3-size.md, research/RT8-names.md; default %(default)s): "
                                 "unique (format 2, uXXXX.<n>: the stood-for character and a counter, u0020.1, "
                                 "u0031.7), shared (uniXXXX repeated: smaller, but Apple FontValidator rejects it and "
                                 "PostScript output draws wrong glyphs; research only), 2 (v3.0's uniXXXX.<name> "
                                 "names) or 3 (no glyph names). unique, shared and 3 write the glyph-ID map "
                                 "<font>.glyphids.json beside the display map. Anything but the default needs "
                                 "--variant-name")
        parser.add_argument("--glyph-order", choices=constants.GLYPH_ORDER_ARGUMENTS,
                            default=constants.GLYPH_ORDER_INVENTORY,
                            help="EXPERIMENT (research/v3-size.md): `advance` puts every glyph with a horizontal "
                                 "advance first, so hmtx / vmtx need long metrics only for them. Needs --output-dir")
        parser.add_argument("--glyph-layout", default=constants.DEFAULT_LAYOUT_MODE, choices=constants.LAYOUT_MODES,
                            help="v4 glyph-ID layout (glyph_blocks.py, research/v4-glyph-blocks.md; default "
                                 "%(default)s): blocks gives the x register and the division glyphs HarfBuzz digest "
                                 "residues of their own when a v4 lane tags glyphs (no effect otherwise); natural keeps "
                                 "the inventory order (a test baseline). natural needs --output-dir")
        parser.add_argument("--mul-grid", default=constants.DEFAULT_MUL_GRID, choices=constants.MUL_GRID_CHOICES,
                            help="how x multiplies (default %(default)s): register is v4's running-total register "
                                 "(research/v4-mul-register.md, D67); ripple is v3.4's row-ripple grid "
                                 "(research/mul-ripple.md; rebuilds the v3.4 fonts byte for byte); csa is v3.3's "
                                 "carry-save grid and needs --variant-name")
        parser.add_argument("--mul-order", default=constants.DEFAULT_MUL_ORDER_PATH,
                            help="JSON list of ripple MUL_CSA rule keys, most frequent first (research/mul-ripple.md "
                                 "section 4; default the shipped src/mul_order.json). Keys not listed follow in the "
                                 "fixed order. Anything but the default needs --variant-name")
        parser.add_argument("--variant-name", default=None,
                            help="build a variant named GlyphCalc<NAME>-<style> (family 'GlyphCalc NAME') into "
                                 "--output-dir, so it never replaces a shipped font (run_all.sh --tiers-dir: Tiers)")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_raw_outline(glyph_name, qmark_style=constants.DEFAULT_QMARK_STYLE):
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
        if glyph_name == constants.GLYPH_QMARK_TAIL:
            return outlines.draw_contours(segment_glyphs.qmark_tail_contours(qmark_style))
        if glyph_name == inventory.GLYPH_OVERBAR:
            return outlines.draw_contours(outlines.overbar_contours())
        if glyph_name == constants.GLYPH_PENDING_CUT:
            return outlines.draw_contours(outlines.pending_cut_contours())
        if glyph_name == constants.GLYPH_HIDDEN_IGNORABLE:
            return outlines.draw_contours([])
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


def build_glyphs(glyph_specs, qmark_style=constants.DEFAULT_QMARK_STYLE):
    """Return the dict of TrueType glyph objects for the whole inventory.

    Args:
        glyph_specs: list of GlyphSpec.
        qmark_style: drawing of the `=?` mark in a qmark build (unused otherwise).
    """
    try:
        raw_glyphs = {spec.name: build_raw_outline(spec.name, qmark_style)
                      for spec in glyph_specs if spec.component is None}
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


def apply_no_names(font_path, glyph_specs, map_path):
    """Rewrite the saved font's post table as format 3 (no glyph names) and write its glyph-ID map.

    Every other table stays byte-identical to the format 2 build (v3-size B).

    Args:
        font_path: path of the saved TTF (rewritten in place).
        glyph_specs: list of GlyphSpec (the glyph order of the font).
        map_path: where the glyph-ID map goes (beside the display map).
    """
    try:
        font = TTFont(font_path)
        post_table = font[constants.TABLE_POST]
        post_table.formatType = constants.POST_FORMAT_NO_NAMES
        post_table.extraNames = []
        post_table.mapping = {}
        font.save(font_path)
        font.close()
        with open(map_path, "w", encoding="utf-8") as map_file:
            json.dump({constants.GLYPH_IDS_KEY: [spec.name for spec in glyph_specs]}, map_file, indent=0)
        return len(glyph_specs)
    except Exception as error:
        raise RuntimeError(f"apply_no_names({font_path}) failed: {error}") from error


def shared_post_table(header, glyph_names):
    """Return the bytes of a post format 2 table whose names may repeat (each string is stored once).

    Args:
        header: the first 32 bytes of the font's post table (version 2.0 header).
        glyph_names: one name per glyph ID; ".notdef" takes the standard index 0.
    """
    try:
        string_index = {}
        strings = []
        indexes = []
        for glyph_name in glyph_names:
            if glyph_name == constants.NOTDEF:
                indexes.append(0)
                continue
            if glyph_name not in string_index:
                string_index[glyph_name] = constants.POST_FIRST_STRING_INDEX + len(strings)
                strings.append(glyph_name.encode("ascii"))
            indexes.append(string_index[glyph_name])
        data = bytearray(header[:constants.POST_HEADER_BYTES])
        data += struct.pack(">H", len(glyph_names))
        data += struct.pack(f">{len(indexes)}H", *indexes)
        for encoded in strings:
            data += bytes([len(encoded)]) + encoded
        return bytes(data)
    except Exception as error:
        raise RuntimeError(f"shared_post_table failed: {error}") from error


def export_code_points(glyph_specs):
    """Return {internal name: code point} for every glyph the cmap does not reach: the character a Quartz-made PDF
    text layer should show for it (a typed character's state glyph: that character; anything else: U+0020).

    Args:
        glyph_specs: list of GlyphSpec.
    """
    try:
        cmap_glyphs = set(constants.CMAP_ENTRIES.values())
        code_points = {}
        for spec in glyph_specs:
            if spec.name in cmap_glyphs or spec.name == constants.NOTDEF:
                continue
            code_point = constants.EXPORT_FILLER_CODE_POINT
            if (not spec.is_result and len(spec.display) == 1
                    and ord(spec.display) in constants.CMAP_ENTRIES):
                code_point = ord(spec.display)
            code_points[spec.name] = code_point
        return code_points
    except Exception as error:
        raise RuntimeError(f"export_code_points failed: {error}") from error


def short_unique_names(glyph_specs):
    """Return the v3.1 post names by glyph ID (`--post-format unique`, research/RT8-names.md): cmap glyphs and
    .notdef keep their names; every other glyph is `uXXXX.<n>`, the AGL `u` form of the character it stands for and
    a decimal counter per character (u0020.1, u0020.2, ..., u0031.1, ...). Every name is distinct: Apple FontValidator
    rejects a repeated name, and PostScript output (Type 42 CharStrings keyed by name) draws the last glyph of a
    repeated name. The names carry no internal name, so the harness reads glyph IDs through the glyph-ID map.

    Args:
        glyph_specs: list of GlyphSpec (the glyph order of the font).
    """
    try:
        code_points = export_code_points(glyph_specs)
        counters = {}
        names = []
        for spec in glyph_specs:
            if spec.name not in code_points:
                names.append(spec.name)
                continue
            code_point = code_points[spec.name]
            counters[code_point] = counters.get(code_point, 0) + 1
            names.append(constants.short_glyph_name(code_point, counters[code_point]))
        if len(set(names)) != len(names):
            raise ValueError("a short unique name collides with another glyph's name")
        return names
    except Exception as error:
        raise RuntimeError(f"short_unique_names failed: {error}") from error


def apply_shared_names(font_path, glyph_specs, map_path, make_unique=False):
    """Rewrite the saved font's post table with SHARED export names and write its glyph-ID map (v3-size B).

    Same names as apply_export_names minus the `.<internal name>` suffix, so a text extractor that reads the
    part before the dot sees the same character; every other table stays byte-identical.

    Args:
        font_path: path of the saved TTF (rewritten in place).
        glyph_specs: list of GlyphSpec (the glyph order of the font).
        map_path: where the glyph-ID map goes (beside the display map).
        make_unique: True for `--post-format unique` (the shipped v3.1 form): short_unique_names.
    """
    try:
        renames = export_name_map(glyph_specs)
        font = TTFont(font_path)
        header = font.reader[constants.TABLE_POST][:constants.POST_HEADER_BYTES]
        shared = [renames[spec.name].split(constants.EXPORT_NAME_SEPARATOR)[0]
                  if spec.name in renames else spec.name for spec in glyph_specs]
        if make_unique:
            shared = short_unique_names(glyph_specs)
        raw_post = DefaultTable(constants.TABLE_POST)
        raw_post.data = shared_post_table(header, shared)
        font[constants.TABLE_POST] = raw_post
        font.save(font_path)
        font.close()
        with open(map_path, "w", encoding="utf-8") as map_file:
            json.dump({constants.GLYPH_IDS_KEY: [spec.name for spec in glyph_specs]}, map_file, indent=0)
        return len(renames)
    except Exception as error:
        raise RuntimeError(f"apply_shared_names({font_path}) failed: {error}") from error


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


def unwrap_subtables(lookup):
    """Return (lookup type, subtables) of a GSUB lookup with any Extension (type 7) wrapper removed.

    Args:
        lookup: a fontTools otTables.Lookup.
    """
    try:
        if lookup.LookupType != 7:
            return lookup.LookupType, list(lookup.SubTable)
        subtables = [subtable.ExtSubTable for subtable in lookup.SubTable]
        return lookup.SubTable[0].ExtensionLookupType, subtables
    except Exception as error:
        raise RuntimeError(f"unwrap_subtables failed: {error}") from error


def compiled_context_extent(gsub):
    """Return (longest backtrack, longest context) in glyphs over every compiled contextual rule.

    The context is backtrack + input + lookahead of one rule. Chaining contextual (type 6, formats 1-3) and
    reverse chaining (type 8) rules have a backtrack; contextual (type 5) rules only an input.

    Args:
        gsub: the compiled GSUB table (font["GSUB"].table).
    """
    try:
        longest_backtrack = 0
        longest_context = 0
        for lookup in gsub.LookupList.Lookup:
            lookup_type, subtables = unwrap_subtables(lookup)
            for subtable in subtables:
                extents = []
                if lookup_type == 8:
                    extents.append((subtable.BacktrackGlyphCount, 1 + subtable.LookAheadGlyphCount))
                elif lookup_type == 6 and subtable.Format == 3:
                    extents.append((subtable.BacktrackGlyphCount,
                                    subtable.InputGlyphCount + subtable.LookAheadGlyphCount))
                elif lookup_type == 6:
                    rule_sets = subtable.ChainSubRuleSet if subtable.Format == 1 else subtable.ChainSubClassSet
                    rule_attribute = "ChainSubRule" if subtable.Format == 1 else "ChainSubClassRule"
                    for rule_set in rule_sets or []:
                        for rule in getattr(rule_set, rule_attribute, None) or []:
                            extents.append((rule.BacktrackGlyphCount, rule.InputGlyphCount + rule.LookAheadGlyphCount))
                elif lookup_type == 5 and subtable.Format == 3:
                    extents.append((0, subtable.GlyphCount))
                for backtrack, rest in extents:
                    longest_backtrack = max(longest_backtrack, backtrack)
                    longest_context = max(longest_context, backtrack + rest)
        return longest_backtrack, longest_context
    except Exception as error:
        raise RuntimeError(f"compiled_context_extent failed: {error}") from error


def div_growth_ratio(max_digits, div_digits, dividend_digits, div_trim=False):
    """Return the CoreText growth (glyphs out / characters in) of a grid division with |B| = 2.

    Glyphs (display option (c)): A padded to N, the operator, |A| + F phase blocks of 5K+15 glyphs and
    N-|A| null slots, B padded to K, '=', N quotient rods, the point rod, F fraction rods and the marker
    rod (the ss02 layout has K+1 rods instead of F+2, never more).

    Args:
        max_digits: N.
        div_digits: K.
        dividend_digits: |A|.
        div_trim: the v3-compact trims: A is not padded (|A| glyphs, not N) and a block has no dividend
            glyph (5K+14).
    """
    try:
        block = 5 * div_digits + 15 - (1 if div_trim else 0)
        fraction = constants.KDIV_FRACTION_DIGITS
        a_glyphs = dividend_digits if div_trim else max_digits
        glyphs = (a_glyphs + 1 + (dividend_digits + fraction) * block + (max_digits - dividend_digits)
                  + div_digits + 1 + max_digits + fraction + 2)
        return round(glyphs / (dividend_digits + 1 + constants.KDIV_MIN_DIVISOR_DIGITS + 1), 2)
    except Exception as error:
        raise RuntimeError(f"div_growth_ratio failed: {error}") from error


def sized_growth_ratio(max_digits):
    """Return the worst CoreText growth of a divisor-sized build (grid-a): the larger of a 1-digit A over a 2-digit B
    (5 characters, K = 2 blocks of 24 glyphs, one spacer per final block) and a 1-digit A over a 3-digit B (6
    characters, K = 3 blocks of 29 glyphs). Neither B is padded.

    Args:
        max_digits: N.
    """
    try:
        fraction = constants.KDIV_FRACTION_DIGITS
        rods = max_digits + fraction + 2
        ratios = []
        for b_digits in (constants.KDIV_SMALL_DIGITS, constants.KDIV_SMALL_DIGITS + 1):
            block = 5 * b_digits + 14
            spacers = (1 + fraction) if b_digits == constants.KDIV_SMALL_DIGITS else 0
            glyphs = 1 + 1 + (1 + fraction) * block + spacers + (max_digits - 1) + b_digits + 1 + rods
            ratios.append(glyphs / (1 + 1 + b_digits + 1))
        return round(max(ratios), 2)
    except Exception as error:
        raise RuntimeError(f"sized_growth_ratio failed: {error}") from error


def load_mul_order(order_path):
    """Return the ripple MUL_CSA rule keys of an order file (a JSON list of strings), or None without a file.

    Args:
        order_path: path of the JSON file, or None (the fixed default order).
    """
    try:
        if order_path is None:
            return None
        with open(order_path, encoding="utf-8") as order_file:
            keys = json.load(order_file)
        if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
            raise ValueError(f"{order_path} is not a JSON list of rule keys")
        gsub_program.ordered_ripple_keys(keys)   # unknown keys, duplicates and the row0 constraint fail here
        return keys
    except Exception as error:
        raise RuntimeError(f"load_mul_order({order_path}) failed: {error}") from error


def effective_copy_null(div_digits, div_trim, copy_null):
    """Return the copy_null a build really uses: v32 without a trimmed grid (speed-copy needs the trim).

    Args:
        div_digits: K, or None.
        div_trim: the v3-compact trims.
        copy_null: constants.COPY_NULL_CHOICES.
    """
    try:
        return copy_null if (div_digits and div_trim) else constants.COPY_NULL_V32
    except Exception as error:
        raise RuntimeError(f"effective_copy_null failed: {error}") from error


def collect_statistics(font_path, writer, max_digits, addsub_digits, tier1_digits=None, qmark_style=None,
                       div_digits=None, div_trim=False, copy_null=constants.DEFAULT_COPY_NULL):
    """Read back the compiled font and return counts and sizes.

    Args:
        font_path: path of the saved TTF.
        writer: FeaWriter with per-lookup rule counts.
        max_digits: N (operand digits of x and /).
        addsub_digits: W (operand digits of + and -).
        tier1_digits: W1 of a tiered build (the default), or None (the single-frame variant).
        qmark_style: the `=?` drawing (one more top-level lookup, REVEAL_EQ), or None (no mark).
        div_digits: K of a grid build (the default, 2), or None (one-digit division only).
        div_trim: the v3-compact grid trims (growth formula).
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
        longest_backtrack, longest_context = compiled_context_extent(gsub)
        top_level = constants.top_level_lookups(tier1_digits, qmark_style, div_digits,
                                                effective_copy_null(div_digits, div_trim, copy_null))
        # The frame a short + / - expression gets: R rods (main) or the short tier's R1 rods (tiers).
        short_rods = chain_rods if tier1_digits is None else gsub_program.rod_count(tier1_digits)
        grid_statistics = {} if div_digits is None else div_serial.statistics(max_digits) if constants.serial_path() else {
            "growth_ratio_div_shortest": div_growth_ratio(max_digits, div_digits, 1, div_trim),
            "growth_ratio_div_widest": div_growth_ratio(max_digits, div_digits, max_digits, div_trim),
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
            # Measured on the compiled rules (FETCH_M's backtrack is the longest, R + M + 2 with R = W+F+1
            # rods; it was a formula giving R + M + 1 before v3.0).
            "longest_backtrack": longest_backtrack,
            "longest_context": longest_context,
            # CoreText growth of the shortest + expression `1+1=` (D29 cap 128x, target 64x): the
            # typed 4 glyphs, F+1 padding glyphs per operand, the sign slot, the top rod and R rods.
            "worst_growth_ratio_addsub": round(
                (4 + 2 * (constants.DEFAULT_FRACTION_DIGITS + 1) + 2 + short_rods) / 4, 2),
            constants.DISPLAY_KEY_TIER1_DIGITS: tier1_digits,
            constants.DISPLAY_KEY_DIV_DIGITS: div_digits,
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
            "glyph_ids": default_paths["glyph_ids"],
        }
        if output_dir is not None:
            paths = {key: os.path.join(output_dir, os.path.basename(path)) for key, path in paths.items()}
        return paths
    except Exception as error:
        raise RuntimeError(f"output_paths failed: {error}") from error


def variant_basename(style_name, variant_name):
    """Return the file base name of a variant font, e.g. GlyphCalcTiers-Regular.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
        variant_name: the variant's name (no spaces), e.g. constants.TIERS_FAMILY_SUFFIX.
    """
    try:
        return f"{constants.FAMILY_NAME}{variant_name}-{style_name}"
    except Exception as error:
        raise RuntimeError(f"variant_basename({style_name}) failed: {error}") from error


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


def write_layout(stats_path, glyph_layout, layout_plan):
    """Write the v4 layout side file (glyph_blocks.py) of a build with M or D glyphs: every tagged glyph's
    category, and the plan (laps, residues per category, fillers); remove a stale one otherwise.

    Args:
        stats_path: the build's stats path (the side file goes beside it).
        glyph_layout: the --glyph-layout mode.
        layout_plan: glyph_blocks.Plan, or None (natural order).
    """
    try:
        path = constants.layout_path(stats_path)
        categories = constants.LAYOUT_STATE["categories"]
        if not categories:
            if os.path.exists(path):
                os.remove(path)
            return None
        by_category = {}
        for name, category in sorted(categories.items()):
            by_category.setdefault(category, []).append(name)
        payload = {constants.LAYOUT_KEY_MODE: glyph_layout, constants.LAYOUT_KEY_CATEGORIES: by_category}
        if layout_plan is not None:
            payload[constants.LAYOUT_KEY_LAPS] = layout_plan.laps
            payload[constants.LAYOUT_KEY_RESIDUES] = layout_plan.counts
            payload[constants.LAYOUT_KEY_FILLERS] = layout_plan.fillers
        with open(path, "w", encoding="utf-8") as layout_file:
            json.dump(payload, layout_file, indent=1)
        return path
    except Exception as error:
        raise RuntimeError(f"write_layout({stats_path}) failed: {error}") from error


def build_font(max_digits=constants.DEFAULT_MAX_DIGITS, output_dir=None, use_colr=False,
               boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=constants.DEFAULT_ADDSUB_DIGITS,
               tier1_digits=constants.DEFAULT_TIER1_DIGITS, qmark_style=constants.DEFAULT_QMARK_STYLE,
               div_digits=constants.DEFAULT_DIV_DIGITS, variant_name=None, div_trim=constants.DEFAULT_DIV_TRIM,
               compact_gsub=constants.DEFAULT_COMPACT_GSUB, post_format=constants.DEFAULT_POST_FORMAT,
               div_grid=constants.DEFAULT_DIV_GRID,
               glyph_order_mode=constants.GLYPH_ORDER_INVENTORY, grid_order=constants.DEFAULT_GRID_ORDER,
               copy_null=constants.DEFAULT_COPY_NULL, mul_grid=constants.DEFAULT_MUL_GRID,
               mul_order_path=constants.DEFAULT_MUL_ORDER_PATH, glyph_layout=constants.DEFAULT_LAYOUT_MODE,
               div_path=constants.DEFAULT_DIV_PATH):
    """Build one font, its WOFF2 and side files; return a statistics dictionary.

    Args:
        max_digits: N, maximum digits per operand of x and /.
        addsub_digits: W, maximum digits per operand of + and -.
        output_dir: None for the default layout, else a single output directory.
        use_colr: add the COLRv0 ghost-8 result layers (LCD style).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT (left boundary rule of operand A).
        tier1_digits: W1 of the tiered + / - rods (D56, default 20), or None for v2's single frame.
        qmark_style: the `=?` drawing of a recognised '=' without a result (v3 item 2.8, D57, default
            stacked:D; constants.QMARK_STYLES), or None for v2.1's plain '='.
        div_digits: K, the most digits of a divisor on the division grid (v3 item 2.1, D58, default 2), or
            None for one-digit division only.
        variant_name: None for a shipped-name font (default engine and drawing only), else the variant's
            name: the font is GlyphCalc<variant_name>-<style> in output_dir, so it never replaces a shipped font.
        div_trim: the v3-compact grid trims (unpadded A, no dividend glyphs; default on since v3.1); ignored
            without a grid; off needs a variant name.
        compact_gsub: constants.COMPACT_CHOICES, the subtable merges of gsub_compact (default all; v3 is v3.1-v3.4's layout).
        glyph_order_mode: GLYPH_ORDER_INVENTORY (default) or GLYPH_ORDER_ADVANCE (experiment, needs output_dir).
        post_format: "unique" (default since v3.1: uXXXX.<n>, short_unique_names), "shared" (uniXXXX repeated,
            research only), "2" (v3.0's uniXXXX.<name> PDF export names) or "3" (no glyph names); all but "2"
            write the glyph-ID map.
        div_grid: constants.DIV_GRID_CHOICES; shared (the default since speed-dummy, research/speed-dummy.md) runs
            a 2-digit divisor inside the K = 3 lookups with a dummy top column (K = 3 with the trims, else uniform);
            uniform is v3.2; sized (grid-a, research/grid-a.md) runs a 2-digit divisor on K = 2 blocks. Anything but
            the default needs a variant name.
        grid_order: constants.GRID_ORDER_CHOICES, the order of KDIV_CASCADE's exclusive subtables (research/grid-b.md);
            anything but the default needs a variant name.
        copy_null: constants.COPY_NULL_CHOICES, how the grid's null slots are made (research/speed-copy.md);
            anything but the default needs a variant name.
        glyph_layout: constants.LAYOUT_MODES (v4, glyph_blocks.py): blocks (default) arranges the glyph IDs when a
            v4 lane tags glyphs; natural keeps the inventory order and needs output_dir (a test baseline).
        mul_grid: constants.MUL_GRID_CHOICES, how x multiplies: register (default, v4's running-total register,
            research/v4-mul-register.md), v3.4's ripple grid (research/mul-ripple.md) or v3.3's csa grid; csa needs
            a variant name, ripple does not (constants.MUL_GRID_SHIPPED_NAME: it rebuilds v3.4's fonts byte for
            byte, D67).
        mul_order_path: JSON list of ripple MUL_CSA rule keys (default constants.DEFAULT_MUL_ORDER_PATH, the shipped
            order), or None for the fixed default order; anything but the default needs a variant name.
        div_path: constants.DIV_PATH_CHOICES (D68): serial (default, v4) or grid (v4-merge80's K grid, byte for byte).
    """
    try:
        started = time.perf_counter()
        if div_path not in constants.DIV_PATH_CHOICES:
            raise ValueError(f"unknown --div-path {div_path!r}")
        constants.KDIV_PATH_STATE["path"] = div_path
        style_name = style_for(boundary_mode, use_colr)
        if div_digits is not None and div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
            raise ValueError(f"--div-digits must be 0 or at least {constants.KDIV_MIN_DIVISOR_DIGITS}")
        if div_digits is None:
            div_trim = False
        small_grid_ready = div_digits == constants.KDIV_SMALL_DIGITS + 1 and div_trim
        if div_grid == constants.DIV_GRID_SHARED and not small_grid_ready:
            # speed-dummy: the default shared grid needs K = 3 with the trims; any other grid build is uniform.
            div_grid = constants.DIV_GRID_UNIFORM
        if div_grid != constants.DEFAULT_DIV_GRID and small_grid_ready:
            if variant_name is None:
                raise ValueError("a non-default --div-grid needs --variant-name (it never makes a shipped-name font)")
        if div_grid == constants.DIV_GRID_SIZED and not small_grid_ready:
            raise ValueError("--div-grid sized needs --div-digits 3 and the trims")
        constants.KDIV_GRID_STATE["mode"] = div_grid
        constants.MUL_GRID_STATE["mode"] = mul_grid
        constants.MUL_GRID_STATE["order"] = load_mul_order(mul_order_path)
        constants.MUL_GRID_STATE["digits"] = max_digits
        if variant_name is None:
            if mul_grid not in constants.MUL_GRID_SHIPPED_NAME:
                raise ValueError("--mul-grid csa needs --variant-name (it never makes a shipped-name font)")
            if mul_order_path != constants.DEFAULT_MUL_ORDER_PATH:
                raise ValueError("a non-default --mul-order needs --variant-name (it never makes a shipped-name font)")
            if tier1_digits != constants.DEFAULT_TIER1_DIGITS:
                raise ValueError("a non-default --tier1-digits needs --variant-name (it never makes a shipped-name font)")
            if qmark_style != constants.DEFAULT_QMARK_STYLE:
                raise ValueError("a non-default --qmark needs --variant-name (it never makes a shipped-name font)")
            if div_digits != constants.DEFAULT_DIV_DIGITS:
                raise ValueError("a non-default --div-digits needs --variant-name (it never makes a shipped-name font)")
            if div_trim != constants.DEFAULT_DIV_TRIM:
                raise ValueError("--no-div-trim needs --variant-name (it never makes a shipped-name font)")
            if compact_gsub != constants.DEFAULT_COMPACT_GSUB:
                raise ValueError("a non-default --compact-gsub needs --variant-name (it never makes a shipped-name font)")
            if grid_order != constants.DEFAULT_GRID_ORDER:
                raise ValueError("a non-default --grid-order needs --variant-name (it never makes a shipped-name font)")
            if copy_null != constants.DEFAULT_COPY_NULL:
                raise ValueError("a non-default --copy-null needs --variant-name (it never makes a shipped-name font)")
            if post_format != constants.DEFAULT_POST_FORMAT:
                raise ValueError("a non-default --post-format needs --variant-name (it never makes a shipped-name font)")
            basename = constants.font_basename(style_name)
            family_base = constants.FAMILY_NAME
        else:
            if output_dir is None:
                raise ValueError("a --variant-name build needs --output-dir (it never replaces fonts/)")
            basename = variant_basename(style_name, variant_name)
            family_base = f"{constants.FAMILY_NAME} {variant_name}"
        family_name = family_base if style_name == constants.STYLE_REGULAR else f"{family_base} {style_name}"
        paths = output_paths(style_name, output_dir)
        if variant_name is not None:
            paths = {key: os.path.join(output_dir, os.path.basename(path).replace(constants.font_basename(style_name),
                                                                                  basename))
                     for key, path in paths.items()}
        for path in paths.values():
            os.makedirs(os.path.dirname(path), exist_ok=True)
        if glyph_layout != constants.DEFAULT_LAYOUT_MODE and output_dir is None:
            raise ValueError("--glyph-layout natural needs --output-dir (it never replaces fonts/)")
        constants.LAYOUT_STATE["mode"] = glyph_layout
        glyph_specs = inventory.build_inventory(max_digits, tier1_digits=tier1_digits, qmark=qmark_style,
                                                div_digits=div_digits, div_trim=div_trim)
        layout_plan = constants.LAYOUT_STATE["plan"]
        if glyph_order_mode == constants.GLYPH_ORDER_ADVANCE:
            if output_dir is None:
                raise ValueError("--glyph-order advance needs --output-dir (it never replaces fonts/)")
            glyph_specs = sorted(glyph_specs, key=lambda spec: spec.advance == 0 and spec.name != constants.NOTDEF)
        glyph_order = [spec.name for spec in glyph_specs]

        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_glyphs(glyph_specs, qmark_style or constants.DEFAULT_QMARK_STYLE))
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
            "description": constants.FONT_DESCRIPTION,
            "copyright": constants.FONT_COPYRIGHT,
            "manufacturer": constants.FONT_AUTHOR,
            "designer": constants.FONT_AUTHOR,
            "licenseDescription": constants.FONT_LICENSE_DESCRIPTION,
            "licenseInfoURL": constants.FONT_LICENSE_URL,
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT,
                         achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        builder.font["head"].fontRevision = constants.FONT_VERSION_NUMBER

        fea_text, writer = gsub_program.generate_fea(max_digits, boundary_mode, addsub_digits, tier1_digits,
                                                     qmark_style, div_digits, div_trim, grid_order, copy_null)
        with open(paths["fea"], "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB", "GDEF"])
        compile_seconds = time.perf_counter() - compile_started
        top_level_names = constants.top_level_lookups(tier1_digits, qmark_style, div_digits,
                                                      effective_copy_null(div_digits, div_trim, copy_null))
        if mul_grid == constants.MUL_GRID_REGISTER:
            # v4 (D67): fail on a silent format 3 fallback of feaLib in the register's class-context lookups.
            mul_register.check_compiled(builder.font, top_level_names, max_digits, check_budget=False)
        compacted = {}
        if compact_gsub != constants.COMPACT_OFF:
            kinds = {constants.COMPACT_ALL: gsub_compact.MERGE_KINDS,
                     constants.COMPACT_V3: gsub_compact.MERGE_KINDS_V3}.get(compact_gsub, (gsub_compact.MERGE_REVERSE,))
            compacted = gsub_compact.compact_gsub(builder.font, kinds)
        mul_subtables = None
        if mul_grid == constants.MUL_GRID_REGISTER:
            # v4 (D67): format 2 still, and the x lane inside constants.MULR_SUBTABLE_BUDGET (fails the build).
            mul_subtables = mul_register.check_compiled(builder.font, top_level_names, max_digits)
        wrapped_count = wrap_lookups_in_extension(builder.font)
        if boundary_mode == constants.BOUNDARY_STRICT:
            disable_rtl_scripts(builder.font)
        colr_layer_count = add_color_layers(builder.font, glyph_specs) if use_colr else 0
        builder.save(paths["ttf"])
        if post_format == constants.POST_FORMAT_ARGUMENT_NO_NAMES:
            export_named_count = 0
            apply_no_names(paths["ttf"], glyph_specs, paths["glyph_ids"])
        elif post_format in (constants.POST_FORMAT_ARGUMENT_SHARED, constants.POST_FORMAT_ARGUMENT_UNIQUE):
            export_named_count = apply_shared_names(paths["ttf"], glyph_specs, paths["glyph_ids"],
                                                    post_format == constants.POST_FORMAT_ARGUMENT_UNIQUE)
        elif os.path.exists(paths["glyph_ids"]):
            # A unique-name build must not leave a stale map behind (the harness would read IDs through it).
            os.remove(paths["glyph_ids"])
        else:
            export_named_count = apply_export_names(paths["ttf"], glyph_specs)

        woff2_font = TTFont(paths["ttf"])
        woff2_font.flavor = "woff2"
        woff2_font.save(paths["woff2"])

        display_map = {spec.name: spec.display for spec in glyph_specs}
        display_payload = {"max_digits": max_digits, "addsub_digits": addsub_digits,
                           "fraction_digits": constants.DEFAULT_FRACTION_DIGITS,
                           "chain_operands": constants.DEFAULT_CHAIN_OPERANDS,
                           "boundary": boundary_mode, "style": style_name,
                           constants.DIVISION_FORM_KEY: constants.DIVISION_FORM_DECIMAL,
                           "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                           "display": display_map}
        # Every build names its engine and lookup list (the test harness truncates fonts by it).
        display_payload[constants.DISPLAY_KEY_TIER1_DIGITS] = tier1_digits
        display_payload[constants.DISPLAY_KEY_DIV_DIGITS] = div_digits
        if div_trim:
            display_payload[constants.DISPLAY_KEY_DIV_TRIM] = True
        if div_grid != constants.DEFAULT_DIV_GRID:
            display_payload[constants.DISPLAY_KEY_DIV_GRID] = div_grid
        if div_digits and div_path == constants.DIV_PATH_SERIAL:
            display_payload[constants.DISPLAY_KEY_DIV_PATH] = div_path
        if mul_grid != constants.DEFAULT_MUL_GRID:
            display_payload[constants.DISPLAY_KEY_MUL_GRID] = mul_grid
        if compact_gsub != constants.COMPACT_OFF:
            display_payload[constants.DISPLAY_KEY_COMPACT_GSUB] = compact_gsub
        display_payload[constants.DISPLAY_KEY_POST_FORMAT] = post_format
        display_payload[constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS] = list(constants.top_level_lookups(
            tier1_digits, qmark_style, div_digits, effective_copy_null(div_digits, div_trim, copy_null)))
        if qmark_style:
            display_payload[constants.DISPLAY_KEY_QMARK] = True
            display_payload[constants.DISPLAY_KEY_QMARK_GLYPHS] = inventory.qmark_glyph_names(div_digits)
            display_payload[constants.DISPLAY_KEY_QMARK_STYLE] = qmark_style
            display_payload[constants.DISPLAY_KEY_QMARK_CELLS] = constants.QMARK_EXTRA_CELLS[qmark_style]
        with open(paths["display"], "w", encoding="utf-8") as display_file:
            json.dump(display_payload, display_file, indent=0, ensure_ascii=False)

        stats = collect_statistics(paths["ttf"], writer, max_digits, addsub_digits, tier1_digits, qmark_style,
                                   div_digits, div_trim, copy_null)
        if grid_order != constants.DEFAULT_GRID_ORDER:
            stats[constants.DISPLAY_KEY_GRID_ORDER] = grid_order
        if copy_null != constants.DEFAULT_COPY_NULL:
            stats[constants.DISPLAY_KEY_COPY_NULL] = copy_null
        stats[constants.DISPLAY_KEY_MUL_GRID] = mul_grid
        if mul_subtables is not None:
            stats[constants.DISPLAY_KEY_MUL_SUBTABLES] = mul_subtables
        if mul_grid == constants.MUL_GRID_RIPPLE:
            stats[constants.DISPLAY_KEY_MUL_ORDER] = gsub_program.ordered_ripple_keys(constants.MUL_GRID_STATE["order"])
        if compact_gsub != constants.COMPACT_OFF:
            stats[constants.DISPLAY_KEY_COMPACT_GSUB] = compact_gsub
            stats["subtables_saved_by_compaction"] = compacted
        if layout_plan is not None:
            # v4 glyph-ID layout (glyph_blocks.py): only a build with M or D glyphs has these keys.
            stats["layout_laps"] = layout_plan.laps
            stats["layout_residues"] = layout_plan.counts
            stats["layout_fillers"] = layout_plan.fillers
        elif constants.LAYOUT_STATE["categories"]:
            stats["layout_mode"] = glyph_layout
        if div_grid != constants.DIV_GRID_UNIFORM:
            stats[constants.DISPLAY_KEY_DIV_GRID] = div_grid
            if div_grid == constants.DIV_GRID_SIZED:
                stats["growth_ratio_div_shortest"] = sized_growth_ratio(max_digits)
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
        write_layout(paths["stats"], glyph_layout, layout_plan)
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
        tier1_digits = None if arguments.tier1_digits == constants.UNTIERED_TIER1_ARGUMENT else arguments.tier1_digits
        qmark_style = None if arguments.qmark == constants.QMARK_OFF else arguments.qmark
        div_digits = None if arguments.div_digits == constants.NO_DIV_GRID_ARGUMENT else arguments.div_digits
        for _style, boundary_mode, use_colr in variants:
            stats = build_font(arguments.max_digits, arguments.output_dir, use_colr=use_colr,
                               boundary_mode=boundary_mode, addsub_digits=arguments.addsub_digits,
                               tier1_digits=tier1_digits, qmark_style=qmark_style, div_digits=div_digits,
                               variant_name=arguments.variant_name, div_trim=arguments.div_trim,
                               compact_gsub=arguments.compact_gsub, post_format=arguments.post_format,
                               div_grid=arguments.div_grid,
                               glyph_order_mode=arguments.glyph_order, grid_order=arguments.grid_order,
                               copy_null=arguments.copy_null, mul_grid=arguments.mul_grid,
                               mul_order_path=arguments.mul_order, glyph_layout=arguments.glyph_layout,
                               div_path=arguments.div_path)
            summary_keys = ("style", "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes",
                            "ttf_bytes", "woff2_bytes", "colr_result_glyphs", "seconds_total")
            print(json.dumps({key: stats[key] for key in summary_keys}))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
