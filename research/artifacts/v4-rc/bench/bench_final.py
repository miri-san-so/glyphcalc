"""v3.4 / theirs / v4.0 RC timing (final release bench) (reuses plan35/bench/bench.py's method and checks). Read-only on the fonts.

Usage: python3 bench4.py OUT_JSON [RUNS]
"""
import json
import random
import statistics
import sys
import time
from decimal import Decimal, getcontext

import uharfbuzz as hb
from fontTools.ttLib import TTFont

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v34")
import spotcheck as sc  # noqa: E402  (only its load_side / shape_visible are used)

V34_DIR = "/private/tmp/claude-501/s/017868631822/scratchpad/v4/check/old34"
V4_DIR = "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-rc/glyphcalc/fonts"
THEIR_TTF = "/private/tmp/claude-501/s/017868631822/scratchpad/their-font/Abacus.ttf"
WARMUP = 10
PAIRS = 5
OVERLINE = "\u0305"
NAMES = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
         "seven": "7", "eight": "8", "nine": "9", "plus": "+", "hyphen": "-", "equal": "=",
         "multiply": "\u00d7", "slash": "/", "space": " ", "r": "r"}
getcontext().prec = 80


def rand_number(rng, digits):
    """Return a random decimal string of exactly `digits` digits with no leading zero."""
    return str(rng.randrange(10 ** (digits - 1) if digits > 1 else 1, 10 ** digits))


def build_cases():
    """Return the list of dicts {group, label, op, lines:[(a, b, text)]} in a fixed seeded order."""
    rng = random.Random(35)
    cases = []
    for left, right in ((4, 4), (9, 9), (20, 20), (1, 20), (20, 1)):
        lines = []
        for _ in range(PAIRS):
            first, second = rand_number(rng, left), rand_number(rng, right)
            lines.append((first, second, f"{first}\u00d7{second}="))
        cases.append({"group": "mul", "label": f"{left}x{right}", "op": "\u00d7", "lines": lines})
    cases.append({"group": "mul", "label": "123456789x987654321", "op": "\u00d7",
                  "lines": [("123456789", "987654321", "123456789\u00d7987654321=")]})
    cases.append({"group": "mul", "label": "125125*12512521", "op": "*",
                  "lines": [("125125", "12512521", "125125*12512521=")]})
    cases.append({"group": "mul", "label": "125125x12512521", "op": "\u00d7",
                  "lines": [("125125", "12512521", "125125\u00d712512521=")]})
    for digits in (3, 20):
        for op in ("+", "-"):
            lines = []
            for _ in range(PAIRS):
                first, second = rand_number(rng, digits), rand_number(rng, digits)
                lines.append((first, second, f"{first}{op}{second}="))
            cases.append({"group": "addsub", "label": f"{digits}{op}{digits}", "op": op, "lines": lines})
    for dividend_len, divisor_len in ((20, 1), (20, 3), (3, 2), (10, 5), (20, 4), (20, 10), (20, 20)):
        lines = []
        for _ in range(PAIRS):
            first, second = rand_number(rng, dividend_len), rand_number(rng, divisor_len)
            lines.append((first, second, f"{first}/{second}="))
        cases.append({"group": "div", "label": f"{dividend_len}/{divisor_len}", "op": "/", "lines": lines})
    return cases


def decode_ours(side, text):
    """Return the visible result text after the echoed input for our font."""
    try:
        shown = sc.shape_visible(side, text, None)[1]
        return shown[len(text):] if shown.startswith(text) else "<<input not echoed>>" + shown
    except Exception as error:
        return f"<<error {error}>>"


def shape_buffer(font, text):
    """Shape text once; return the buffer."""
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    return buffer


def decode_theirs(font, order, text):
    """Return (visible result after '=', total output glyph count) for their font."""
    try:
        buffer = shape_buffer(font, text)
        names = [order[info.codepoint] for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions) if pos.x_advance]
        seen_equal = False
        out = []
        for name in names:
            if not seen_equal:
                seen_equal = name == "equal"
                continue
            base = name[4:] if name.startswith("ink.") else name
            out.append(NAMES.get(base, f"<{name}>"))
        return "".join(out)
    except Exception as error:
        return f"<<error {error}>>"


def expected(first, op, second):
    """Return the exact expected results: (integer-style string or None, quotient Decimal, remainder)."""
    a, b = int(first), int(second)
    if op in "×*":
        return str(a * b)
    if op == "+":
        return str(a + b)
    if op == "-":
        return str(a - b)
    return None


