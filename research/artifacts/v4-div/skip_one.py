"""Skip-one probe (MEASURED): shape lines with exactly one top-level lookup skipped (HarfBuzz message callback) and
print the visible text, for each font given; lookups are matched by name across fonts."""
import json
import os
import sys

import uharfbuzz

PENDING = "\u25a0"


def load(font_path):
    """Return (font, names by id, display map, top-level lookup names, feature lookup indexes in order)."""
    try:
        base = os.path.dirname(font_path)
        stem = os.path.splitext(os.path.basename(font_path))[0]
        build = base if os.path.exists(os.path.join(base, stem + ".display.json")) else os.path.join(base, "..", "build")
        payload = json.load(open(os.path.join(build, stem + ".display.json")))
        names = json.load(open(os.path.join(build, stem + ".glyphids.json")))["glyph_names_by_id"]
        with open(font_path, "rb") as handle:
            blob = handle.read()
        from fontTools.ttLib import TTFont
        tt = TTFont(font_path)
        indexes = set()
        for record in tt["GSUB"].table.FeatureList.FeatureRecord:
            indexes.update(record.Feature.LookupListIndex)
        top = payload["top_level_lookups"]
        display_lookups = [name for name in ("KDIV_FORM", "BEADS", "REMFORM_JOIN", "REMFORM_SPLIT", "CAPS_LOWER", "CAPS_UPPER")]
        ordered = sorted(indexes)
        font = uharfbuzz.Font(uharfbuzz.Face(blob))
        return font, names, payload["display"], top, ordered
    except Exception as error:
        raise RuntimeError(f"load({font_path}) failed: {error}") from error


def shape(font, names, display, text, features, skip_index):
    """Return the visible text with lookup skip_index skipped (None: nothing skipped)."""
    try:
        def hook(message):
            """Refuse the skipped lookup."""
            if skip_index is not None and message.startswith("start lookup"):
                return int(message.split()[2]) != skip_index
            return True

        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        buffer.set_message_func(hook)
        uharfbuzz.shape(font, buffer, features)
        out = []
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
            if pos.x_advance > 0:
                out.append(display.get(names[info.codepoint], "?"))
        return "".join(out)
    except Exception as error:
        raise RuntimeError(f"shape failed: {error}") from error


def main():
    """Print, per font and line, every skipped lookup whose output differs from the full shaping."""
    try:
        fonts = sys.argv[1].split(",")
        lines = sys.argv[2:]
        results = {}
        for font_path in fonts:
            font, names, display, top, ordered = load(font_path)
            # rlig lookups are the top-level list in index order; display lookups follow (KDIV_FORM is in ss02).
            by_index = dict(zip(sorted(ordered)[:len(top)], top))
            per_font = {}
            for features_name, features in (("plain", {}), ("ss02", {"ss02": True})):
                for text in lines:
                    full = shape(font, names, display, text, features, None)
                    changed = {}
                    for index in ordered:
                        seen = shape(font, names, display, text, features, index)
                        if seen != full:
                            changed[by_index.get(index, f"#{index}")] = seen
                    per_font[f"{features_name} {text}"] = {"full": full, "changed": changed}
            results[font_path] = per_font
        json.dump(results, sys.stdout, ensure_ascii=False, indent=1)
    except Exception as error:
        raise RuntimeError(f"skip_one failed: {error}") from error


if __name__ == "__main__":
    main()
