"""Full glyph streams per rlig prefix for the multiplication grid examples, and the phases of the division
grid (D58; K = 3 with the v3.1 trims, D62) read back from the real glyph streams."""
import json
import os
import re

from common import FONT, LOOKUPS, Shaper, truncated_paths, WORK, constants

GRID_EXAMPLES = ["512*512=", "12*34="]
# Grid divisions shown as long-division tables: one exact decimal with a repetend, one cut with '…'.
DIVISION_EXAMPLES = ["1000/37=", "1/97=", "1/12="]
DIVISOR_DIGITS = constants.DEFAULT_DIV_DIGITS
ROW_CELLS = DIVISOR_DIGITS + 2
# One phase block: 5 rows of K + 2 cells and 4 heads (5K + 14; v3.0 had a dividend glyph more, 5K + 15).
BLOCK_GLYPHS = 5 * ROW_CELLS + 4
HEAD = re.compile(r"^kdhd(\d)_(\d+)_(\d)$")
CELL_DIGIT = re.compile(r"^kd(?:vo|vF|c)(\d)_")
FRACTION_HOLDER = re.compile(r"^kdfd(\d)([HPBC])$")
POINT_HOLDER = re.compile(r"^kdpt([IF])$")
QUOTIENT_DIGIT = re.compile(r"^kdqr(\d)$")
STATUS_WORDS = {"H": "hidden", "P": "shown", "B": "barred", "C": "cut"}
GRID_OPERATOR_PREFIXES = ("kdOp_", "kd2Op_")


def build_grid_streams():
    """Return {example: [names after k lookups for k = 0..n]}."""
    try:
        shapers = [Shaper(path) for path in truncated_paths(FONT, "regular")]
        result = {}
        for text in GRID_EXAMPLES:
            result[text] = [shaper.shape(text)[0] for shaper in shapers]
        return result
    except Exception as error:
        raise RuntimeError(f"build_grid_streams failed: {error}") from error


def cell_digit(name):
    """Return the digit a grid cell holds, or None.

    Args:
        name: glyph name.
    """
    try:
        match = CELL_DIGIT.match(name)
        return int(match[1]) if match else None
    except Exception as error:
        raise RuntimeError(f"cell_digit({name}) failed: {error}") from error


def parse_block(tokens, dividend):
    """Decode one phase block: [row 5: c_{K+1} .. c_0] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1].

    v3.1 (`--div-trim`, D62): a block has no dividend glyph; row 1's c_0 carries the dividend digit, so the
    caller passes it (A's digit for an integer phase, 0 for a fraction phase).

    Args:
        tokens: the block's glyph names, left to right (BLOCK_GLYPHS of them).
        dividend: the digit this phase brings down.
    """
    try:
        row5 = tokens[:ROW_CELLS]
        head4 = tokens[ROW_CELLS]
        heads = [tokens[ROW_CELLS + (ROW_CELLS + 1) * step] for step in range(4)]
        partials = []
        for head in heads[1:][::-1]:
            match = HEAD.match(head)
            partials.append([int(match[2]), int(match[3])] if match else None)
        block = {"dividend": dividend, "partials": partials, "row5": row5, "head4": head4}
        remainder_digits = [cell_digit(name) for name in row5[-DIVISOR_DIGITS:]]
        block["remainder"] = int("".join(str(digit) for digit in remainder_digits)) \
            if None not in remainder_digits else None
        if row5[0].startswith(constants.KDIV_PREFIX_DECISION):
            block["decision"] = row5[0][len(constants.KDIV_PREFIX_DECISION):]
            block["summary"] = row5[1][len(constants.KDIV_PREFIX_SUMMARY):]
        match = FRACTION_HOLDER.match(head4)
        if match:
            block["digit"], block["status"] = int(match[1]), STATUS_WORDS[match[2]]
        match = POINT_HOLDER.match(head4)
        if match:
            block["point"] = "integer" if match[1] == constants.KDIV_POINT_INTEGER else "fraction"
        match = HEAD.match(head4)
        if match:
            block["partials"].append([int(match[2]), int(match[3])])
        return block
    except Exception as error:
        raise RuntimeError(f"parse_block failed: {error}") from error