def check_ours(op, first, second, shown):
    """Return 'OK', 'NO RESULT' or 'WRONG' for our visible output."""
    try:
        if shown == "":
            return "NO RESULT"
        if op != "/":
            return "OK" if shown == expected(first, op, second) else "WRONG"
        digits = shown.replace(OVERLINE, "").replace("\u2026", "")
        true_value = Decimal(int(first)) / Decimal(int(second))
        true_text = format(true_value, "f")
        if "." in digits:
            return "OK" if true_text.startswith(digits) or true_text.rstrip("0").startswith(digits) else "WRONG"
        return "OK" if true_text.split(".")[0] == digits and Decimal(true_text) == int(true_text.split(".")[0]) else "WRONG"
    except Exception as error:
        return f"WRONG ({error})"


def check_theirs(op, first, second, shown):
    """Return 'OK', 'NO RESULT' or 'WRONG' for their visible output."""
    try:
        if shown == "":
            return "NO RESULT"
        if op != "/":
            return "OK" if shown == expected(first, op, second) else "WRONG"
        quotient, remainder = divmod(int(first), int(second))
        want = f"{quotient}" + (f" r{remainder}" if remainder else "")
        return "OK" if shown == want else "WRONG"
    except Exception as error:
        return f"WRONG ({error})"


def main():
    """Run the interleaved benchmark and write JSON."""
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 101
    sides = {"v3.4-Regular": sc.load_side(V34_DIR, "Regular"), "v4mul-Regular": sc.load_side(V4_DIR, "Regular"),
             "v4mul-Strict": sc.load_side(V4_DIR, "Strict")}
    their_font = hb.Font(hb.Face(hb.Blob.from_file_path(THEIR_TTF)))
    their_order = TTFont(THEIR_TTF).getGlyphOrder()
    fonts = {"v3.4-Regular": sides["v3.4-Regular"][0], "theirs": their_font,
             "v4mul-Regular": sides["v4mul-Regular"][0], "v4mul-Strict": sides["v4mul-Strict"][0]}
    results = []
    started = time.time()
    for case in build_cases():
        case_out = {"group": case["group"], "label": case["label"], "lines": []}
        for first, second, text in case["lines"]:
            entry = {"text": text, "input_glyphs": len(text), "fonts": {}}
            line_text = {name: (" " + text if name.endswith("Strict") else text) for name in fonts}
            for name, font in fonts.items():
                for _ in range(WARMUP):
                    shape_buffer(font, line_text[name])
            samples = {name: [] for name in fonts}
            for _ in range(runs):
                for name, font in fonts.items():
                    buffer = hb.Buffer()
                    buffer.add_str(line_text[name])
                    buffer.guess_segment_properties()
                    start = time.perf_counter()
                    hb.shape(font, buffer)
                    samples[name].append(time.perf_counter() - start)
            for name, font in fonts.items():
                buffer = shape_buffer(font, line_text[name])
                total = len(buffer.glyph_infos)
                if name == "theirs":
                    shown = decode_theirs(font, their_order, text)
                    verdict = check_theirs(case["op"], first, second, shown)
                else:
                    shown = decode_ours(sides[name], line_text[name])
                    verdict = check_ours(case["op"], first, second, shown)
                entry["fonts"][name] = {"median_us": statistics.median(samples[name]) * 1e6,
                                        "min_us": min(samples[name]) * 1e6, "output_glyphs": total,
                                        "input_glyphs": len(line_text[name]), "growth": total / len(line_text[name]),
                                        "visible": shown, "verdict": verdict}
            case_out["lines"].append(entry)
        results.append(case_out)
        print(f"MEASURED {case['label']:22} " + "  ".join(
            f"{name} {statistics.median(line['fonts'][name]['median_us'] for line in case_out['lines']):9.1f}"
            for name in fonts), f"({time.time() - started:.0f}s)", flush=True)
    payload = {"method": f"uharfbuzz {hb.__version__} (HarfBuzz {hb.version_string()}), no features, interleaved, "
                         f"warm-up {WARMUP} shapings per font per line, {runs} timed runs per font per line, "
                         f"{PAIRS} random pairs per case (seed 35), shaping call only is timed",
               "runs": runs, "warmup": WARMUP, "pairs": PAIRS, "results": results}
    with open(sys.argv[1], "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=1, ensure_ascii=False)


main()
