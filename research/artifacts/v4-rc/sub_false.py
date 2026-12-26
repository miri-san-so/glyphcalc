"""Count per-glyph subtable digest false passes inside walked lookups, covered glyphs included (scratch)."""
import json
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
import digest_sim
import false_pass
from fontTools.ttLib import TTFont


def subtable_false(directory, lines):
    """Return {line: {lookup name: subtable false passes}} for the Regular font of directory."""
    try:
        ttf = f"{directory}/GlyphCalc-Regular.ttf"
        ids = f"{directory}/GlyphCalc-Regular.glyphids.json"
        font = TTFont(ttf)
        order = {name: index for index, name in enumerate(font.getGlyphOrder())}
        table = font["GSUB"].table
        names = list(json.load(open(f"{directory}/GlyphCalc-Regular.stats.json"))["rule_counts_top_level"])
        indexes = sorted({index for record in table.FeatureList.FeatureRecord for index in record.Feature.LookupListIndex})
        label_of = dict(zip(indexes, names))
        cache = {}
        result = {}
        for line, events in false_pass.buffers(ttf, ids, lines).items():
            counts = {}
            for lookup_index, glyphs, skipped in events:
                if skipped:
                    continue
                if lookup_index not in cache:
                    lookup = table.LookupList.Lookup[lookup_index]
                    subs = [{order[name] for name in cover} for cover in false_pass.subtable_covers(font, lookup)]
                    cache[lookup_index] = [(digest_sim.digest_of(sub), sub) for sub in subs]
                total = 0
                for glyph in glyphs:
                    total += sum(1 for masks, sub in cache[lookup_index] if glyph not in sub and false_pass.may_have(masks, glyph))
                name = label_of.get(lookup_index, str(lookup_index))
                counts[name] = counts.get(name, 0) + total
            result[line] = counts
        return result
    except Exception as error:
        raise RuntimeError(f"subtable_false failed: {error}") from error


if __name__ == "__main__":
    texts = sys.argv[2:]
    for directory in sys.argv[1].split(","):
        print(directory.rsplit("/", 1)[-1], {line[:12]: value for line, value in subtable_false(directory, texts).items()})
