"""Audit: which register lookups walk a non-x line, and why (scratch, read-only, MEASURED)."""
import json
import sys
from collections import Counter

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/tests")
import uharfbuzz as hb
import testlib
from testlib import constants

ROOT = "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/"
OLD_IDS = "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/ripple2/GlyphCalc-Regular.glyphids.json"
SHIFTS = (4, 0, 6)
MASK_BITS = 64


def first_glyphs(font, lookup):
    """Return the set of glyph names a lookup can start on (its subtables' coverage)."""
    try:
        glyphs = set()
        for subtable in lookup.SubTable:
            if lookup.LookupType == 7:
                subtable = subtable.ExtSubTable
            kind = subtable.LookupType if hasattr(subtable, "LookupType") else lookup.LookupType
            if hasattr(subtable, "mapping"):
                glyphs |= set(subtable.mapping)
            elif hasattr(subtable, "Coverage") and subtable.Coverage is not None:
                glyphs |= set(subtable.Coverage.glyphs)
            elif hasattr(subtable, "alternates"):
                glyphs |= set(subtable.alternates)
            elif hasattr(subtable, "ligatures"):
                glyphs |= set(subtable.ligatures)
            elif getattr(subtable, "Format", None) == 3:
                cov = subtable.InputCoverage if hasattr(subtable, "InputCoverage") else subtable.Coverage
                glyphs |= set(cov[0].glyphs)
            else:
                raise ValueError(f"unknown subtable kind {kind}")
        return glyphs
    except Exception as error:
        raise RuntimeError(f"first_glyphs failed: {error}") from error


def digest(glyph_ids):
    """Return HarfBuzz 15's three digest masks for a set of glyph IDs."""
    try:
        masks = [0, 0, 0]
        for glyph_id in glyph_ids:
            for index, shift in enumerate(SHIFTS):
                masks[index] |= 1 << ((glyph_id >> shift) & (MASK_BITS - 1))
        return masks
    except Exception as error:
        raise RuntimeError(f"digest failed: {error}") from error


def main():
    """Shape the lines, list the walking register lookups, split their coverage F / M."""
    try:
        style = "Regular"
        paths = constants.font_paths(style)
        top, tier = testlib.build_options(paths["display_map"])
        font_tt = testlib.open_font(paths["ttf"])
        table = font_tt["GSUB"].table
        indexes = set()
        for record in table.FeatureList.FeatureRecord:
            if record.FeatureTag in ("rlig",) + constants.DISPLAY_FEATURE_TAGS:
                indexes |= set(record.Feature.LookupListIndex)
        names = dict(zip(sorted(indexes), top))
        order = font_tt.getGlyphOrder()
        gid = {name: index for index, name in enumerate(order)}
        source = json.load(open(ROOT + "build/GlyphCalc-Regular.glyphids.json"))["glyph_names_by_id"]
        old = set(json.load(open(OLD_IDS))["glyph_names_by_id"])
        new_glyphs = {index for index, name in enumerate(source) if name not in old}
        hb_font = hb.Font(hb.Face(hb.Blob.from_file_path(paths["ttf"])))
        lines = sys.argv[1:] or ["129+871="]
        report = {}
        for line in lines:
            buffer = hb.Buffer()
            buffer.add_str(line)
            buffer.guess_segment_properties()
            events = []
            state = {}

            def on_message(message):
                """Record each lookup start with the buffer's glyphs, and each digest skip."""
                try:
                    parts = message.split()
                    if message.startswith("start lookup"):
                        state["ids"] = [info.codepoint for info in buffer.glyph_infos]
                        events.append(["start", int(parts[2]), state["ids"]])
                    elif message.startswith("skipped lookup"):
                        events.append(["skip", int(parts[2]), None])
                    return True
                except Exception:
                    return True

            buffer.set_message_func(on_message)
            hb.shape(hb_font, buffer)
            skipped = {event[1] for event in events if event[0] == "skip"}
            started = [(event[1], event[2]) for event in events if event[0] == "start"]
            walkers = [(index, ids) for index, ids in started if index not in skipped]
            reg = [(index, ids) for index, ids in walkers if names.get(index, "").startswith("MUL_")]
            print(f"\n{line}: started {len(started)}, skipped {len(skipped)}, walked {len(walkers)}, register lookups walking {len(reg)}")
            history = {}
            seen = set()
            for index, ids in started:
                seen |= set(ids)
                history[index] = set(seen)
            for index, ids in reg:
                union = history[index]
                cover_ids = {gid[name] for name in first_glyphs(font_tt, table.LookupList.Lookup[index])}
                blocks = {g >> 6 & 63 for g in cover_ids}
                colliders = sorted(g for g in union if (g >> 6) & 63 in blocks)
                print(f"  {names[index]}: cumulative buffer glyphs {len(union)}; cover's shift-6 blocks {sorted(blocks)}; "
                      f"buffer glyphs on those blocks: {Counter(source[g].rstrip('0123456789_') for g in colliders)} ids {colliders[:8]}")
                break
            for index, ids in reg:
                lookup = table.LookupList.Lookup[index]
                cover = {gid[name] for name in first_glyphs(font_tt, lookup)}
                m_part = sorted(cover & new_glyphs)
                f_part = sorted(cover - new_glyphs)
                present = sorted(set(ids) & cover)
                buffer_masks = digest(set(ids))
                lookup_masks = digest(cover)
                filters = ["hit" if buffer_masks[k] & lookup_masks[k] else "miss" for k in range(3)]
                f_names = Counter(source[g].rstrip("0123456789_") for g in f_part)
                print(f"  {index:3} {names[index]:14} cover {len(cover):5}: M {len(m_part):5}, F {len(f_part):4} {dict(f_names)}; "
                      f"cover glyphs in buffer {[source[g] for g in present][:6]}; filters(4,0,6) {filters}")
            print("  buffer glyphs at the last lookup:", Counter(source[g].rstrip("0123456789_") for g in started[-1][1]))
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
