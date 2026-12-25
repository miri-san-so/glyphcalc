"""Offline: per-glyph digest false passes (subtable checks) for candidate glyph orders (scratch, emulated)."""
import json
import pickle
import re
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/src")
import digest_sim
import false_pass
import glyph_blocks
from fontTools.ttLib import TTFont

NATURAL = "/private/tmp/claude-501/s/017868631822/scratchpad/v4/layout/mul-natural"
BLOCKS = "/private/tmp/claude-501/s/017868631822/scratchpad/v4/layout/mul-blocks"
LINES = ["7*5=", "9999\u00d799=", "12345678901234567890\u00d798765432109876543210=", "37\u00d7123=",
         "129+871=", "1000/37=", "17/5=", "1.5+2=", "3/2=", "123/45="]


def load():
    """Return (natural source names, layout json of the blocks build, events, subtable covers by lookup)."""
    ttf = f"{NATURAL}/GlyphCalc-Regular.ttf"
    ids = f"{NATURAL}/GlyphCalc-Regular.glyphids.json"
    source = json.load(open(ids))["glyph_names_by_id"]
    font = TTFont(ttf)
    to_source = {name: source[index] for index, name in enumerate(font.getGlyphOrder())}
    table = font["GSUB"].table
    events = false_pass.buffers(ttf, ids, LINES)
    events = {line: [(lk, [source[g] for g in glyphs]) for lk, glyphs, _ in ev] for line, ev in events.items()}
    covers = {}
    for ev in events.values():
        for lk, _ in ev:
            if lk not in covers:
                covers[lk] = [{to_source[n] for n in c} for c in false_pass.subtable_covers(font, table.LookupList.Lookup[lk])]
    return source, events, covers


def evaluate(order, events, covers):
    """Return {line: (walked lookups, subtable false passes)} for a glyph order (names, fillers allowed)."""
    ids = {name: index for index, name in enumerate(order)}
    cache = {}
    result = {}
    for line, ev in events.items():
        seen = set()
        walked = 0
        false = 0
        for lk, glyphs in ev:
            seen.update(ids[name] for name in glyphs)
            if lk not in cache:
                subs = [{ids[n] for n in c} for c in covers[lk]]
                union = set().union(*subs) if subs else set()
                cache[lk] = (digest_sim.digest_of(union), union, [digest_sim.digest_of(s) for s in subs])
            masks, union, sub_masks = cache[lk]
            buffer_masks = digest_sim.digest_of(seen, ranges=False)
            if any(not (masks[k] & buffer_masks[k]) for k in range(3)):
                continue
            walked += 1
            for name in glyphs:
                glyph = ids[name]
                if glyph in union or not false_pass.may_have(masks, glyph):
                    continue
                false += sum(1 for m in sub_masks if false_pass.may_have(m, glyph))
        result[line] = (walked, false)
    return result


if __name__ == "__main__":
    source, events, covers = load()
    layout = json.load(open(f"{BLOCKS}/GlyphCalc-Regular.layout.json"))
    pickle.dump((source, events, covers, layout), open("split-input.pkl", "wb"))
    print("saved", len(source))
