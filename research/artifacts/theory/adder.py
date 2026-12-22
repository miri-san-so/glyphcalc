"""O(1)-pass adder: 4 top-level GSUB lookups for any operand width up to W.

Passes: TAG (type 8) -> CONFIRM+INSERT (type 6 calling type 1 / type 2)
        -> FETCH-B (type 8, distance W+2) -> ADD (type 8, IgnoreLigatures, distance W+3).
"""
import random
import sys
import time
from common import BASE_CMAP, DIGIT_NAMES, build_font, shape, cls

RAW_OTHER = ["plus", "minus", "times", "equal", "space", "period"]


def glyph_sets():
    """Return the glyph name groups used by the adder.

    :return: dict of group name -> list of glyph names
    """
    try:
        groups = {
            "DIG": DIGIT_NAMES,
            "A": [f"A{index}" for index in range(10)],
            "B": [f"B{index}" for index in range(10)],
            "BV": [f"Bv{index}" for index in range(10)],
            "SX": [f"S{index}" for index in range(10)],
            "R": [f"r{digit}c{carry}e{exh}" for exh in (0, 1) for carry in (0, 1) for digit in range(10)],
            "MISC": ["OPT", "EQT", "EQG", "EQV", "S", "STOP", "SE", "RB", "OVF"],
        }
        return groups
    except Exception as error:
        raise RuntimeError(error) from error


def result_name(total, exhausted):
    """Name of the result glyph for a column total (0..19) and A-exhausted flag.

    :param total: column value including carry-in
    :param exhausted: 1 if operand A is exhausted at this column
    :return: glyph name
    """
    try:
        return f"r{total % 10}c{total // 10}e{exhausted}"
    except TypeError as error:
        raise ValueError("bad total") from error


def make_fea(width):
    """Generate the FEA source for an adder of maximum operand width `width`.

    :param width: maximum digits per operand (W); K = W+1 result slots are inserted
    :return: FEA text
    """
    try:
        groups = glyph_sets()
        all_glyphs = [".notdef"] + DIGIT_NAMES + RAW_OTHER + sum((groups[key] for key in groups if key != "DIG"), [])
        lines = [f"@ANY = {cls(all_glyphs)};", f"@DIG = {cls(DIGIT_NAMES)};"]
        for key in ("A", "B", "BV", "SX", "R"):
            lines.append(f"@{key} = {cls(groups[key])};")
        lines.append("table GDEF { GlyphClassDef , @BV, , ; } GDEF;")
        # TAG: right-to-left finite-state tagger
        lines.append("lookup TAG {")
        lines.append("  rsub equal' @DIG by EQG;")
        lines.append("  rsub @DIG equal' by EQT;")
        lines.append("  rsub @DIG' EQT by @B;")
        lines.append("  rsub @DIG' @B by @B;")
        lines.append("  rsub @DIG plus' @B by OPT;")
        lines.append("  rsub @DIG' OPT by @A;")
        lines.append("  rsub @DIG' @A by @A;")
        lines.append("} TAG;")
        lines.append("lookup BVAL { sub @B by @BV; } BVAL;")
        slots = " ".join(["STOP"] + ["S"] * width)
        lines.append(f"lookup INS {{ sub EQT by EQV {slots}; }} INS;")
        lines.append("lookup CONFIRM {")
        lines.append("  sub [OPT @BV] @B' lookup BVAL;")
        lines.append("  sub @BV EQT' lookup INS;")
        lines.append("} CONFIRM;")
        # FETCH-B: slot r_k reads b_k at distance K+1 = W+2
        any_run = " ".join(["@ANY"] * (width + 1))
        lines.append("lookup FETCHB {")
        lines.append("  rsub S' SE by SE;")
        for digit in range(10):
            lines.append(f"  rsub Bv{digit} {any_run} S' by S{digit};")
        lines.append("  rsub S' by SE;")
        lines.append("} FETCHB;")
        # ADD: slot reads a_k at distance K+2 = W+3 in the view with Bv (ligature class) hidden
        in_class = cls(groups["SX"] + ["SE"])
        any_run_a = " ".join(["@ANY"] * (width + 2))

        def lookahead_class(carry, exhausted):
            """Class of processed result glyphs with given carry/exhausted flags."""
            names = [f"r{digit}c{carry}e{exhausted}" for digit in range(10)]
            if carry == 0 and exhausted == 1:
                names.append("RB")
            return cls(names)

        def outputs(add, exhausted, blank_if_zero):
            """Substitute list for the input class S0..S9,SE."""
            values = [result_name(digit + add, exhausted) for digit in range(10)]
            values.append("RB" if blank_if_zero and add == 0 else result_name(add, exhausted))
            return cls(values)

        lines.append("lookup ADD {")
        lines.append("  lookupflag IgnoreLigatures;")
        for carry in (0, 1):
            lines.append(f"  rsub {in_class}' {lookahead_class(carry, 1)} by {outputs(carry, 1, True)};")
        for carry in (0, 1):
            for digit in range(10):
                lines.append(f"  rsub A{digit} {any_run_a} {in_class}' {lookahead_class(carry, 0)} by {outputs(carry + digit, 0, False)};")
            lines.append(f"  rsub {in_class}' {lookahead_class(carry, 0)} by {outputs(carry, 1, True)};")
        for digit in range(10):
            lines.append(f"  rsub A{digit} {any_run_a} {in_class}' by {outputs(digit, 0, False)};")
        lines.append(f"  rsub {in_class}' by {outputs(0, 1, False)};")
        all_r = cls(groups["R"] + ["RB"])
        lines.append(f"  rsub @A {any_run_a} STOP' {lookahead_class(0, 0)} by OVF;")
        lines.append(f"  rsub @A {any_run_a} STOP' {lookahead_class(1, 0)} by OVF;")
        carry_one = cls([name for name in groups["R"] if "c1" in name])
        lines.append(f"  rsub STOP' {carry_one} by r1c0e1;")
        lines.append(f"  rsub STOP' {all_r} by RB;")
        lines.append("} ADD;")
        lines.append("feature calt { lookup TAG; lookup CONFIRM; lookup FETCHB; lookup ADD; } calt;")
        return "\n".join(lines), all_glyphs
    except Exception as error:
        raise RuntimeError(f"fea generation failed: {error}") from error


