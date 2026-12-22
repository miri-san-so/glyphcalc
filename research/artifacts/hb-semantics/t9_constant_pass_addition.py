"""Test 9: N-digit addition in a CONSTANT number of lookups (3 passes + 10 nested setters),
using the fact that digit a_i and its partner b_i are always exactly |B|+1 glyphs apart.

Input grammar for this prototype: <A digits> '+' <B digits> '=' with 1 <= |B| <= |A| <= MAX_DIGITS.
Pass TAG (Type 8, right-to-left):  B digits get their position p from the right (B_x_p);
                                   '+' learns m = |B| (OP_m); A digits learn m (A_x_m).
Pass PAIR (Type 6, left-to-right): A_x_m looks ahead exactly m+1 glyphs; if a B_y_* is there it
                                   becomes S_{x+y} via nested lookup ADD_y, otherwise S_x.
Pass CARRY (Type 8, right-to-left): S_v + carry from the right -> R_d_c (digit d, carry-out c).
"""
import random
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import shape_cli, shape_py, make_single_subtable, make_chain_format3, make_lookup, build_font_programmatic
from fontTools.ttLib.tables import otTables
from fontTools.otlLib import builder as otl_builder

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
MAX_DIGITS = int(sys.argv[1]) if len(sys.argv) > 1 else 30

raw_digits = [f"d{digit}" for digit in range(10)]
b_glyphs = {(digit, position): f"B_{digit}_{position}" for position in range(1, MAX_DIGITS + 1) for digit in range(10)}
op_glyphs = {length: f"OP_{length}" for length in range(1, MAX_DIGITS + 1)}
a_glyphs = {(digit, length): f"A_{digit}_{length}" for length in range(1, MAX_DIGITS + 1) for digit in range(10)}
sum_glyphs = [f"S_{value}" for value in range(19)]
result_glyphs = {(digit, carry): f"R_{digit}_{carry}" for carry in range(2) for digit in range(10)}
glyph_names = (raw_digits + ["plus", "eq"] + list(b_glyphs.values()) + list(op_glyphs.values())
               + list(a_glyphs.values()) + sum_glyphs + list(result_glyphs.values()))
glyph_map = {".notdef": 0}
glyph_map.update({name: index + 1 for index, name in enumerate(glyph_names)})
all_glyphs = [".notdef"] + glyph_names
cmap = {**{ord(str(digit)): f"d{digit}" for digit in range(10)}, ord("+"): "plus", ord("="): "eq"}


def reverse_subtable(coverage_to_output, lookahead_sets):
    """Build a Type 8 subtable; coverage order is glyph-id order, Substitute aligned to it.

    Args:
        coverage_to_output: dict input glyph -> output glyph.
        lookahead_sets: list of glyph-name lists (text order).

    Returns:
        otTables.ReverseChainSingleSubst.
    """
    try:
        subtable = otTables.ReverseChainSingleSubst()
        subtable.Format = 1
        ordered_inputs = sorted(coverage_to_output, key=lambda name: glyph_map[name])
        subtable.Coverage = otl_builder.buildCoverage(ordered_inputs, glyph_map)
        subtable.BacktrackCoverage = []
        subtable.LookAheadCoverage = [otl_builder.buildCoverage(glyph_set, glyph_map) for glyph_set in lookahead_sets]
        subtable.Substitute = [coverage_to_output[name] for name in ordered_inputs]
        return subtable
    except Exception as error:
        raise RuntimeError(f"reverse subtable failed: {error}") from error


# Lookup indices: 0..9 = ADD_y (nested), 10 = TAG, 11 = PAIR, 12 = CARRY.
lookups = []
for addend in range(10):
    lookups.append(make_lookup(1, [make_single_subtable(
        {a_glyphs[(digit, length)]: f"S_{digit + addend}" for digit in range(10) for length in range(1, MAX_DIGITS + 1)})]))

