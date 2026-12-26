"""MEASURED with HarfBuzz's message callback: per line, how many lookups walk the buffer (started, not skipped by
the digest), and how many of those are serial division passes (KS_*). Usage: serial_walkers.py FONT.ttf"""
import json
import re
import sys

import uharfbuzz
from fontTools.ttLib import TTFont

LINES = ("129+871=", "1.5+2=", "2+3+4=", "7*5=", "12345678901234567890-98765432109876543210=", "hello world", "a" * 400,
         "Total: 12 items, 3 left.", "17/5=", "1000/37=", "1000/123=")
LOOKUP_PATTERN = re.compile(r"^(start|skipped) lookup (\d+)")


def lookup_names(font_path):
    """Return {lookup index: top-level lookup name} from the build's display map."""
    try:
        display = font_path.replace("/fonts/", "/build/").replace(".ttf", ".display.json")
        names = json.load(open(display))["top_level_lookups"]
        gsub = TTFont(font_path)["GSUB"].table
        indexes = sorted({index for record in gsub.FeatureList.FeatureRecord for index in record.Feature.LookupListIndex})
        return dict(zip(indexes, names))
    except Exception as error:
        raise RuntimeError(f"lookup_names failed: {error}") from error


def main():
    """Print walkers per line."""
    try:
        font_path = sys.argv[1]
        names = lookup_names(font_path)
        with open(font_path, "rb") as handle:
            font = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
        for text in LINES:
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
            walked = started - skipped
            serial = sorted(names.get(index, "?") for index in walked if names.get(index, "").startswith("KS_"))
            label = text if len(text) < 40 else text[:12] + f"..({len(text)})"
            print(f"{label:44} walked {len(walked):4}  serial walked {len(serial):4}  {serial[:4]}")
    except Exception as error:
        raise RuntimeError(f"serial_walkers failed: {error}") from error


if __name__ == "__main__":
    main()
