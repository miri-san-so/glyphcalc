"""Context-capped adder: every lookup has context span <= C; passes = 2*ceil(K/C) + 3.

Hidden lane cells (marks) are inserted next to each operand digit; in a view that shows only one
operand's cells plus the result slots (IgnoreBaseGlyphs + UseMarkFilteringSet), a type-8 pass shifts the
whole lane tape right by c <= C positions. After a total shift of K the slot r_k holds a_k (resp. b_k).
"""
import random
import sys
from common import BASE_CMAP, DIGIT_NAMES, build_font, shape, cls

RAW_OTHER = ["plus", "minus", "times", "equal", "space", "period"]
LANE = [str(digit) for digit in range(10)] + ["X"]


def lane_value(symbol):
    """Numeric value of a lane symbol (X counts as 0).

    :param symbol: '0'..'9' or 'X'
    :return: int
    """
    try:
        return 0 if symbol == "X" else int(symbol)
    except ValueError as error:
        raise ValueError(f"bad lane {symbol}") from error


def make_fea(width, context):
    """Generate FEA for a W-digit adder whose lookups use context span <= `context`.

    :param width: max operand width W (K = W+1 slots)
    :param context: maximum backtrack length C used by the conveyor passes
    :return: (fea text, glyph list, pass count)
    """
    try:
        slots_k = width + 1
        cell_a = [f"ca{u}" for u in LANE]
        cell_b = [f"cb{v}" for v in LANE]
        slot_names = [f"s{u}_{v}" for u in LANE for v in LANE]
        results = [f"r{d}c{c}a{ea}b{eb}" for d in range(10) for c in (0, 1) for ea in (0, 1) for eb in (0, 1)] + ["RB"]
        tags = [f"A{d}" for d in range(10)] + [f"B{d}" for d in range(10)] + [f"Bv{d}" for d in range(10)]
        all_glyphs = [".notdef"] + DIGIT_NAMES + RAW_OTHER + tags + ["OPT", "EQT", "EQG", "EQV"] + cell_a + cell_b + slot_names + results
        lines = [f"@ANY = {cls(all_glyphs)};", f"@DIG = {cls(DIGIT_NAMES)};",
                 f"@A = {cls(tags[:10])};", f"@B = {cls(tags[10:20])};", f"@BV = {cls(tags[20:])};",
                 f"@CA = {cls(cell_a)};", f"@CB = {cls(cell_b)};", f"@SL = {cls(slot_names)};",
                 f"@VIEWA = {cls(cell_a + slot_names)};", f"@VIEWB = {cls(cell_b + slot_names)};",
                 "table GDEF { GlyphClassDef " + cls([g for g in all_glyphs if g not in cell_a + cell_b + slot_names and g != '.notdef']) + ", , [@CA @CB @SL], ; } GDEF;"]
        lines += ["lookup TAG {", "  rsub equal' @DIG by EQG;", "  rsub @DIG equal' by EQT;",
                  "  rsub @DIG' EQT by @B;", "  rsub @DIG' @B by @B;", "  rsub @DIG plus' @B by OPT;",
                  "  rsub @DIG' OPT by @A;", "  rsub @DIG' @A by @A;", "} TAG;"]
        for digit in range(10):
            lines.append(f"lookup AF{digit} {{ sub A{digit} by caX A{digit} ca{digit}; }} AF{digit};")
            lines.append(f"lookup AN{digit} {{ sub A{digit} by A{digit} ca{digit}; }} AN{digit};")
            lines.append(f"lookup BF{digit} {{ sub B{digit} by cbX Bv{digit} cb{digit}; }} BF{digit};")
            lines.append(f"lookup BN{digit} {{ sub B{digit} by Bv{digit} cb{digit}; }} BN{digit};")
        lines.append(f"lookup INS {{ sub EQT by EQV {' '.join(['sX_X'] * slots_k)}; }} INS;")
        lines.append("lookup CONFIRM {")
        for digit in range(10):
            lines.append(f"  sub [@A @CA] A{digit}' lookup AN{digit};")
            lines.append(f"  sub A{digit}' lookup AF{digit};")
            lines.append(f"  sub OPT B{digit}' lookup BF{digit};")
            lines.append(f"  sub [@BV @CB] B{digit}' lookup BN{digit};")
        lines.append("  sub [@BV @CB] EQT' lookup INS;")
        lines.append("} CONFIRM;")
        order = ["TAG", "CONFIRM"]
        steps = []
        remaining = slots_k
        while remaining > 0:
            steps.append(min(context, remaining))
            remaining -= steps[-1]
        for phase, cells, view in (("A", cell_a, "@VIEWA"), ("B", cell_b, "@VIEWB")):
            inputs = cells + slot_names
            for index, step in enumerate(steps):
                name = f"SHIFT{phase}{index}"
                lines.append(f"lookup {name} {{")
                lines.append(f"  lookupflag IgnoreBaseGlyphs UseMarkFilteringSet {view};")
                pad = " ".join([view] * (step - 1))
                for source in LANE:
                    if phase == "A":
                        sources = [f"ca{source}"] + [f"s{source}_{v}" for v in LANE]
                        outputs = [f"ca{source}" for _ in cells] + [f"s{source}_{name_s.split('_')[1]}" for name_s in slot_names]
                    else:
                        sources = [f"cb{source}"] + [f"s{u}_{source}" for u in LANE]
                        outputs = [f"cb{source}" for _ in cells] + [f"{name_s.split('_')[0]}_{source}" for name_s in slot_names]
                    lines.append(f"  rsub {cls(sources)} {pad} {cls(inputs)}' by {cls(outputs)};")
                if phase == "A":
                    fallback = ["caX" for _ in cells] + [f"sX_{name_s.split('_')[1]}" for name_s in slot_names]
                else:
                    fallback = ["cbX" for _ in cells] + [f"{name_s.split('_')[0]}_X" for name_s in slot_names]
                lines.append(f"  rsub {cls(inputs)}' by {cls(fallback)};")
                lines.append(f"}} {name};")
                order.append(name)

        def add_outputs(carry, ex_a, ex_b, first):
            """Result glyphs for every slot glyph given incoming carry/exhaustion state."""
            outs = []
            for name_s in slot_names:
                u, v = name_s[1:].split("_")
                new_a = 1 if (ex_a or u == "X") else 0
                new_b = 1 if (ex_b or v == "X") else 0
                total = carry + (0 if new_a else lane_value(u)) + (0 if new_b else lane_value(v))
                if new_a and new_b and total == 0 and not first:
                    outs.append("RB")
                else:
                    outs.append(f"r{total % 10}c{total // 10}a{new_a}b{new_b}")
            return cls(outs)
        lines.append("lookup ADD {")
        for carry in (0, 1):
            for ex_a in (0, 1):
                for ex_b in (0, 1):
                    look = [f"r{d}c{carry}a{ex_a}b{ex_b}" for d in range(10)]
                    if carry == 0 and ex_a == 1 and ex_b == 1:
                        look.append("RB")
                    lines.append(f"  rsub @SL' {cls(look)} by {add_outputs(carry, ex_a, ex_b, False)};")
        lines.append(f"  rsub @SL' by {add_outputs(0, 0, 0, True)};")
        lines.append("} ADD;")
        order.append("ADD")
        lines.append("feature calt { " + " ".join(f"lookup {name};" for name in order) + " } calt;")
        return "\n".join(lines), all_glyphs, len(order)
    except Exception as error:
        raise RuntimeError(f"fea generation failed: {error}") from error


