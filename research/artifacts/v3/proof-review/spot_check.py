#!/usr/bin/env python3
"""Independent spot-checker for GlyphCalc + / - arithmetic (no repo imports)."""
import argparse
import json
import random
import sys

import uharfbuzz
from fontTools.ttLib import TTFont

OPERATORS = ["+", "-", "\u2212"]
RANDOM_TARGET_KINDS = ["pow", "negpow", "one", "negone", "negpowplus", "powminus", "zero"]


def load_glyph_names(ttf_path, display_path):
    """Return the list of display strings indexed by glyph id.

    The TTF names helper glyphs 'uniXXXX.<internal>' while the display map
    keys are the bare '<internal>' part; plain names (digit, plus...) are
    identical in both. Unknown names and .notdef decode to '<name>'.
    """
    try:
        order = TTFont(ttf_path).getGlyphOrder()
        with open(display_path, encoding="utf-8") as handle:
            display = json.load(handle)["display"]
        decoded = []
        for name in order:
            key = name.split(".", 1)[1] if name.startswith("uni") and "." in name else name
            text = display.get(key)
            if name == ".notdef" or text is None:
                text = "<" + name + ">"
            decoded.append(text)
        return decoded
    except Exception:
        raise


def shape_text(font, decoded, text):
    """Shape text with HarfBuzz (ot shaper) and return the displayed string."""
    try:
        buf = uharfbuzz.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        uharfbuzz.shape(font, buf, {}, shapers=["ot"])
        parts = []
        for info in buf.glyph_infos:
            gid = info.codepoint
            parts.append(decoded[gid] if gid < len(decoded) else "<gid%d>" % gid)
        return "".join(parts)
    except Exception:
        raise


def expected_display(line_text, digits_a, op, digits_b, frame, wrong_oracle):
    """Oracle: the line followed by the Python-int result, unless an operand exceeds frame."""
    try:
        if len(digits_a) > frame or len(digits_b) > frame:
            return line_text
        value_a = int(digits_a)
        value_b = int(digits_b)
        result = value_a + value_b if op == "+" else value_a - value_b
        if wrong_oracle:
            result += 1
        return line_text + str(result)
    except Exception:
        raise


def pad(value, length):
    """Zero-pad a non-negative int to length digits, or None if it does not fit."""
    try:
        if value < 0 or value >= 10 ** length:
            return None
        return str(value).zfill(length)
    except Exception:
        raise


def random_digits(rng, length):
    """Random digit string of exactly length characters (leading zeros allowed)."""
    try:
        return "".join(rng.choice("0123456789") for _ in range(length))
    except Exception:
        raise


def adversarial_pairs(rng, op, len_a, len_b):
    """Yield adversarial (A, B) digit-string pairs for the given op and lengths."""
    try:
        pairs = []
        pairs.append(("0" * len_a, "0" * len_b))
        pairs.append(("9" * len_a, "9" * len_b))
        pairs.append(("9" * len_a, "0" * len_b))
        pairs.append(("0" * len_a, "9" * len_b))
        pairs.append(("0" * len_a, "1".zfill(len_b)))
        pairs.append(("1".zfill(len_a), "0" * len_b))
        if len_a == len_b:
            same = random_digits(rng, len_a)
            pairs.append((same, same))
        for delta in (1, -1):
            for _ in range(2):
                value_b = rng.randrange(10 ** len_b)
                padded_a = pad(value_b + delta, len_a)
                if padded_a is not None:
                    pairs.append((padded_a, str(value_b).zfill(len_b)))
        pow_a = pad(10 ** (len_a - 1), len_a)
        pairs.append((pow_a, pad(10 ** (len_b - 1), len_b)))
        pairs.append((pow_a, "9" * len_b))
        below = pad(10 ** (len_a - 1) - 1, len_b)
        if below is not None:
            pairs.append((pow_a, below))
        for exponent in range(0, max(len_a, len_b) + 2):
            power = 10 ** exponent
            for target in (power, -power, 1, -1, 1 - power, power - 1, 0):
                for _ in range(3):
                    value_b = rng.randrange(10 ** len_b) if rng.random() < 0.7 else rng.choice([0, 1, 10 ** len_b - 1])
                    value_a = target - value_b if op == "+" else target + value_b
                    padded_a = pad(value_a, len_a)
                    padded_b = pad(value_b, len_b)
                    if padded_a is not None and padded_b is not None:
                        pairs.append((padded_a, padded_b))
        cleaned = [pair for pair in pairs if pair[0] is not None and pair[1] is not None]
        for _ in range(3):
            if len_a > 1:
                short = rng.randrange(1, 10 ** (len_a - 1))
                full_b = str(rng.randrange(1, 10)) + random_digits(rng, len_b - 1)
                cleaned.append((str(short).zfill(len_a), full_b))
            if len_b > 1:
                short = rng.randrange(1, 10 ** (len_b - 1))
                full_a = str(rng.randrange(1, 10)) + random_digits(rng, len_a - 1)
                cleaned.append((full_a, str(short).zfill(len_b)))
        return cleaned
    except Exception:
        raise


