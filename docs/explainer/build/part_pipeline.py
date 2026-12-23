"""Pipeline data: stream per prefix length for each example."""
import json

from common import *

EXAMPLES = ["129+871=", "12+30=", "3-5=", "1.5+2.25=", "12-4+7=", "17/5=", "22/7=", "12*34=", "2024-12-23="]


def compress(names, advances, display_map):
    """Run-length compress (name, advance) pairs into [name, count, advance, shown].

    Args:
        names: internal glyph names.
        advances: x advances.
        display_map: glyph name to shown text.
    """
    try:
        runs = []
        for name, advance in zip(names, advances):
            if runs and runs[-1][0] == name and runs[-1][2] == advance:
                runs[-1][1] += 1
            else:
                shown = display_map.get(name, "") if advance > 0 else ""
                runs.append([name, 1, advance, shown])
        return runs
    except Exception as error:
        raise RuntimeError(f"compress failed: {error}") from error


def build_pipeline():
    """Return (pipeline dict, sanity problems list)."""
    try:
        paths = truncated_paths(FONT, "regular")
        shapers = [Shaper(path) for path in paths]
        widths, display_map = testlib.load_display_map(DISPLAY)
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE)
        result, problems = {}, []
        for text in EXAMPLES:
            stages, counts = [], []
            final_visible = None
            for count, shaper in enumerate(shapers):
                names, clusters, advances = shaper.shape(text)
                stages.append(compress(names, advances, display_map))
                counts.append(len(names))
                if count == len(shapers) - 1:
                    final_visible = test_abort_safety.visible_text(
                        testlib.decode_glyphs(names, clusters, text, display_map), False)
            result[text] = {"stages": stages, "glyph_count": counts, "final_visible": final_visible,
                            "oracle": oracle.render(text)}
            print(text, "->", repr(final_visible), "oracle", repr(oracle.render(text)))
            if final_visible != oracle.render(text):
                problems.append(f"{text}: final {final_visible!r} != oracle {oracle.render(text)!r}")
        return result, problems
    except Exception as error:
        raise RuntimeError(f"build_pipeline failed: {error}") from error


if __name__ == "__main__":
    data, problems = build_pipeline()
    names = sorted({run[0] for ex in data.values() for st in ex["stages"] for run in st})
    print(len(names), problems)
    json.dump(names, open(os.path.join(WORK, "names.json"), "w"))
    print(" ".join(names))
