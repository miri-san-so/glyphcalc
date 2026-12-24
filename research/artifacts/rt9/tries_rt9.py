#!/usr/bin/env python3
"""RT9 attack 5b: a deterministic cost proxy of KDIV_CASCADE, to search for lines that B0 makes SLOWER.

The stream that enters KDIV_CASCADE (lookup 127) is taken from uharfbuzz on a copy of the font whose rlig stops
just before it (plain features only). KDIV_CASCADE (Type 8, no lookup flag) is then simulated in Python with each
font's subtable order: from the last glyph to the first, the first subtable whose input coverage, backtrack (the
unsubstituted glyphs on the left) and lookahead (the already substituted glyphs on the right) match is applied.
The simulated result must equal uharfbuzz's stream after the lookup (checked per line, both fonts).

Proxy: tries = for every position, the number of subtables tried (the matching one's index + 1, or all of them
when none matches); covered_tries counts only the subtables whose input coverage holds the glyph (HarfBuzz skips
the others by coverage lookup / digest). The ratio B0 / v3.1 per line finds the lines where the reorder costs more.

Usage: python3 research/artifacts/rt9/tries_rt9.py --reference V31.ttf --candidate B0.ttf [--random 3000]
          [--seed 5] [--report PATH]
"""

import argparse
import json
import random
import struct
import sys

import uharfbuzz
from fontTools.ttLib import TTFont

import dynamic_streams
import static_exclusive

CASCADE_INDEX = 127
CASCADE_RLIG_POSITION = 25
MAX_A_DIGITS = 20
FIXED_LINES = ("1000/37=", "1/97=", "17/50=", "1000/123=", "1/128=", "999/999=", "12345678901234567890/999=",
               "1/7=", "99999999999999999999/101=", "1/999=", "5/007=", "88888888888888888888/889=")


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--reference", required=True)
        parser.add_argument("--candidate", required=True)
        parser.add_argument("--random", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=5)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def cut_font(path, lookup_count):
    """Return a uharfbuzz Font of the TTF with rlig cut to its first lookup_count lookups.

    Args:
        path: TTF path.
        lookup_count: rlig lookups kept.
    """
    try:
        with open(path, "rb") as font_file:
            patched = bytearray(font_file.read())
        offsets, _ = dynamic_streams.rlig_count_offsets(bytes(patched))
        for offset in offsets:
            struct.pack_into(">H", patched, offset, lookup_count)
        return uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob(bytes(patched))))
    except Exception as error:
        raise RuntimeError(f"cut_font failed: {error}") from error


def cascade_shapes(path):
    """Return the Type 8 shapes of KDIV_CASCADE in the font's order, with glyph IDs instead of names.

    Args:
        path: TTF path.
    """
    try:
        font = TTFont(path)
        glyph_ids = {name: index for index, name in enumerate(font.getGlyphOrder())}
        lookup = font["GSUB"].table.LookupList.Lookup[CASCADE_INDEX]
        _, subtables = static_exclusive.real_subtables(lookup)
        shapes = []
        for subtable in subtables:
            shape = static_exclusive.reverse_shape(subtable, set())
            shapes.append({"backtrack": [frozenset(glyph_ids[name] for name in position)
                                         for position in shape["backtrack"]],
                           "input": frozenset(glyph_ids[name] for name in shape["input"]),
                           "lookahead": [frozenset(glyph_ids[name] for name in position)
                                         for position in shape["lookahead"]],
                           "outputs": {glyph_ids[name]: glyph_ids[out] for name, out in shape["outputs"].items()}})
        return shapes
    except Exception as error:
        raise RuntimeError(f"cascade_shapes failed: {error}") from error


