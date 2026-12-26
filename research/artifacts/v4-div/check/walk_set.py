"""MEASURED with HarfBuzz's message callback: the names of the lookups that walk each line (started, not skipped),
baseline font against candidate font. Usage: walk_set.py BASE.ttf CAND.ttf (display maps in the sibling build/)."""
import json
import re
import sys

import uharfbuzz
from fontTools.ttLib import TTFont

LINES = ("hello world", "a" * 400, "The quick brown fox jumps over the lazy dog. " * 10, "Total: 12 items, 3 left.",
         "129+871=", "1.5+2=", "2+3+4=", "7*5=", "12345678901234567890-98765432109876543210=", "17/5=")
LOOKUP_PATTERN = re.compile(r"^(start|skipped) lookup (\d+)")


def walked_names(font_path, text):
    """Return the sorted names of the lookups that walk text."""
    try:
        display = font_path.replace("/fonts/", "/build/").replace(".ttf", ".display.json")
        names = json.load(open(display))["top_level_lookups"]
        gsub = TTFont(font_path)["GSUB"].table
        indexes = sorted({index for record in gsub.FeatureList.FeatureRecord for index in record.Feature.LookupListIndex})
        by_index = dict(zip(indexes, names))
        with open(font_path, "rb") as handle:
            font = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
        started, skipped = set(), set()

        def message(text_message):
            """Collect started and skipped lookups."""
            matched = LOOKUP_PATTERN.match(text_message)
            if matched:
                (started if matched.group(1) == "start" else skipped).add(int(matched.group(2)))
            return True

        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        buffer.set_message_func(message)
        uharfbuzz.shape(font, buffer, {})
        return sorted(by_index.get(index, f"#{index}") for index in started - skipped)
    except Exception as error:
        raise RuntimeError(f"walked_names failed: {error}") from error


def main():
    """Print, per line, whether the walk sets are equal, and the difference."""
    try:
        for text in LINES:
            base = walked_names(sys.argv[1], text)
            cand = walked_names(sys.argv[2], text)
            label = text if len(text) < 30 else text[:12] + f"..({len(text)})"
            extra = sorted(set(cand) - set(base))
            missing = sorted(set(base) - set(cand))
            print(f"{label:32} base {len(base):3} cand {len(cand):3} equal {base == cand}  extra {extra[:6]} missing {missing[:6]}")
    except Exception as error:
        raise RuntimeError(f"walk_set failed: {error}") from error


if __name__ == "__main__":
    main()
