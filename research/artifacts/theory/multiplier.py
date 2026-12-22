"""Shift-and-add multiplier: 2 type-8 passes per multiplier digit, O(1) glyph alphabet.

Pass MA_j (IgnoreLigatures hides B): slot r_k fetches a_{k-j+1} at constant distance K+3-j.
Pass MB_j (no flags): r_1 fetches b_j at distance K+j; (b_j, carry) flow right-to-left as glyph state.
"""
import random
import sys
import time
from common import BASE_CMAP, DIGIT_NAMES, build_font, shape, cls

RAW_OTHER = ["plus", "minus", "times", "equal", "space", "period"]


def names():
    """Return glyph groups for the multiplier.

    :return: dict group -> list of glyph names
    """
    try:
        return {
            "A": [f"A{digit}" for digit in range(10)],
            "B": [f"B{digit}" for digit in range(10)],
            "BV": [f"Bv{digit}" for digit in range(10)],
            "P": [f"P{digit}" for digit in range(10)],
            "Q": [f"Q{acc}_{a}_{exh}" for exh in (0, 1) for acc in range(10) for a in range(10)],
            "T": [f"T{digit}_{carry}_{b}" for b in range(10) for carry in range(10) for digit in range(10)],
            "MISC": ["OPT", "EQT", "EQG", "EQV"],
        }
    except Exception as error:
        raise RuntimeError(error) from error


def acc_glyphs():
    """Accumulator glyphs (P initial, T after a pass) paired with their digit value.

    :return: list of (glyph, digit)
    """
    try:
        pairs = [(f"P{digit}", digit) for digit in range(10)]
        pairs += [(f"T{digit}_{carry}_{b}", digit) for b in range(10) for carry in range(10) for digit in range(10)]
        return pairs
    except Exception as error:
        raise RuntimeError(error) from error


def make_fea(width):
    """Generate FEA for a W x W digit multiplier with K = 2W result slots.

    :param width: maximum operand width W
    :return: (fea text, glyph list)
    """
    try:
        groups = names()
        slots_k = 2 * width
        all_glyphs = [".notdef"] + DIGIT_NAMES + RAW_OTHER + sum(groups.values(), [])
        lines = [f"@ANY = {cls(all_glyphs)};", f"@DIG = {cls(DIGIT_NAMES)};"]
        for key in ("A", "B", "BV", "Q", "T"):
            lines.append(f"@{key} = {cls(groups[key])};")
        lines.append("table GDEF { GlyphClassDef , @BV, , ; } GDEF;")
        lines += ["lookup TAG {", "  rsub equal' @DIG by EQG;", "  rsub @DIG equal' by EQT;",
                  "  rsub @DIG' EQT by @B;", "  rsub @DIG' @B by @B;", "  rsub @DIG times' @B by OPT;",
                  "  rsub @DIG' OPT by @A;", "  rsub @DIG' @A by @A;", "} TAG;",
                  "lookup BVAL { sub @B by @BV; } BVAL;",
                  f"lookup INS {{ sub EQT by EQV {' '.join(['P0'] * slots_k)}; }} INS;",
                  "lookup CONFIRM {", "  sub [OPT @BV] @B' lookup BVAL;", "  sub @BV EQT' lookup INS;", "} CONFIRM;"]
        acc = acc_glyphs()
        acc_in = cls([glyph for glyph, _ in acc])
        q_exhausted = cls([f"Q{digit}_{a}_1" for digit in range(10) for a in range(10)])
        slot_like = cls(["OPT", "EQV"] + [glyph for glyph, _ in acc] + groups["Q"])
        q_in_names = [f"Q{digit}_{a}_{exh}" for exh in (0, 1) for digit in range(10) for a in range(10)]
        order = []
        for step in range(1, width + 1):
            distance_a = slots_k + 3 - step
            pad_a = " ".join(["@ANY"] * (distance_a - 1))
            name_a = f"MA{step}"
            lines.append(f"lookup {name_a} {{")
            lines.append("  lookupflag IgnoreLigatures;")
            lines.append(f"  rsub {acc_in}' {q_exhausted} by {cls([f'Q{d}_0_1' for _, d in acc])};")
            for a_digit in range(10):
                lines.append(f"  rsub A{a_digit} {pad_a} {acc_in}' by {cls([f'Q{d}_{a_digit}_0' for _, d in acc])};")
            lines.append(f"  rsub {slot_like} {pad_a} {acc_in}' by {cls([f'Q{d}_0_0' for _, d in acc])};")
            lines.append(f"  rsub {acc_in}' by {cls([f'Q{d}_0_1' for _, d in acc])};")
            lines.append(f"}} {name_a};")
            distance_b = slots_k + step
            pad_b = " ".join(["@ANY"] * (distance_b - 1))
            name_b = f"MB{step}"
            lines.append(f"lookup {name_b} {{")
            q_in = cls(q_in_names)

            def product_outputs(b_digit, carry):
                """Outputs for Q inputs given multiplier digit and carry-in."""
                outs = []
                for name in q_in_names:
                    acc_digit, a_digit, _ = (int(part) for part in name[1:].split("_"))
                    total = acc_digit + a_digit * b_digit + carry
                    outs.append(f"T{total % 10}_{total // 10}_{b_digit}")
                return cls(outs)
            for b_digit in range(10):
                for carry in range(10):
                    look = cls([f"T{d}_{carry}_{b_digit}" for d in range(10)])
                    lines.append(f"  rsub {q_in}' {look} by {product_outputs(b_digit, carry)};")
            for b_digit in range(10):
                lines.append(f"  rsub Bv{b_digit} {pad_b} {q_in}' by {product_outputs(b_digit, 0)};")
            lines.append(f"  rsub {q_in}' by {product_outputs(0, 0)};")
            lines.append(f"}} {name_b};")
            order += [name_a, name_b]
        lines.append("feature calt { lookup TAG; lookup CONFIRM; " + " ".join(f"lookup {name};" for name in order) + " } calt;")
        return "\n".join(lines), all_glyphs
    except Exception as error:
        raise RuntimeError(f"fea generation failed: {error}") from error


