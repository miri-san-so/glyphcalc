"""Full (uncompressed) glyph streams per rlig prefix for the multiplication grid examples."""
import json
import os

from common import FONT, LOOKUPS, Shaper, truncated_paths, WORK

GRID_EXAMPLES = ["512*512=", "12*34="]


def build_grid_streams():
    """Return {example: [names after k lookups for k = 0..n]}."""
    try:
        shapers = [Shaper(path) for path in truncated_paths(FONT, "regular")]
        result = {}
        for text in GRID_EXAMPLES:
            result[text] = [shaper.shape(text)[0] for shaper in shapers]
        return result
    except Exception as error:
        raise RuntimeError(f"build_grid_streams failed: {error}") from error


if __name__ == "__main__":
    streams = build_grid_streams()
    with open(os.path.join(WORK, "grid_streams.json"), "w", encoding="utf-8") as handle:
        json.dump(streams, handle)
    final = streams["512*512="][-1]
    print(len(final), final[-8:])
    for index, name in enumerate(LOOKUPS):
        print(index + 1, name, len(streams["512*512="][index + 1]))