def division_phases(text, final_names, qread_names):
    """Return the phases of a grid division in long-division order (most significant first).

    Args:
        text: the input line.
        final_names: glyph names after every rlig lookup.
        qread_names: glyph names after KDIV_QREAD (the quotient rods still hold kdqr digits).
    """
    try:
        # v3.3 (shared grid, research/speed-dummy.md): a 2-digit divisor has its own operator glyph, kd2Op_*; its
        # blocks have the same 29-glyph layout (the top cell is a dummy that CASCADE sets to 0 or 9).
        operator = next(index for index, name in enumerate(final_names) if name.startswith(GRID_OPERATOR_PREFIXES))
        grid = []
        for name in final_names[operator + 1:]:
            if name == constants.KDIV_GLYPH_NULL or name.startswith(constants.KDIV_PREFIX_B_CONFIRMED) \
                    or name == constants.KDIV_GLYPH_B_PAD:
                break
            grid.append(name)
        if len(grid) % BLOCK_GLYPHS:
            raise ValueError(f"grid of {len(grid)} glyphs is not whole blocks of {BLOCK_GLYPHS}")
        a_digits = [int(character) for character in text.split("/")[0]]
        fraction_count = constants.KDIV_FRACTION_DIGITS
        if len(grid) // BLOCK_GLYPHS != len(a_digits) + fraction_count:
            raise ValueError(f"{len(grid) // BLOCK_GLYPHS} blocks for |A| = {len(a_digits)}")
        # Blocks left to right: fraction phases F .. 1 (dividend 0), then A's digits from least to most significant.
        dividends = [0] * fraction_count + a_digits[::-1]
        blocks = [parse_block(grid[index * BLOCK_GLYPHS:(index + 1) * BLOCK_GLYPHS], dividends[index])
                  for index in range(len(grid) // BLOCK_GLYPHS)]
        equal = next(index for index, name in enumerate(qread_names) if name.startswith("kdEq"))
        rods = []
        for name in qread_names[equal + 1:]:
            if not name.startswith(constants.KDIV_PREFIX_QUOTIENT_DIGIT):
                break
            rods.append(name)
        quotient = [int(QUOTIENT_DIGIT.match(name)[1]) if QUOTIENT_DIGIT.match(name) else None for name in rods]
        integer_count = len(blocks) - fraction_count
        phases = []
        # Blocks left to right: fraction phase F .. 1, then slot 1 .. slot |A|; long division runs right to left.
        for position, block in enumerate(reversed(blocks)):
            if position < integer_count:
                slot = integer_count - position
                block.update({"kind": "integer", "slot": slot, "digit": quotient[-slot]})
            else:
                block.update({"kind": "fraction", "phase": position - integer_count + 1})
            del block["row5"], block["head4"]
            phases.append(block)
        return {"input": text, "glyphs": len(final_names), "phases": phases}
    except Exception as error:
        raise RuntimeError(f"division_phases({text}) failed: {error}") from error


def build_division_tables():
    """Return the long-division tables of DIVISION_EXAMPLES."""
    try:
        paths = truncated_paths(FONT, "regular")
        final = Shaper(paths[-1])
        qread = Shaper(paths[LOOKUPS.index(constants.LOOKUP_KDIV_QREAD) + 1])
        return {text: division_phases(text, final.shape(text)[0], qread.shape(text)[0])
                for text in DIVISION_EXAMPLES}
    except Exception as error:
        raise RuntimeError(f"build_division_tables failed: {error}") from error


if __name__ == "__main__":
    streams = build_grid_streams()
    with open(os.path.join(WORK, "grid_streams.json"), "w", encoding="utf-8") as handle:
        json.dump(streams, handle)
    tables = build_division_tables()
    with open(os.path.join(WORK, "division_tables.json"), "w", encoding="utf-8") as handle:
        json.dump(tables, handle)
    for text, table in tables.items():
        print(text, table["glyphs"], "glyphs")
        for phase in table["phases"]:
            print("   ", phase)
    final = streams["512*512="][-1]
    print(len(final), final[-8:])
