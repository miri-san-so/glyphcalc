#!/usr/bin/env python3
"""RT9 attack 1: is every reorder of B0 (--grid-order frequency) safe, judged statically on the compiled GSUB?

For every lookup of the reference font (v3.1) and the candidate (B0), the subtables are keyed by their content
(lookup type, coverages position by position, substitutes). The lookup must hold the same multiset of subtables
in both fonts (only the order may differ). For every pair of subtables whose relative order is inverted, the
matching sets are intersected position by position (backtrack, input, lookahead) after removing the glyphs the
lookup ignores (lookup flags, mark attachment class, mark filtering set). A pair is
  disjoint        some position has an empty intersection (no glyph sequence matches both),
  benign          they overlap but give the same output on every glyph of the input intersection,
  CONFLICT        they overlap and the output differs on some shared input glyph.
First-match semantics: at a context, v3.1 applies the first matching subtable in its order and B0 the first in
B0's order; if those two differ they both match there and their relative order is inverted, so 0 CONFLICT pairs
proves the two fonts substitute identically at every position, for every input.

Only GSUB Type 8 (reverse chaining) and Type 6 / 5 / 1 subtables are keyed; any other type in a reordered lookup
is reported as UNCHECKED.

Usage: python3 research/artifacts/rt9/static_exclusive.py --reference V31.ttf --candidate B0.ttf [--report PATH]
"""

import argparse
import itertools
import json
import sys

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.otBase import OTTableWriter

LOOKUP_EXTENSION = 7
LOOKUP_REVERSE = 8
FLAG_IGNORE_BASE = 0x0002
FLAG_IGNORE_LIGATURE = 0x0004
FLAG_IGNORE_MARK = 0x0008
FLAG_MARK_FILTERING = 0x0010
FLAG_MARK_ATTACH_MASK = 0xFF00
GLYPH_CLASS_BASE = 1
GLYPH_CLASS_LIGATURE = 2
GLYPH_CLASS_MARK = 3


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--reference", required=True)
        parser.add_argument("--candidate", required=True)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def ignored_glyphs(font, lookup):
    """Return the set of glyphs the lookup skips (its flags, mark attachment type and mark filtering set).

    Args:
        font: TTFont.
        lookup: the GSUB Lookup.
    """
    try:
        flags = lookup.LookupFlag
        if "GDEF" not in font:
            return set()
        gdef = font["GDEF"].table
        classes = gdef.GlyphClassDef.classDefs if gdef.GlyphClassDef else {}
        ignored = set()
        for glyph, glyph_class in classes.items():
            if glyph_class == GLYPH_CLASS_BASE and flags & FLAG_IGNORE_BASE:
                ignored.add(glyph)
            if glyph_class == GLYPH_CLASS_LIGATURE and flags & FLAG_IGNORE_LIGATURE:
                ignored.add(glyph)
            if glyph_class == GLYPH_CLASS_MARK:
                if flags & FLAG_IGNORE_MARK:
                    ignored.add(glyph)
                elif flags & FLAG_MARK_FILTERING:
                    filtering = gdef.MarkGlyphSetsDef.Coverage[lookup.MarkFilteringSet].glyphs
                    if glyph not in filtering:
                        ignored.add(glyph)
                elif flags & FLAG_MARK_ATTACH_MASK:
                    attach = gdef.MarkAttachClassDef.classDefs if gdef.MarkAttachClassDef else {}
                    if attach.get(glyph, 0) != (flags & FLAG_MARK_ATTACH_MASK) >> 8:
                        ignored.add(glyph)
        return ignored
    except Exception as error:
        raise RuntimeError(f"ignored_glyphs failed: {error}") from error


def real_subtables(lookup):
    """Return (lookup type, [subtables]) with Extension (Type 7) wrappers removed.

    Args:
        lookup: the GSUB Lookup.
    """
    try:
        subtables = list(lookup.SubTable)
        lookup_type = lookup.LookupType
        if lookup_type == LOOKUP_EXTENSION:
            lookup_type = subtables[0].ExtSubTable.LookupType if subtables else lookup_type
            subtables = [subtable.ExtSubTable for subtable in subtables]
        return lookup_type, subtables
    except Exception as error:
        raise RuntimeError(f"real_subtables failed: {error}") from error


def reverse_shape(subtable, ignored):
    """Return the matching shape of a Type 8 subtable: backtrack sets, input set, lookahead sets, glyph -> output.

    Args:
        subtable: ReverseChainSingleSubst.
        ignored: glyphs the lookup skips (removed from every position).
    """
    try:
        backtrack = [frozenset(coverage.glyphs) - ignored for coverage in subtable.BacktrackCoverage]
        lookahead = [frozenset(coverage.glyphs) - ignored for coverage in subtable.LookAheadCoverage]
        inputs = subtable.Coverage.glyphs
        outputs = {glyph: subtable.Substitute[index] for index, glyph in enumerate(inputs) if glyph not in ignored}
        return {"backtrack": backtrack, "input": frozenset(outputs), "lookahead": lookahead, "outputs": outputs}
    except Exception as error:
        raise RuntimeError(f"reverse_shape failed: {error}") from error


def shape_key(shape):
    """Return a hashable key of a subtable shape (its content, for matching subtables across the two fonts).

    Args:
        shape: reverse_shape result.
    """
    try:
        return (tuple(tuple(sorted(position)) for position in shape["backtrack"]),
                tuple(sorted(shape["outputs"].items())),
                tuple(tuple(sorted(position)) for position in shape["lookahead"]))
    except Exception as error:
        raise RuntimeError(f"shape_key failed: {error}") from error


