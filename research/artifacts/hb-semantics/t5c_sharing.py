"""Test 5c: does fontTools share identical subtables between distinct lookups (file-size impact)?"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from fontTools.ttLib import TTFont
from hbtest import build_font, shape_cli, run_length_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
STATE_COUNT = 30
STATE_GLYPHS = [f"s{index}" for index in range(STATE_COUNT)]
CMAP = {ord("a") + index: f"s{index}" for index in range(STATE_COUNT)}


def transducer_lookup(lookup_name, shift):
    """Return feaLib code for one ~300-rule left-to-right transducer pass.

    Args:
        lookup_name: lookup label.
        shift: integer mixed into the output mapping so copies can be made distinct.

    Returns:
        feaLib lookup block string.
    """
    try:
        rules = []
        for left_index in range(10):
            for current_index in range(STATE_COUNT):
                output_index = (left_index + current_index + shift) % STATE_COUNT
                rules.append(f"  sub s{left_index} s{current_index}' by s{output_index};")
        return f"lookup {lookup_name} {{\n" + "\n".join(rules) + f"\n}} {lookup_name};\n"
    except Exception as error:
        raise RuntimeError(f"could not build lookup: {error}") from error


for copy_count in [1, 10, 100]:
    for mode in ["identical", "distinct"]:
        lookups = "".join(transducer_lookup(f"PASS{index}", 0 if mode == "identical" else index)
                          for index in range(copy_count))
        feature = "feature rlig {\n" + "".join(f"  lookup PASS{index};\n" for index in range(copy_count)) + "} rlig;\n"
        path = f"{FONT_DIR}/t5c_{mode}_{copy_count}.ttf"
        stats = build_font(STATE_GLYPHS, CMAP, "languagesystem DFLT dflt;\n" + lookups + feature, path)
        font = TTFont(path)
        gsub_size = len(font.reader["GSUB"])
        lookup_list = font["GSUB"].table.LookupList.Lookup
        print(f"{mode:9s} copies={copy_count:3d}: lookups={len(lookup_list)} GSUB={gsub_size} bytes "
              f"file={stats['file_size']} fea={stats['fea_seconds']:.2f}s save={stats['save_seconds']:.2f}s "
              f"first-lookup subtable formats={[sub.Format for sub in lookup_list[0].SubTable]}")
