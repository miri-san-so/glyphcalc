"""Build stress-test fonts (many lookups / glyphs / big GSUB) on top of the probe font."""
import sys
import time
from fontTools.ttLib import TTFont
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import build_probe  # noqa: E402


def build_many_lookups(output_path, lookup_count, rules_per_lookup):
    """Probe font plus lookup_count extra chain lookups (each with rules_per_lookup non-matching rules) placed BEFORE the probe lookups."""
    try:
        font = TTFont("fonts/probe-calt.ttf")
        del font["GSUB"]
        lines = ["lookup NOOP_TARGET { sub marker by marker; } NOOP_TARGET;"]
        digit_names = build_probe.DIGIT_NAMES
        for lookup_index in range(lookup_count):
            lines.append(f"lookup STRESS_{lookup_index} {{")
            for rule_index in range(rules_per_lookup):
                first = digit_names[(lookup_index + rule_index) % 10]
                second = digit_names[(lookup_index * 7 + rule_index * 3) % 10]
                lines.append(f"    sub {first} {second} marker' lookup NOOP_TARGET;")
            lines.append(f"}} STRESS_{lookup_index};")
        feature_lines = ["feature calt {"] + [f"    lookup STRESS_{index};" for index in range(lookup_count)] + ["} calt;"]
        code = "\n".join(lines) + "\n" + "\n".join(feature_lines) + "\n" + build_probe.build_feature_code("calt", False, True)
        started = time.time()
        addOpenTypeFeaturesFromString(font, code)
        font["name"].setName(output_path.split("/")[-1][:-4], 1, 3, 1, 0x409)
        font.save(output_path)
        reloaded = TTFont(output_path)
        gsub = reloaded["GSUB"].table
        print(output_path, "lookups", len(gsub.LookupList.Lookup), "ext", sum(1 for lookup in gsub.LookupList.Lookup if lookup.LookupType == 7),
              "GSUB bytes", len(reloaded.getTableData("GSUB")), f"{time.time() - started:.1f}s")
    except Exception as error:
        print("build_many_lookups failed", output_path, error)


def build_many_glyphs(output_path, extra_glyph_count):
    """Probe font plus extra_glyph_count empty glyphs, all referenced by one big single-substitution lookup (not applied)."""
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        source = TTFont("fonts/probe-calt.ttf")
        glyph_order = source.getGlyphOrder() + [f"g{index:05d}" for index in range(extra_glyph_count)]
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(source.getBestCmap())
        glyf_table = source["glyf"]
        empty_glyph = TTGlyphPen(None).glyph()
        builder.setupGlyf({name: (glyf_table[name] if name in glyf_table.glyphs else empty_glyph) for name in glyph_order})
        builder.setupHorizontalMetrics({name: source["hmtx"].metrics.get(name, (600, 0)) for name in glyph_order})
        builder.setupHorizontalHeader(ascent=1000, descent=-250)
        builder.setupNameTable({"familyName": output_path.split("/")[-1][:-4], "styleName": "Regular"})
        builder.setupOS2(sTypoAscender=1000, sTypoDescender=-250, usWinAscent=1000, usWinDescent=250)
        builder.setupPost()
        rule_list = []
        for index in range(extra_glyph_count):
            if index and index % 4000 == 0:
                rule_list.append("subtable;")
            rule_list.append(f"sub g{index:05d} by g{(index * 7919 + 1) % extra_glyph_count:05d};")
        big_lookup = "lookup BIG { " + " ".join(rule_list) + " } BIG;"
        code = big_lookup + "\nlookup NEVER { sub marker g00000' lookup BIG; } NEVER;\nfeature calt { lookup NEVER; } calt;\n" + build_probe.build_feature_code("calt", False, True)
        addOpenTypeFeaturesFromString(builder.font, code)
        builder.save(output_path)
        reloaded = TTFont(output_path)
        print(output_path, "glyphs", len(reloaded.getGlyphOrder()), "GSUB bytes", len(reloaded.getTableData("GSUB")))
    except Exception as error:
        print("build_many_glyphs failed", output_path, error)


def build_deep_nesting(output_path, depth):
    """Chain lookups that call each other depth levels deep, ending in the probe insertion."""
    try:
        font = TTFont("fonts/probe-calt.ttf")
        del font["GSUB"]
        lines = ["lookup NEST_0 { sub equal by equal marker marker marker; } NEST_0;"]
        for level in range(1, depth + 1):
            lines.append(f"lookup NEST_{level} {{ sub equal' lookup NEST_{level - 1}; }} NEST_{level};")
        lines.append(f"feature calt {{ lookup NEST_{depth}; }} calt;")
        addOpenTypeFeaturesFromString(font, "\n".join(lines))
        font["name"].setName(output_path.split("/")[-1][:-4], 1, 3, 1, 0x409)
        font.save(output_path)
        print(output_path, "depth", depth)
    except Exception as error:
        print("build_deep_nesting failed", output_path, error)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "lookups":
        build_many_lookups(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    elif mode == "glyphs":
        build_many_glyphs(sys.argv[2], int(sys.argv[3]))
    elif mode == "nest":
        build_deep_nesting(sys.argv[2], int(sys.argv[3]))