def decode(glyphs):
    """Decode result digits after EQV.

    :param glyphs: shaped glyph names
    :return: digits string or None
    """
    try:
        if "EQV" not in glyphs:
            return None
        tail = glyphs[glyphs.index("EQV") + 1:]
        return "".join(name[1] for name in tail if name.startswith("r"))
    except ValueError:
        return None


def main():
    """Build context-capped adders for (W, C) pairs and test them."""
    try:
        width = int(sys.argv[1])
        trials = int(sys.argv[3]) if len(sys.argv) > 3 else 100
        for context in [int(value) for value in sys.argv[2].split(",")]:
            fea, glyphs, passes = make_fea(width, context)
            path = f"conv_W{width}_C{context}.ttf"
            build_font(path, [name for name in glyphs if name != ".notdef"], BASE_CMAP, fea)
            rng = random.Random(context)
            cases = [("0", "0"), ("9" * width, "1"), ("1", "9" * width)]
            for _ in range(trials):
                len_a, len_b = rng.randint(1, width), rng.randint(1, width)
                cases.append((str(rng.randint(10 ** (len_a - 1) if len_a > 1 else 0, 10 ** len_a - 1)),
                              str(rng.randint(10 ** (len_b - 1) if len_b > 1 else 0, 10 ** len_b - 1))))
            failures = 0
            for left, right in cases:
                got = decode(shape(path, f"x {left}+{right}= 7+8="))
                want = str(int(left) + int(right)) + "15"
                if got != want:
                    failures += 1
                    if failures <= 3:
                        print("FAIL", left, right, got, want)
            print(f"W={width} C={context}: top-level lookups={passes}, glyphs={len(glyphs)}, size={len(open(path, 'rb').read())}B, {len(cases)} cases, {failures} failures")
    except Exception as error:
        print("error:", error)
        raise


if __name__ == "__main__":
    main()
