"""Emulate HarfBuzz's lookup-skip digest test for a candidate glyph order (scratch, MEASURED / emulated).

trace(font_dir, lines): shape each line on the real font, record per lookup start the buffer's glyph names, and
the lookups HarfBuzz skipped. simulate(trace, covers, new_ids): the skips a font with glyph IDs new_ids would get.
"""
import json
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
import uharfbuzz as hb
from fontTools.ttLib import TTFont
import walkers

SHIFTS = (4, 0, 6)
MASK_BITS = 64
ALL_BITS = (1 << MASK_BITS) - 1


def add_run(masks, first, last):
    """Add the IDs first..last to three digest masks the way hb_set_digest_t.add_range does."""
    try:
        for index, shift in enumerate(SHIFTS):
            if masks[index] == ALL_BITS:
                continue
            if (last >> shift) - (first >> shift) >= MASK_BITS - 1:
                masks[index] = ALL_BITS
                continue
            low = (first >> shift) & (MASK_BITS - 1)
            high = (last >> shift) & (MASK_BITS - 1)
            if low <= high:
                bits = ((1 << (high - low + 1)) - 1) << low
            else:
                bits = ALL_BITS ^ (((1 << (low - high - 1)) - 1) << (high + 1))
            masks[index] |= bits
        return masks
    except Exception as error:
        raise RuntimeError(f"add_run failed: {error}") from error


def digest_of(ids, ranges=True):
    """Return the three masks of a set of IDs (runs of consecutive IDs added as ranges when ranges)."""
    try:
        masks = [0, 0, 0]
        ordered = sorted(ids)
        start = 0
        while start < len(ordered):
            end = start
            if ranges:
                while end + 1 < len(ordered) and ordered[end + 1] == ordered[end] + 1:
                    end += 1
            add_run(masks, ordered[start], ordered[end])
            start = end + 1
        return masks
    except Exception as error:
        raise RuntimeError(f"digest_of failed: {error}") from error


def font_tables(ttf_path, ids_path):
    """Return (source names by ID, {lookup index: set of first-glyph source names}, rlig lookup indexes)."""
    try:
        font = TTFont(ttf_path)
        source = json.load(open(ids_path))["glyph_names_by_id"]
        order = font.getGlyphOrder()
        to_source = {name: source[index] for index, name in enumerate(order)}
        table = font["GSUB"].table
        indexes = set()
        for record in table.FeatureList.FeatureRecord:
            indexes |= set(record.Feature.LookupListIndex)
        covers = {}
        for index in sorted(indexes):
            covers[index] = {to_source[name] for name in walkers.first_glyphs(font, table.LookupList.Lookup[index])}
        return source, covers
    except Exception as error:
        raise RuntimeError(f"font_tables failed: {error}") from error


def trace(ttf_path, ids_path, lines, features=None):
    """Return {line: [(lookup index, names seen so far, skipped by HarfBuzz)]} on the real font."""
    try:
        source = json.load(open(ids_path))["glyph_names_by_id"]
        font = hb.Font(hb.Face(hb.Blob.from_file_path(ttf_path)))
        result = {}
        for line in lines:
            buffer = hb.Buffer()
            buffer.add_str(line)
            buffer.guess_segment_properties()
            events = []
            seen = set()

            def on_message(message):
                """Record lookup starts (with the cumulative glyph set) and digest skips."""
                try:
                    parts = message.split()
                    if message.startswith("start lookup"):
                        seen.update(source[info.codepoint] for info in buffer.glyph_infos)
                        events.append([int(parts[2]), frozenset(seen), False])
                    elif message.startswith("skipped lookup"):
                        events[-1][2] = True
                    return True
                except Exception:
                    return True

            buffer.set_message_func(on_message)
            hb.shape(font, buffer, features or {})
            result[line] = events
        return result
    except Exception as error:
        raise RuntimeError(f"trace failed: {error}") from error


def simulate(events, covers, new_ids, cover_cache):
    """Return the set of event positions a font with glyph IDs new_ids (name -> ID) would skip."""
    try:
        skipped = set()
        for position, (lookup, seen, _) in enumerate(events):
            if lookup not in cover_cache:
                cover_cache[lookup] = digest_of({new_ids[name] for name in covers[lookup]})
            lookup_masks = cover_cache[lookup]
            buffer_masks = digest_of({new_ids[name] for name in seen}, ranges=False)
            if any(not (lookup_masks[k] & buffer_masks[k]) for k in range(3)):
                skipped.add(position)
        return skipped
    except Exception as error:
        raise RuntimeError(f"simulate failed: {error}") from error


def validate(ttf_path, ids_path, lines):
    """Compare emulated and real skips on the font itself; print the agreement per line."""
    try:
        source, covers = font_tables(ttf_path, ids_path)
        new_ids = {name: index for index, name in enumerate(source)}
        traces = trace(ttf_path, ids_path, lines)
        for line, events in traces.items():
            real = {position for position, event in enumerate(events) if event[2]}
            emulated = simulate(events, covers, new_ids, {})
            print(f"{line:34} lookups {len(events)}  real skips {len(real)}  emulated {len(emulated)}  "
                  f"real-only {len(real - emulated)}  emulated-only {len(emulated - real)}")
    except Exception as error:
        raise RuntimeError(f"validate failed: {error}") from error


if __name__ == "__main__":
    validate(sys.argv[1], sys.argv[2], sys.argv[3:])
