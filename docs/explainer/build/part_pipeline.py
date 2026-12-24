"""Pipeline data: stream per prefix length for each example."""
import json

from common import *

# The step-through examples (v3.0): a short-tier sum, a sum long enough for the long tier, signs, decimals, a chain,
# one-digit division (D55), the two-digit division grid (D58, exact and cut), multiplication and a guarded date.
LONG_SUM = "12345678901234567890123+1="
EXAMPLES = ["129+871=", "12+30=", "1+1=", LONG_SUM, "3-5=", "1.5+2.25=", "12-4+7=", "17/5=", "22/7=", "1000/37=", "1/97=",
            "12*34=", "2024-12-23="]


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
                        testlib.decode_glyphs(names, clusters, text, display_map, mark_qmark=True), False)
            expected = oracle.render(text, mark_qmark=True)
            result[text] = {"stages": stages, "glyph_count": counts, "final_visible": final_visible,
                            "oracle": expected}
            print(text, len(names), "glyphs ->", repr(final_visible), "oracle", repr(expected))
            if final_visible != expected:
                problems.append(f"{text}: final {final_visible!r} != oracle {expected!r}")
        return result, problems
    except Exception as error:
        raise RuntimeError(f"build_pipeline failed: {error}") from error


if __name__ == "__main__":
    data, problems = build_pipeline()
    names = sorted({run[0] for ex in data.values() for st in ex["stages"] for run in st})
    print(len(names), problems)
    json.dump(names, open(os.path.join(WORK, "names.json"), "w"))
    print(" ".join(names))
