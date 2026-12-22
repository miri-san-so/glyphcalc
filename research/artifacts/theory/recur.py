"""Probe self-recursive chain lookups in HarfBuzz: depth limit and what happens when it is exceeded."""
from fontTools.ttLib import TTFont
from common import build_font, shape, BASE_CMAP

GLYPHS = [f"d{i}" for i in range(10)] + ["plus", "minus", "times", "equal", "space", "period"]


def main():
    """Build a font where REC rewrites d1->d2 and recurses one glyph to the right; then a later lookup d5->d6."""
    try:
        fea = """
lookup ONE { sub d1 by d2; } ONE;
lookup REC { sub d1' lookup ONE d1' lookup ONE; } REC;
lookup LATER { sub d5 by d6; } LATER;
feature calt { lookup REC; lookup LATER; } calt;
"""
        build_font("rec.ttf", GLYPHS, BASE_CMAP, fea)
        font = TTFont("rec.ttf")
        lookups = font["GSUB"].table.LookupList.Lookup
        rec_index = 1
        for subtable in lookups[rec_index].SubTable:
            for rule_set in (getattr(subtable, "ChainSubRuleSet", None) or []):
                for rule in rule_set.ChainSubRule:
                    rule.SubstLookupRecord[1].LookupListIndex = rec_index
            if hasattr(subtable, "SubstLookupRecord"):
                subtable.SubstLookupRecord[1].LookupListIndex = rec_index
        font.save("rec2.ttf")
        for count in (10, 63, 64, 65, 66, 70, 200):
            out = shape("rec2.ttf", "1" * count + "5")
            print(count, "d2:", out.count("d2"), "d1:", out.count("d1"), "last:", out[-1])
    except Exception as error:
        print("error", error)
        raise


if __name__ == "__main__":
    main()
