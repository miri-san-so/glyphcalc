"""Emulate HarfBuzz's per-glyph digest checks inside walked lookups (scratch).

For each walked lookup and each glyph in the buffer at its start: the glyph passes the lookup's digest but is not in its
coverage (a false pass, which costs one coverage search per subtable whose digest it also passes).
"""
import json
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
import digest_sim
import walkers
import uharfbuzz as hb
from fontTools.ttLib import TTFont


def may_have(masks, glyph_id):
    """Return True when the three masks may hold glyph_id."""
    return all(masks[k] >> ((glyph_id >> shift) & 63) & 1 for k, shift in enumerate(digest_sim.SHIFTS))


def subtable_covers(font, lookup):
    """Return a list of first-glyph name sets, one per subtable."""
    result = []
    for subtable in lookup.SubTable:
        class Fake:
            LookupType = lookup.LookupType
            SubTable = [subtable]
        result.append(walkers.first_glyphs(font, Fake))
    return result


def buffers(ttf, ids, lines):
    """Return {line: [(lookup, [buffer glyph ids])]} at each lookup start, and skipped flags."""
    source = json.load(open(ids))["glyph_names_by_id"]
    font = hb.Font(hb.Face(hb.Blob.from_file_path(ttf)))
    result = {}
    for line in lines:
        buffer = hb.Buffer()
        buffer.add_str(line)
        buffer.guess_segment_properties()
        events = []

        def on_message(message):
            parts = message.split()
            if message.startswith("start lookup"):
                events.append([int(parts[2]), [info.codepoint for info in buffer.glyph_infos], False])
            elif message.startswith("skipped lookup"):
                events[-1][2] = True
            return True

        buffer.set_message_func(on_message)
        hb.shape(font, buffer)
        result[line] = events
    return result


def cost(ttf, ids, lines):
    """Return {line: (lookup false passes, subtable false passes)}."""
    font = TTFont(ttf)
    order = {name: index for index, name in enumerate(font.getGlyphOrder())}
    table = font["GSUB"].table
    cache = {}
    result = {}
    for line, events in buffers(ttf, ids, lines).items():
        lookup_false = 0
        subtable_false = 0
        for lookup_index, glyphs, skipped in events:
            if skipped:
                continue
            if lookup_index not in cache:
                lookup = table.LookupList.Lookup[lookup_index]
                subs = [{order[name] for name in cover} for cover in subtable_covers(font, lookup)]
                union = set().union(*subs) if subs else set()
                cache[lookup_index] = (digest_sim.digest_of(union), union,
                                       [(digest_sim.digest_of(sub), sub) for sub in subs])
            masks, union, subs = cache[lookup_index]
            for glyph in glyphs:
                if glyph in union or not may_have(masks, glyph):
                    continue
                lookup_false += 1
                subtable_false += sum(1 for sub_masks, sub in subs if may_have(sub_masks, glyph))
        result[line] = (lookup_false, subtable_false)
    return result


if __name__ == "__main__":
    lines = sys.argv[3:]
    for label, directory in (("base", sys.argv[1]), ("cand", sys.argv[2])):
        values = cost(f"{directory}/GlyphCalc-Regular.ttf", f"{directory}/GlyphCalc-Regular.glyphids.json", lines)
        print(label, values)
