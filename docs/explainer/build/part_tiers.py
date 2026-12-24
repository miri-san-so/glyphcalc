"""The tier speed-up (v3.0, D56), measured: the v2.1 font (from the git tag) against the shipped v3 font.

For each sample line: glyph count after shaping, HarfBuzz operations used (the budget-override probe, the same
count the abort budgets use: deterministic), and the median in-process shaping time on this machine (uharfbuzz,
interleaved runs, so machine load hits both fonts alike).
"""
import subprocess
import time

from common import *
from part_abort import UNLIMITED, run_probe

BASELINE_TAG = "v2.1"
BASELINE_PATH = os.path.join(WORK, "baseline-v2.1-Regular.ttf")
SAMPLES = ["1+1=", "12+30=", "129+871=", "12345678901234567890123+1=", "9" * 160 + "+1="]
PROBE_VERSION = "15.2.0"
ROUNDS = 400


def baseline_font():
    """Write the v2.1 Regular TTF from the git tag into WORK and return its path."""
    try:
        if not os.path.exists(BASELINE_PATH):
            data = subprocess.run(["git", "-C", REPO, "show", f"{BASELINE_TAG}:glyphcalc/fonts/GlyphCalc-Regular.ttf"],
                                  capture_output=True, check=True).stdout
            with open(BASELINE_PATH, "wb") as handle:
                handle.write(data)
        return BASELINE_PATH
    except Exception as error:
        raise RuntimeError(f"baseline_font failed: {error}") from error


def median_microseconds(shapers, text):
    """Return the median shaping time per shaper, sampling them in turn.

    Args:
        shapers: Shaper list.
        text: input line.
    """
    try:
        samples = [[] for _shaper in shapers]
        for _round in range(ROUNDS):
            for index, shaper in enumerate(shapers):
                started = time.perf_counter()
                shaper.shape(text)
                samples[index].append(time.perf_counter() - started)
        return [round(sorted(values)[len(values) // 2] * 1e6, 1) for values in samples]
    except Exception as error:
        raise RuntimeError(f"median_microseconds failed: {error}") from error


def build_tiers():
    """Return {"baseline": tag, "probe": version, "rows": [...]} comparing v2.1 and v3."""
    try:
        fonts = [baseline_font(), FONT]
        shapers = [Shaper(path) for path in fonts]
        probe = os.path.join(PROBE_DIR, f"rt4probe-{PROBE_VERSION}")
        rows = []
        for text in SAMPLES:
            glyphs = [len(shaper.shape(text)[0]) for shaper in shapers]
            ops = [run_probe(probe, path, [(text, UNLIMITED)])[0][1] for path in fonts]
            micro = median_microseconds(shapers, text)
            rows.append({"input": text, "glyphs": glyphs, "ops": ops, "microseconds": micro,
                         "growth": [round(count / len(text), 2) for count in glyphs]})
            print("tiers", text[:30], glyphs, ops, micro, flush=True)
        return {"baseline": BASELINE_TAG, "probe": PROBE_VERSION, "rounds": ROUNDS,
                "harfbuzz": uharfbuzz.version_string(), "rows": rows}
    except Exception as error:
        raise RuntimeError(f"build_tiers failed: {error}") from error


if __name__ == "__main__":
    print(build_tiers())