def build_cases(max_width, samples, seed, frame):
    """Build the list of (A, op, B) cases: random, adversarial and overflow."""
    try:
        rng = random.Random(seed)
        cases = []
        for len_a in range(1, max_width + 1):
            for len_b in range(1, max_width + 1):
                for op in OPERATORS:
                    for _ in range(samples):
                        cases.append((random_digits(rng, len_a), op, random_digits(rng, len_b)))
                    for digits_a, digits_b in adversarial_pairs(rng, op, len_a, len_b):
                        cases.append((digits_a, op, digits_b))
        if frame <= 10:
            for other in range(1, max_width + 1):
                for op in OPERATORS:
                    big = random_digits(rng, frame + 1)
                    small = random_digits(rng, other)
                    cases.append((big, op, small))
                    cases.append((small, op, big))
                    cases.append(("9" * (frame + 1), op, "9" * other))
                    cases.append(("1" + "0" * frame, op, "1" + "0" * frame))
        seen = set()
        unique = []
        for case in cases:
            if case not in seen:
                seen.add(case)
                unique.append(case)
        return unique
    except Exception:
        raise


def run(args):
    """Run all cases; return the summary dict."""
    try:
        decoded = load_glyph_names(args.ttf, args.display)
        blob = uharfbuzz.Blob.from_file_path(args.ttf)
        font = uharfbuzz.Font(uharfbuzz.Face(blob))
        cases = build_cases(args.width, args.samples, args.seed, args.frame)
        mismatches = []
        errors = []
        checked = 0
        for digits_a, op, digits_b in cases:
            line_text = digits_a + op + digits_b + "="
            try:
                expected = expected_display(line_text, digits_a, op, digits_b, args.frame, args.self_test_wrong_oracle)
                actual = shape_text(font, decoded, line_text)
                checked += 1
                if actual != expected:
                    mismatches.append({"line": line_text, "expected": expected, "actual": actual})
            except Exception as error:
                errors.append({"line": line_text, "error": repr(error)})
        return {"checked": checked, "mismatched": len(mismatches), "errors": len(errors),
                "total_cases": len(cases), "examples": mismatches[:10], "error_examples": errors[:10],
                "args": {"ttf": args.ttf, "display": args.display, "width": args.width,
                         "samples": args.samples, "seed": args.seed, "frame": args.frame,
                         "wrong_oracle": args.self_test_wrong_oracle}}
    except Exception:
        raise


def main():
    """CLI entry point; exit 0 only if every case matched with no errors."""
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--ttf", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--samples", type=int, required=True)
        parser.add_argument("--seed", type=int, required=True)
        parser.add_argument("--frame", type=int, default=160)
        parser.add_argument("--out")
        parser.add_argument("--self-test-wrong-oracle", action="store_true", dest="self_test_wrong_oracle")
        args = parser.parse_args()
        summary = run(args)
        ok = summary["mismatched"] == 0 and summary["errors"] == 0 and summary["checked"] > 0
        summary["status"] = "PASS" if ok else "FAIL"
        print("status=%s checked=%d mismatched=%d errors=%d" % (
            summary["status"], summary["checked"], summary["mismatched"], summary["errors"]))
        for example in summary["examples"]:
            print("MISMATCH", json.dumps(example, ensure_ascii=False))
        for example in summary["error_examples"]:
            print("ERROR", json.dumps(example, ensure_ascii=False))
        if args.out:
            with open(args.out, "w", encoding="utf-8") as handle:
                json.dump(summary, handle, ensure_ascii=False, indent=2)
        return 0 if ok else 1
    except Exception as error:
        print("FAILURE: %r" % (error,))
        return 2


if __name__ == "__main__":
    sys.exit(main())