tag_subtables = [reverse_subtable({f"d{digit}": b_glyphs[(digit, 1)] for digit in range(10)}, [["eq"]])]
for position in range(1, MAX_DIGITS):
    tag_subtables.append(reverse_subtable({f"d{digit}": b_glyphs[(digit, position + 1)] for digit in range(10)},
                                          [[b_glyphs[(digit, position)] for digit in range(10)]]))
for length in range(1, MAX_DIGITS + 1):
    tag_subtables.append(reverse_subtable({"plus": op_glyphs[length]}, [[b_glyphs[(digit, length)] for digit in range(10)]]))
    tag_subtables.append(reverse_subtable({f"d{digit}": a_glyphs[(digit, length)] for digit in range(10)},
                                          [[op_glyphs[length]] + [a_glyphs[(digit, length)] for digit in range(10)]]))
lookups.append(make_lookup(8, tag_subtables))

pair_subtables = []
for length in range(1, MAX_DIGITS + 1):
    for addend in range(10):
        lookahead = [all_glyphs] * length + [[b_glyphs[(addend, position)] for position in range(1, MAX_DIGITS + 1)]]
        pair_subtables.append(make_chain_format3([], [[a_glyphs[(digit, length)] for digit in range(10)]],
                                                 lookahead, [(0, addend)], glyph_map))
pair_subtables.append(make_chain_format3([], [list(a_glyphs.values())], [], [(0, 0)], glyph_map))
lookups.append(make_lookup(6, pair_subtables))

carry_in = [result_glyphs[(digit, 1)] for digit in range(10)]
carry_subtables = [
    reverse_subtable({f"S_{value}": result_glyphs[((value + 1) % 10, (value + 1) // 10)] for value in range(19)}, [carry_in]),
    reverse_subtable({f"S_{value}": result_glyphs[(value % 10, value // 10)] for value in range(19)}, []),
]
lookups.append(make_lookup(8, carry_subtables))

font_path = f"{FONT_DIR}/t9_addition_{MAX_DIGITS}.ttf"
stats = build_font_programmatic(glyph_names, cmap, lookups, [10, 11, 12], font_path)
subtable_total = sum(len(lookup.SubTable) for lookup in lookups)
print(f"MAX_DIGITS={MAX_DIGITS}: glyphs={len(all_glyphs)} lookups={len(lookups)} subtables={subtable_total} "
      f"font={stats['file_size']} B build={stats['build_seconds']:.2f}s")


def decode(shaped_names):
    """Turn shaped glyph names back into the integer the font computed (from the R_d_c glyphs).

    Args:
        shaped_names: list of glyph names.

    Returns:
        integer value or None if R glyphs are missing.
    """
    try:
        result_parts = [name for name in shaped_names if name.startswith("R_")]
        if not result_parts:
            return None
        leading_carry = result_parts[0].split("_")[2]
        digits = "".join(name.split("_")[1] for name in result_parts)
        return int(("1" if leading_carry == "1" else "") + digits)
    except Exception as error:
        raise RuntimeError(f"decode failed: {error}") from error


random_generator = random.Random(1234)
mismatches = 0
cases = 0
for _case in range(2000):
    length_a = random_generator.randint(1, MAX_DIGITS)
    length_b = random_generator.randint(1, length_a)
    operand_a = "".join(random_generator.choice("0123456789") for _digit in range(length_a))
    operand_b = "".join(random_generator.choice("0123456789") for _digit in range(length_b))
    text = f"{operand_a}+{operand_b}="
    shaped, _seconds = shape_py(font_path, text)
    cases += 1
    if decode([name for name, _cluster in shaped]) != int(operand_a) + int(operand_b):
        mismatches += 1
        if mismatches < 5:
            print("MISMATCH", text, [name for name, _cluster in shaped])
print(f"uharfbuzz 15.0.0: {cases} random cases, {mismatches} mismatches")
for text in ["129+871=", "999999999999999999999999999999+1=", "5+5=", "100+99=" ]:
    if len(text.split("+")[0]) <= MAX_DIGITS:
        names = [name for name, _cluster in shape_cli(font_path, text)]
        print(f"hb-shape 14.2.1 '{text}' -> {' '.join(names)}  => {decode(names)}")
