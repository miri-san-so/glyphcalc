"""Test 5d: explicit shared nested lookups -> byte-identical chain subtables; check raw offset sharing."""
import struct
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from fontTools.ttLib import TTFont
from hbtest import build_font, shape_cli, run_length_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
STATE_COUNT = 30
STATE_GLYPHS = [f"s{index}" for index in range(STATE_COUNT)]
CMAP = {ord("a") + index: f"s{index}" for index in range(STATE_COUNT)}
ALL_STATES = "[" + " ".join(STATE_GLYPHS) + "]"


def shared_setter_lookups():
    """Return feaLib code defining one 'set to sK' Type 1 lookup per state glyph (shared by all passes).

    Returns:
        feaLib source string.
    """
    try:
        return "".join(f"lookup SET_s{index} {{ sub {ALL_STATES} by s{index}; }} SET_s{index};\n"
                       for index in range(STATE_COUNT))
    except Exception as error:
        raise RuntimeError(f"could not build setters: {error}") from error


def pass_lookup(lookup_name):
    """Return feaLib code for one ~300-rule pass that calls shared setter lookups.

    Args:
        lookup_name: lookup label.

    Returns:
        feaLib lookup block string.
    """
    try:
        rules = [f"  sub s{left} s{current}' lookup SET_s{(left + current) % STATE_COUNT};"
                 for left in range(10) for current in range(STATE_COUNT)]
        return f"lookup {lookup_name} {{\n" + "\n".join(rules) + f"\n}} {lookup_name};\n"
    except Exception as error:
        raise RuntimeError(f"could not build pass: {error}") from error


def unique_subtable_offsets(font_path):
    """Parse raw GSUB bytes and count unique absolute subtable offsets across lookups.

    Args:
        font_path: font file path.

    Returns:
        (lookup_count, total_subtable_refs, unique_subtable_offsets)
    """
    try:
        font = TTFont(font_path)
        raw = font.reader["GSUB"]
        lookup_list_offset = struct.unpack(">H", raw[8:10])[0]
        lookup_count = struct.unpack(">H", raw[lookup_list_offset:lookup_list_offset + 2])[0]
        absolute_offsets = []
        for lookup_number in range(lookup_count):
            entry = lookup_list_offset + 2 + 2 * lookup_number
            lookup_offset = lookup_list_offset + struct.unpack(">H", raw[entry:entry + 2])[0]
            subtable_count = struct.unpack(">H", raw[lookup_offset + 4:lookup_offset + 6])[0]
            for subtable_number in range(subtable_count):
                position = lookup_offset + 6 + 2 * subtable_number
                absolute_offsets.append(lookup_offset + struct.unpack(">H", raw[position:position + 2])[0])
        return lookup_count, len(absolute_offsets), len(set(absolute_offsets))
    except Exception as error:
        raise RuntimeError(f"could not parse GSUB: {error}") from error


for copy_count in [1, 10, 100, 1000]:
    code = ("languagesystem DFLT dflt;\n" + shared_setter_lookups()
            + "".join(pass_lookup(f"PASS{index}") for index in range(copy_count))
            + "feature rlig {\n" + "".join(f"  lookup PASS{index};\n" for index in range(copy_count)) + "} rlig;\n")
    path = f"{FONT_DIR}/t5d_shared_{copy_count}.ttf"
    stats = build_font(STATE_GLYPHS, CMAP, code, path)
    font = TTFont(path)
    lookups, refs, unique = unique_subtable_offsets(path)
    print(f"copies={copy_count:4d}: GSUB={len(font.reader['GSUB'])} bytes lookups={lookups} "
          f"subtable refs={refs} unique subtable offsets={unique} fea={stats['fea_seconds']:.1f}s save={stats['save_seconds']:.1f}s")
    print("   shaping 'ab' ->", run_length_string(shape_cli(path, "ab")))
