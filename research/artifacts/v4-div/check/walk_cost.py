"""ESTIMATE the GSUB sanitizer work of one walk: the compiled size of each lookup on its own (shared subtable bodies
count once per lookup that lists them, as HarfBuzz's sanitizer charges them), against the GSUB size; by family."""
import copy
import json
import re
import sys
from collections import defaultdict

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables


def lookup_size(font, lookup):
    """Return the compiled size of a GSUB holding only this lookup (empty script and feature lists)."""
    try:
        table = otTables.GSUB()
        table.Version = 0x00010000
        table.ScriptList = otTables.ScriptList()
        table.ScriptList.ScriptRecord = []
        table.ScriptList.ScriptCount = 0
        table.FeatureList = otTables.FeatureList()
        table.FeatureList.FeatureRecord = []
        table.FeatureList.FeatureCount = 0
        table.LookupList = otTables.LookupList()
        table.LookupList.Lookup = [lookup]
        table.LookupList.LookupCount = 1
        wrapper = newTable("GSUB")
        wrapper.table = table
        return len(wrapper.compile(font)) - 30
    except Exception as error:
        raise RuntimeError(f"lookup_size failed: {error}") from error


def main():
    """Print per-family estimated work."""
    try:
        font = TTFont(sys.argv[1])
        names = json.load(open(sys.argv[2]))["top_level_lookups"]
        lookups = font["GSUB"].table.LookupList.Lookup
        feature_indexes = sorted({index for record in font["GSUB"].table.FeatureList.FeatureRecord
                                  for index in record.Feature.LookupListIndex})
        name_of = dict(zip(feature_indexes, names))
        families = defaultdict(int)
        total = 0
        for index, lookup in enumerate(lookups):
            size = lookup_size(font, lookup)
            family = re.sub(r"\d+(_\d+)?$", "", name_of.get(index, "nested"))
            if family == "KS_RIPPLE":
                family += name_of[index][-2:]
            families[family] += size
            total += size
        gsub = len(font.reader["GSUB"])
        print("GSUB bytes", gsub, "walk work ESTIMATE", total, "ratio", round(total / gsub, 2),
              "walks in 64x budget", round(64 * gsub / total, 1))
        for family, size in sorted(families.items(), key=lambda item: -item[1])[:16]:
            print(f"  {family:22} {size:>10}")
    except Exception as error:
        raise RuntimeError(f"walk_cost failed: {error}") from error


if __name__ == "__main__":
    main()
