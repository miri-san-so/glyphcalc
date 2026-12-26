"""Glyph streams of the multiplication register (v4.0, D67) after each of its lookups, and the walk of the serial
long division (v4.0, D68) read back from the real glyph streams."""
import json
import os
import re

from common import FONT, LOOKUPS, Shaper, truncated_paths, WORK

REGISTER_EXAMPLES = ["512*512=", "12*34="]
# Serial divisions shown as walk tables: a 2-digit divisor with a repetend, one that ends, a 4-digit divisor that is
# cut, a 4-digit divisor that ends.
DIVISION_EXAMPLES = ["1000/37=", "1/12=", "1/1234=", "7/1250="]
REGISTER_TAIL = ["MUL_REG_READ", "ZEROS", "REVEAL"]
PLACES = 28
INTEGER_PLACES = 20
SLOT = re.compile(r"^ksqs(\d)(\d)$")
CELL = re.compile(r"^ks[ct](\d+)$")
TOKEN = re.compile(r"^kstk(\d+)$")
COMMIT_LAST_TRIAL = 3


def register_stages(text):
    """Return the lookups after which the register of a product is shown, in order.

    Args:
        text: the product line, like 12*34=.
    """
    try:
        digits_b = len(re.split(r"[*×]", text.rstrip("="))[1])
        stages = ["PAD", "MUL_LOAD_A", "MUL_B_OPEN"]
        for place in range(digits_b):
            if place >= 1:
                stages.append(f"MUL_SHIFT_{place}")
            stages += [f"MUL_XB_{place}", f"MUL_ACC_{place}"]
        return stages + REGISTER_TAIL
    except Exception as error:
        raise RuntimeError(f"register_stages({text}) failed: {error}") from error


def build_grid_streams():
    """Return {example: {"stages": [lookup, ...], "names": {lookup: glyph names}}}."""
    try:
        paths = truncated_paths(FONT, "regular")
        result = {}
        for text in REGISTER_EXAMPLES:
            stages = register_stages(text)
            names = {}
            for stage in stages:
                names[stage] = Shaper(paths[LOOKUPS.index(stage) + 1]).shape(text)[0]
            result[text] = {"stages": stages, "names": names}
        return result
    except Exception as error:
        raise RuntimeError(f"build_grid_streams failed: {error}") from error


def place_state(names):
    """Return (quotient digit of the newest slot, remainder as a digit string, completion token) of a stream
    taken after a place's last trial.

    Args:
        names: glyph names after KS_COMMIT{p}_3.
    """
    try:
        slots = [SLOT.match(name) for name in names if SLOT.match(name)]
        cells = [CELL.match(name) for name in names if CELL.match(name)]
        token = [TOKEN.match(name) for name in names if TOKEN.match(name)]
        digit = int(slots[-1][1])
        remainder = "".join(match[1][-1] for match in cells)
        return digit, remainder.lstrip("0") or "0", int(token[0][1])
    except Exception as error:
        raise RuntimeError(f"place_state failed: {error}") from error


def division_walk(text, paths, final_shaper):
    """Return the walk of one serial division: one row per place, checked against Python's own division.

    Args:
        text: a line like 1000/37=.
        paths: the truncated font paths.
        final_shaper: a shaper of the whole font.
    """
    try:
        dividend_text, divisor_text = text.rstrip("=").split("/")
        dividend, divisor = int(dividend_text), int(divisor_text)
        padded = dividend_text.rjust(INTEGER_PLACES, "0")
        rows = []
        previous = 0
        for place in range(1, PLACES + 1):
            count = LOOKUPS.index(f"KS_COMMIT{place}_{COMMIT_LAST_TRIAL}") + 1
            digit, remainder, token = place_state(Shaper(paths[count]).shape(text)[0])
            brought = int(padded[place - 1]) if place <= INTEGER_PLACES else 0
            working = previous * 10 + brought
            if digit * divisor + int(remainder) != working:
                raise RuntimeError(f"{text}: place {place}: {digit}*{divisor}+{remainder} != {working}")
            rows.append({"place": place, "kind": "integer" if place <= INTEGER_PLACES else "fraction",
                         "down": brought, "working": str(working), "digit": digit, "remainder": remainder,
                         "token": token})
            previous = int(remainder)
        first = next(index for index, row in enumerate(rows) if row["working"] != "0")
        return {"input": text, "glyphs": len(final_shaper.shape(text)[0]), "skipped": first, "phases": rows[first:]}
    except Exception as error:
        raise RuntimeError(f"division_walk({text}) failed: {error}") from error


def build_division_tables():
    """Return the walk tables of DIVISION_EXAMPLES."""
    try:
        paths = truncated_paths(FONT, "regular")
        final = Shaper(paths[-1])
        return {text: division_walk(text, paths, final) for text in DIVISION_EXAMPLES}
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
        print(text, table["glyphs"], "glyphs; skipped places", table["skipped"])
        for phase in table["phases"]:
            print("   ", phase)