def simulate(shapes, glyphs):
    """Apply a Type 8 lookup to a glyph list; return (result, tries, covered tries).

    Args:
        shapes: the subtables in order (cascade_shapes).
        glyphs: glyph IDs entering the lookup.
    """
    try:
        result = list(glyphs)
        tries = 0
        covered_tries = 0
        for position in range(len(result) - 1, -1, -1):
            glyph = result[position]
            for index, shape in enumerate(shapes):
                tries += 1
                if glyph not in shape["input"]:
                    continue
                covered_tries += 1
                backtrack = shape["backtrack"]
                lookahead = shape["lookahead"]
                if position < len(backtrack) or position + len(lookahead) >= len(result):
                    continue
                if any(result[position - 1 - offset] not in allowed for offset, allowed in enumerate(backtrack)):
                    continue
                if any(result[position + 1 + offset] not in allowed for offset, allowed in enumerate(lookahead)):
                    continue
                result[position] = shape["outputs"][glyph]
                break
        return result, tries, covered_tries
    except Exception as error:
        raise RuntimeError(f"simulate failed: {error}") from error


def glyph_list(font, text):
    """Return the glyph IDs of a plain shaping.

    Args:
        font: uharfbuzz Font.
        text: the line.
    """
    try:
        return [glyph for glyph, _ in dynamic_streams.stream(font, text, {})]
    except Exception as error:
        raise RuntimeError(f"glyph_list failed: {error}") from error


def main(argv=None):
    """Simulate both orders over the corpus and report the cost proxy.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        before = cut_font(arguments.reference, CASCADE_RLIG_POSITION)
        after = cut_font(arguments.reference, CASCADE_RLIG_POSITION + 1)
        orders = {"v31": cascade_shapes(arguments.reference), "b0": cascade_shapes(arguments.candidate)}
        random_source = random.Random(arguments.seed)
        lines = list(FIXED_LINES)
        for _ in range(arguments.random):
            lines.append(f"{dynamic_streams.random_number(random_source, 1, MAX_A_DIGITS)}/"
                         f"{dynamic_streams.random_number(random_source, 1, 3)}=")
        rows = []
        mismatches = []
        for line in lines:
            entering = glyph_list(before, line)
            expected = glyph_list(after, line)
            row = {"line": line}
            for label, shapes in orders.items():
                result, tries, covered = simulate(shapes, entering)
                if result != expected:
                    mismatches.append((label, line))
                row[label] = tries
                row[label + "_covered"] = covered
            row["ratio"] = round(row["b0"] / row["v31"], 3) if row["v31"] else 1.0
            row["covered_ratio"] = round(row["b0_covered"] / row["v31_covered"], 3) if row["v31_covered"] else 1.0
            rows.append(row)
        worse = sorted(rows, key=lambda row: -row["ratio"])
        grid_rows = [row for row in rows if row["v31_covered"]]
        grid_worse = sorted(grid_rows, key=lambda row: -row["ratio"])
        total_v31 = sum(row["v31"] for row in rows)
        total_b0 = sum(row["b0"] for row in rows)
        summary = {"lines": len(rows), "simulator_mismatches": len(mismatches),
                   "total_ratio": round(total_b0 / total_v31, 3),
                   "lines_b0_more_tries": sum(1 for row in rows if row["b0"] > row["v31"]),
                   "lines_b0_more_covered_tries": sum(1 for row in rows if row["b0_covered"] > row["v31_covered"]),
                   "grid_lines": len(grid_rows),
                   "grid_ratio_range": [grid_worse[-1]["ratio"], grid_worse[0]["ratio"]] if grid_rows else None,
                   "grid_covered_ratio_max": max((row["covered_ratio"] for row in grid_rows), default=None),
                   "worst": worse[:15], "worst_grid": grid_worse[:10], "best": worse[-5:],
                   "fixed": [row for row in rows if row["line"] in FIXED_LINES]}
        print(json.dumps({key: value for key, value in summary.items() if key not in ("worst", "worst_grid", "best", "fixed")}))
        for row in summary["fixed"] + grid_worse[:10]:
            print(row)
        if mismatches:
            print("SIMULATOR MISMATCH", mismatches[:5])
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(summary, handle, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
