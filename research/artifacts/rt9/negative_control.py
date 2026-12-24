#!/usr/bin/env python3
"""RT9 negative control of static_exclusive.py: write a copy of the reference font whose KDIV_CASCADE (lookup 127)
has one overlapping pair of subtables swapped (a row-1 digit rule and its no-lookahead fallback), so the checker
must report a CONFLICT, and a copy with one disjoint pair swapped, which it must pass.

Usage: python3 research/artifacts/rt9/negative_control.py REFERENCE.ttf OUT_CONFLICT.ttf OUT_DISJOINT.ttf
"""

import itertools
import sys

from fontTools.ttLib import TTFont

import static_exclusive

CASCADE_INDEX = 127


def swapped_copy(source, target, want_conflict):
    """Swap the first adjacent-or-not pair of CASCADE subtables that overlaps with a conflict (or is disjoint).

    Args:
        source: reference TTF path.
        target: output TTF path.
        want_conflict: True to swap an overlapping, conflicting pair; False a disjoint pair.
    """
    try:
        font = TTFont(source)
        lookup = font["GSUB"].table.LookupList.Lookup[CASCADE_INDEX]
        _, subtables = static_exclusive.real_subtables(lookup)
        shapes = [static_exclusive.reverse_shape(sub, set()) for sub in subtables]
        for first, second in itertools.combinations(range(len(shapes)), 2):
            overlaps, conflicts, _ = static_exclusive.overlap(shapes[first], shapes[second])
            if (want_conflict and conflicts) or (not want_conflict and not overlaps):
                lookup.SubTable[first], lookup.SubTable[second] = lookup.SubTable[second], lookup.SubTable[first]
                font.save(target)
                return first, second
        raise RuntimeError("no such pair")
    except Exception as error:
        raise RuntimeError(f"swapped_copy failed: {error}") from error


if __name__ == "__main__":
    try:
        print("conflict pair swapped:", swapped_copy(sys.argv[1], sys.argv[2], True))
        print("disjoint pair swapped:", swapped_copy(sys.argv[1], sys.argv[3], False))
    except Exception as error:
        print(f"negative_control failed: {error}")
        sys.exit(1)