def decode(glyphs):
    """Decode the product from slot glyphs after EQV (leading zeros stripped).

    :param glyphs: shaped glyph names
    :return: product string or None
    """
    try:
        if "EQV" not in glyphs:
            return None
        tail = glyphs[glyphs.index("EQV") + 1:]
        digits = "".join(name[1] for name in tail if name[:1] in ("T", "P"))
        return digits.lstrip("0") or "0"
    except ValueError:
        return None


def main():
    """Build a multiplier of width argv[1] and test argv[2] random products."""
    try:
        width = int(sys.argv[1]) if len(sys.argv) > 1 else 6
        trials = int(sys.argv[2]) if len(sys.argv) > 2 else 100
        fea, glyphs = make_fea(width)
        path = f"mult_W{width}.ttf"
        started = time.time()
        build_font(path, [name for name in glyphs if name != ".notdef"], BASE_CMAP, fea)
        print(f"built {path} in {time.time() - started:.1f}s, size {len(open(path, 'rb').read())} B, glyphs {len(glyphs)}, lookups {2 * width + 2} top-level")
        rng = random.Random(width)
        cases = [("0", "0"), ("9" * width, "9" * width), ("7", "8"), ("1" * width, "1")]
        for _ in range(trials):
            len_a, len_b = rng.randint(1, width), rng.randint(1, width)
            cases.append((str(rng.randint(10 ** (len_a - 1) if len_a > 1 else 0, 10 ** len_a - 1)),
                          str(rng.randint(10 ** (len_b - 1) if len_b > 1 else 0, 10 ** len_b - 1))))
        failures = 0
        for left, right in cases:
            got = decode(shape(path, f"{left}*{right}="))
            if got != str(int(left) * int(right)):
                failures += 1
                if failures <= 5:
                    print("FAIL", left, right, got, int(left) * int(right))
        print(f"W={width}: {len(cases)} cases, {failures} failures")
        print("chained text:", decode(shape(path, "99 12*34= 5*6=")))
    except Exception as error:
        print("error:", error)
        raise


if __name__ == "__main__":
    main()
