"""MEASURED: for each line, the '=' glyph before and after CONFIRM (HarfBuzz message callback buffer snapshots).
Usage: confirm_probe.py FONT.ttf LINE..."""
import json
import sys

import uharfbuzz
from fontTools.ttLib import TTFont


def main():
    """Print the '=' states around CONFIRM for each line."""
    try:
        font_path = sys.argv[1]
        build = font_path.replace("/fonts/", "/build/").replace(".ttf", "")
        names = json.load(open(build + ".glyphids.json"))["glyph_names_by_id"]
        lookups = json.load(open(build + ".display.json"))["top_level_lookups"]
        gsub = TTFont(font_path)["GSUB"].table
        indexes = sorted({index for record in gsub.FeatureList.FeatureRecord for index in record.Feature.LookupListIndex})
        confirm = indexes[lookups.index("CONFIRM")]
        with open(font_path, "rb") as handle:
            font = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
        for text in sys.argv[2:]:
            buffer = uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            seen = {}

            def message(text_message):
                """Snapshot the buffer at CONFIRM's start and end."""
                for phase in ("start", "end"):
                    if text_message.startswith(f"{phase} lookup {confirm} "):
                        seen[phase] = [names[info.codepoint] for info in buffer.glyph_infos]
                return True

            buffer.set_message_func(message)
            uharfbuzz.shape(font, buffer, {})
            before = [name for name in seen.get("start", []) if name.startswith("kdEqT")]
            after_index = [index for index, name in enumerate(seen.get("start", [])) if name.startswith("kdEqT")]
            after = [seen["end"][index] for index in after_index] if "end" in seen else []
            print(f"{text!r:36} {before} -> {after}")
    except Exception as error:
        raise RuntimeError(f"confirm_probe failed: {error}") from error


if __name__ == "__main__":
    main()
