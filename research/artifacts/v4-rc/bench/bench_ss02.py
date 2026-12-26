"""Interleaved timing of long divisions: v4.0 RC plain and ss02 (q r rem) against the rival (q r rem)."""
import json
import random
import statistics
import sys
import time

import uharfbuzz as hb

V4_TTF = "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc/glyphcalc/fonts/GlyphCalc-Regular.ttf"
THEIR_TTF = "/private/tmp/claude-501/s/017868631822/scratchpad/their-font/Abacus.ttf"
RUNS = 101
SHAPES = (("v4 plain", V4_TTF, {}), ("v4 ss02", V4_TTF, {"ss02": True}), ("theirs", THEIR_TTF, {}))


def load_font(path):
    """Return a uharfbuzz font for path."""
    try:
        return hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    except Exception as error:
        raise RuntimeError(f"load_font({path}) failed: {error}") from error


def shape_once(font, text, features):
    """Shape text once and return the elapsed microseconds."""
    try:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = time.perf_counter()
        hb.shape(font, buffer, features)
        return (time.perf_counter() - started) * 1e6
    except Exception as error:
        raise RuntimeError(f"shape_once failed: {error}") from error


def number_text(rng, digits):
    """Return a random digit string of exactly digits digits with no leading zero."""
    try:
        return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(digits - 1))
    except Exception as error:
        raise RuntimeError(f"number_text failed: {error}") from error


def main():
    """Time each case interleaved across the three shapings and print medians."""
    try:
        rng = random.Random(35)
        fonts = {path: load_font(path) for _label, path, _features in SHAPES}
        results = {}
        for dividend_len, divisor_len in ((10, 5), (20, 4), (20, 10), (20, 20)):
            lines = [f"{number_text(rng, dividend_len)}/{number_text(rng, divisor_len)}=" for _ in range(5)]
            samples = {label: [] for label, _path, _features in SHAPES}
            for _ in range(RUNS):
                for line in lines:
                    for label, path, features in SHAPES:
                        samples[label].append(shape_once(fonts[path], line, features))
            medians = {label: statistics.median(values) for label, values in samples.items()}
            results[f"{dividend_len}/{divisor_len}"] = medians
            print(f"MEASURED {dividend_len}/{divisor_len:<3}", "  ".join(f"{label} {value:7.1f}" for label, value in medians.items()), flush=True)
        with open(sys.argv[1], "w", encoding="utf-8") as handle:
            json.dump({"method": f"uharfbuzz {hb.__version__}, interleaved, {RUNS} runs x 5 lines, median us", "results": results}, handle, indent=1)
    except Exception as error:
        print(f"main failed: {error}")
        raise


if __name__ == "__main__":
    main()