def decode(glyphs):
    """Decode the result digits rendered after EQV.

    :param glyphs: shaped glyph names
    :return: result string (or 'OVF' / None)
    """
    try:
        if "EQV" not in glyphs:
            return None
        tail = glyphs[glyphs.index("EQV") + 1:]
        if "OVF" in tail:
            return "OVF"
        digits = [name[1] for name in tail if name.startswith("r") and name != "RB"]
        return "".join(digits)
    except ValueError:
        return None


def main():
    """Build an adder for width W (argv[1]) and run random tests (argv[2] count)."""
    try:
        width = int(sys.argv[1]) if len(sys.argv) > 1 else 20
        trials = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        fea, glyphs = make_fea(width)
        path = f"adder_W{width}.ttf"
        start = time.time()
        build_font(path, [name for name in glyphs if name != ".notdef"], BASE_CMAP, fea)
        print(f"built {path} in {time.time() - start:.1f}s")
        rng = random.Random(width)
        failures = 0
        cases = [("0", "0"), ("9" * width, "9" * width), ("1", "9" * width), ("9" * width, "1"), ("5", "5")]
        for _ in range(trials):
            len_a, len_b = rng.randint(1, width), rng.randint(1, width)
            cases.append((str(rng.randint(10 ** (len_a - 1) if len_a > 1 else 0, 10 ** len_a - 1)),
                          str(rng.randint(10 ** (len_b - 1) if len_b > 1 else 0, 10 ** len_b - 1))))
        shape_time = 0.0
        for left, right in cases:
            started = time.time()
            glyphs_out = shape(path, f"{left}+{right}=")
            shape_time += time.time() - started
            got = decode(glyphs_out)
            want = str(int(left) + int(right))
            if got != want:
                failures += 1
                if failures <= 5:
                    print("FAIL", left, right, got, want, glyphs_out[-8:])
        print(f"W={width}: {len(cases)} cases, {failures} failures, mean hb-shape wall {1000 * shape_time / len(cases):.1f} ms")
        for text in ["12+34=", "12+34=5", "1+2", "x 7+8= 9+9=", "123=", "99 1+1=", f"{'1' * (width + 1)}+1="]:
            print(repr(text), decode(shape(path, text)))
    except Exception as error:
        print("error:", error)
        raise


if __name__ == "__main__":
    main()
