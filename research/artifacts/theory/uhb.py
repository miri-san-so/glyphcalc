"""Re-test fonts under uharfbuzz (bundled HarfBuzz) and report success flag + decoded result."""
import sys
import random
import uharfbuzz as hb


def run(path, text):
    """Shape text with uharfbuzz; return (glyph names, shape_full success flag)."""
    try:
        blob = hb.Blob.from_file_path(path)
        face = hb.Face(blob)
        font = hb.Font(face)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        ok = hb.shape(font, buf, {})
        names = [font.glyph_to_string(info.codepoint) for info in buf.glyph_infos]
        return names, ok
    except Exception as error:
        raise RuntimeError(error) from error


def main():
    """argv: kind(add|mul) font W [count]."""
    try:
        kind, path, width = sys.argv[1], sys.argv[2], int(sys.argv[3])
        count = int(sys.argv[4]) if len(sys.argv) > 4 else 20
        if kind == "add":
            from adder import decode
            op, fn = "+", (lambda a, b: a + b)
        else:
            from multiplier import decode
            op, fn = "*", (lambda a, b: a * b)
        rng = random.Random(11)
        cases = [("129", "871"), ("1", "1"), ("9" * width, "9" * width), ("9" * width, "1"), ("1", "9" * width)]
        for _ in range(count):
            la, lb = rng.randint(1, width), rng.randint(1, width)
            cases.append((str(rng.randint(10 ** (la - 1), 10 ** la - 1)), str(rng.randint(10 ** (lb - 1), 10 ** lb - 1))))
        bad = aborted = 0
        for a, b in cases:
            names, ok = run(path, f"{a}{op}{b}=")
            got = decode(names)
            if not ok:
                aborted += 1
            if got != str(fn(int(a), int(b))):
                bad += 1
                if bad <= 3:
                    print("  wrong/abort", len(a), len(b), "ok=", ok, "got", (got or "None")[:30])
        print(f"{path}: hb {hb.version_string()} cases={len(cases)} wrong={bad} aborted(shape_full false)={aborted}")
    except Exception as error:
        print("error", error)
        raise


if __name__ == "__main__":
    main()