def overlap(first, second):
    """Return (overlaps, conflict glyphs, size of the input intersection) of two Type 8 shapes.

    Args:
        first: reverse_shape of one subtable.
        second: reverse_shape of the other.
    """
    try:
        shared_input = first["input"] & second["input"]
        if not shared_input:
            return False, [], 0
        for side in ("backtrack", "lookahead"):
            for first_set, second_set in zip(first[side], second[side]):
                if not first_set & second_set:
                    return False, [], len(shared_input)
        conflicts = sorted(glyph for glyph in shared_input if first["outputs"][glyph] != second["outputs"][glyph])
        return True, conflicts, len(shared_input)
    except Exception as error:
        raise RuntimeError(f"overlap failed: {error}") from error


def compare_lookup(reference, candidate, index):
    """Compare one lookup of the two fonts; return its findings dictionary.

    Args:
        reference: TTFont (v3.1).
        candidate: TTFont (B0).
        index: lookup index.
    """
    try:
        reference_lookup = reference["GSUB"].table.LookupList.Lookup[index]
        candidate_lookup = candidate["GSUB"].table.LookupList.Lookup[index]
        reference_type, reference_subtables = real_subtables(reference_lookup)
        candidate_type, candidate_subtables = real_subtables(candidate_lookup)
        result = {"index": index, "type": reference_type, "subtables": len(reference_subtables)}
        if reference_lookup.LookupFlag != candidate_lookup.LookupFlag or reference_type != candidate_type:
            result["error"] = "lookup flag or type differs"
            return result
        if reference_type != LOOKUP_REVERSE:
            result["status"] = "UNCHECKED (not Type 8)"
            return result
        ignored = ignored_glyphs(reference, reference_lookup)
        result["ignored_glyphs"] = len(ignored)
        reference_shapes = [reverse_shape(sub, ignored) for sub in reference_subtables]
        candidate_shapes = [reverse_shape(sub, ignored) for sub in candidate_subtables]
        reference_keys = [shape_key(shape) for shape in reference_shapes]
        candidate_keys = [shape_key(shape) for shape in candidate_shapes]
        if sorted(reference_keys) != sorted(candidate_keys):
            result["error"] = "the subtable multisets differ (not a pure reorder)"
            return result
        if len(set(reference_keys)) != len(reference_keys):
            result["error"] = "duplicate subtables: positions are ambiguous"
            return result
        candidate_position = {key: position for position, key in enumerate(candidate_keys)}
        moved = sum(1 for position, key in enumerate(reference_keys) if candidate_position[key] != position)
        counts = {"pairs": 0, "inverted": 0, "disjoint": 0, "benign": 0, "conflict": 0}
        conflicts = []
        all_overlaps = 0
        for first_index, second_index in itertools.combinations(range(len(reference_keys)), 2):
            counts["pairs"] += 1
            overlaps, conflict_glyphs, _ = overlap(reference_shapes[first_index], reference_shapes[second_index])
            if overlaps:
                all_overlaps += 1
            first_new = candidate_position[reference_keys[first_index]]
            second_new = candidate_position[reference_keys[second_index]]
            if first_new < second_new:
                continue
            counts["inverted"] += 1
            if not overlaps:
                counts["disjoint"] += 1
            elif not conflict_glyphs:
                counts["benign"] += 1
            else:
                counts["conflict"] += 1
                conflicts.append({"reference_positions": [first_index, second_index],
                                  "candidate_positions": [first_new, second_new],
                                  "glyphs": conflict_glyphs[:5]})
        result.update({"status": "reordered" if moved else "identical", "moved_subtables": moved,
                       "overlapping_pairs_any_order": all_overlaps, **counts, "conflicts": conflicts[:20]})
        return result
    except Exception as error:
        raise RuntimeError(f"compare_lookup({index}) failed: {error}") from error


def lookup_bytes(font, index):
    """Return the compiled bytes of one GSUB lookup (to find the lookups that differ at all).

    Args:
        font: TTFont.
        index: lookup index.
    """
    try:
        writer = OTTableWriter()
        font["GSUB"].table.LookupList.Lookup[index].compile(writer, font)
        return writer.getAllData()
    except Exception as error:
        raise RuntimeError(f"lookup_bytes({index}) failed: {error}") from error


def main(argv=None):
    """Compare every GSUB lookup of the two fonts and print / write the findings.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        reference = TTFont(arguments.reference)
        candidate = TTFont(arguments.candidate)
        reference_count = len(reference["GSUB"].table.LookupList.Lookup)
        if reference_count != len(candidate["GSUB"].table.LookupList.Lookup):
            raise RuntimeError("the lookup counts differ")
        if reference.getGlyphOrder() != candidate.getGlyphOrder():
            raise RuntimeError("the glyph orders differ")
        findings = []
        for index in range(reference_count):
            if lookup_bytes(reference, index) == lookup_bytes(candidate, index):
                continue
            finding = compare_lookup(reference, candidate, index)
            findings.append(finding)
            print(json.dumps({key: value for key, value in finding.items() if key != "conflicts"}))
            for conflict in finding.get("conflicts", []):
                print("  CONFLICT", conflict)
        print(f"lookups {reference_count}, differing {len(findings)}")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump({"reference": arguments.reference, "candidate": arguments.candidate,
                           "lookups": reference_count, "findings": findings}, report_file, indent=1)
        return 1 if any(finding.get("conflict") or finding.get("error") for finding in findings) else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
