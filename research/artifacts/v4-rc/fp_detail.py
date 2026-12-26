"""Break subtable false passes down by lookup name and glyph name (scratch, emulated)."""
import collections
import json
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
import digest_sim
import false_pass
from fontTools.ttLib import TTFont


def detail(directory, lines, style="Regular"):
    """Return {line: Counter((lookup, glyph) -> subtable false passes)} counting glyphs outside each subtable's coverage."""
    try:
        ttf = f"{directory}/GlyphCalc-{style}.ttf"
        ids = f"{directory}/GlyphCalc-{style}.glyphids.json"
        font = TTFont(ttf)
        order = {name: index for index, name in enumerate(font.getGlyphOrder())}
        source = json.load(open(ids))["glyph_names_by_id"]
        table = font["GSUB"].table
        names = list(json.load(open(f"{directory}/GlyphCalc-{style}.stats.json"))["rule_counts_top_level"])
        indexes = sorted({index for record in table.FeatureList.FeatureRecord for index in record.Feature.LookupListIndex})
        label_of = dict(zip(indexes, names))
        cache = {}
        result = {}
        for line, events in false_pass.buffers(ttf, ids, lines).items():
            counter = collections.Counter()
            for lookup_index, glyphs, skipped in events:
                if skipped:
                    continue
                if lookup_index not in cache:
                    lookup = table.LookupList.Lookup[lookup_index]
                    subs = [{order[name] for name in cover} for cover in false_pass.subtable_covers(font, lookup)]
                    union = set().union(*subs) if subs else set()
                    cache[lookup_index] = (digest_sim.digest_of(union), union, [(digest_sim.digest_of(sub), sub) for sub in subs])
                masks, union, subs = cache[lookup_index]
                for glyph in glyphs:
                    if glyph in union or not false_pass.may_have(masks, glyph):
                        continue
                    hits = sum(1 for sub_masks, sub in subs if false_pass.may_have(sub_masks, glyph))
                    if hits:
                        counter[(label_of.get(lookup_index, str(lookup_index)), source[glyph])] += hits
            result[line] = counter
        return result
    except Exception as error:
        raise RuntimeError(f"detail failed: {error}") from error


if __name__ == "__main__":
    for line, counter in detail(sys.argv[1], sys.argv[2:]).items():
        by_glyph = collections.Counter()
        by_lookup = collections.Counter()
        for (lookup, glyph), value in counter.items():
            by_glyph[glyph] += value
            by_lookup[lookup] += value
        print(line[:16], sum(counter.values()), "glyphs", by_glyph.most_common(8), "lookups", by_lookup.most_common(8))
