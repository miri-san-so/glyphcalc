"""3-pass adder variant: unconditional slot insertion -> FETCH-B+TAG (type 8) -> ADD (type 8, IgnoreLigatures)."""
import random
import sys
from adder import glyph_sets, result_name, decode
from common import BASE_CMAP, DIGIT_NAMES, build_font, shape, cls

RAW_OTHER = ["plus", "minus", "times", "equal", "space", "period"]


def make_fea(width):
    """Generate FEA for the 3-pass adder of maximum width `width`.

    :param width: maximum operand width W
    :return: (fea text, glyph list)
    """
    try:
        groups = glyph_sets()
        all_glyphs = [".notdef"] + DIGIT_NAMES + RAW_OTHER + sum((groups[key] for key in groups if key != "DIG"), []) + ["INV"]
        lines = [f"@ANY = {cls(all_glyphs)};", f"@DIG = {cls(DIGIT_NAMES)};"]
        for key in ("A", "BV", "SX", "R"):
            lines.append(f"@{key} = {cls(groups[key])};")
        lines.append("table GDEF { GlyphClassDef , @BV, , ; } GDEF;")
        lines.append(f"lookup INS {{ sub equal by EQV {' '.join(['STOP'] + ['S'] * width)}; }} INS;")
        any_run = " ".join(["@ANY"] * (width + 1))
        lines.append("lookup FETCHB {")
        lines.append("  rsub S' SE by SE;")
        for digit in range(10):
            lines.append(f"  rsub d{digit} {any_run} S' by S{digit};")
        lines.append("  rsub S' by SE;")
        lines.append("  rsub @DIG' EQV by @BV;")
        lines.append("  rsub @DIG' @BV by @BV;")
        lines.append("  rsub @DIG plus' @BV by OPT;")
        lines.append("  rsub @DIG' OPT by @A;")
        lines.append("  rsub @DIG' @A by @A;")
        lines.append("} FETCHB;")
        in_class = cls(groups["SX"] + ["SE"])
        any_a = " ".join(["@ANY"] * (width + 2))
        any_a_short = " ".join(["@ANY"] * width)

        def look(carry, exhausted):
            """Lookahead class of processed result glyphs."""
            names = [f"r{d}c{carry}e{exhausted}" for d in range(10)] + (["RB"] if carry == 0 and exhausted == 1 else [])
            return cls(names)

        def outs(add, exhausted, blank):
            """Substitutes for S0..S9,SE."""
            values = [result_name(d + add, exhausted) for d in range(10)]
            values.append("RB" if blank and add == 0 else result_name(add, exhausted))
            return cls(values)
        lines.append("lookup ADD {")
        lines.append("  lookupflag IgnoreLigatures;")
        lines.append(f"  rsub [{in_class[1:-1]} STOP]' [INV @DIG @A OPT EQV] by INV;")
        for carry in (0, 1):
            lines.append(f"  rsub {in_class}' {look(carry, 1)} by {outs(carry, 1, True)};")
        for carry in (0, 1):
            for digit in range(10):
                lines.append(f"  rsub A{digit} {any_a} {in_class}' {look(carry, 0)} by {outs(carry + digit, 0, False)};")
            lines.append(f"  rsub {in_class}' {look(carry, 0)} by {outs(carry, 1, True)};")
        for digit in range(10):
            lines.append(f"  rsub A{digit} OPT EQV {any_a_short} {in_class}' by {outs(digit, 0, False)};")
        lines.append(f"  rsub @A {any_a} STOP' {look(0, 0)} by OVF;")
        lines.append(f"  rsub @A {any_a} STOP' {look(1, 0)} by OVF;")
        lines.append(f"  rsub STOP' {cls([n for n in groups['R'] if 'c1' in n])} by r1c0e1;")
        lines.append(f"  rsub STOP' {cls(groups['R'] + ['RB'])} by RB;")
        lines.append(f"  rsub [{in_class[1:-1]} STOP]' by INV;")
        lines.append("} ADD;")
        lines.append("feature calt { lookup INS; lookup FETCHB; lookup ADD; } calt;")
        return "\n".join(lines), all_glyphs
    except Exception as error:
        raise RuntimeError(f"fea generation failed: {error}") from error


def main():
    """Build and test the 3-pass adder."""
    try:
        width = int(sys.argv[1])
        fea, glyphs = make_fea(width)
        path = f"adder3_W{width}.ttf"
        build_font(path, [g for g in glyphs if g != ".notdef"], BASE_CMAP, fea)
        rng = random.Random(3)
        cases = [("0", "0"), ("9" * width, "1")]
        for _ in range(150):
            la, lb = rng.randint(1, width), rng.randint(1, width)
            cases.append((str(rng.randint(10 ** (la - 1) if la > 1 else 0, 10 ** la - 1)), str(rng.randint(10 ** (lb - 1) if lb > 1 else 0, 10 ** lb - 1))))
        fails = sum(decode(shape(path, f"{a}+{b}=")) != str(int(a) + int(b)) for a, b in cases)
        print(f"W={width} 3-pass: {len(cases)} cases, {fails} failures, size {len(open(path, 'rb').read())} B")
        for text in ["12+34=5", "a=b", "x 7+8= 9+9=", "=5", "3=", "1+2=+"]:
            out = shape(path, text)
            print(repr(text), [g for g in out if g.startswith("r") or g in ("INV", "OVF")][:6], "INV" in out)
    except Exception as error:
        print("error", error)
        raise


if __name__ == "__main__":
    main()
