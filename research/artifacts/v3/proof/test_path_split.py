#!/usr/bin/env python3
"""Unit test of the two model branches the GlyphCalc slice never runs (review issues 1 and 7).

Usage:
    python3 research/artifacts/v3/proof/test_path_split.py

The + / - slice stays on one path per shape, so the path-split code of gsub_model.forward_pass
(restrict_cells, one branch per output length) is never exercised by the proofs. This test builds a
tiny font whose LAYOUT depends on digit values and checks the split against uharfbuzz:

    GROW  (Type 2, in rlig)     one -> one one               (a value-dependent insertion: paths split)
    CTX   (Type 6, in rlig)     one two' -> lookup TO_X      (backtrack reads the output: guards per path)
    TO_X  (Type 1, nested only) two -> x                     (reachable only through CTX's record)
    LIGA  (Type 4, under ss02)  one two -> x                 (not reachable from rlig: loaded as a stub)

For every line of two and of three digits (1,100 lines), the symbolic result evaluated at the
assignment must equal HarfBuzz's glyph ids. It also checks that the model really split (more than one
path), that every cell partitions its path guard, that the paths partition all inputs, and that
applying the unreachable Type 4 lookup raises instead of being skipped.
Exit 0 when everything holds.
"""

import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import gsub_model  # noqa: E402
import mdd  # noqa: E402
import prove_addsub  # noqa: E402

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString  # noqa: E402
from fontTools.fontBuilder import FontBuilder  # noqa: E402
from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: E402
import uharfbuzz  # noqa: E402

DIGIT_NAMES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
EXTRA_GLYPH = "x"
NOTDEF = ".notdef"
UNITS_PER_EM = 1000
ADVANCE = 500
FEATURE_SOURCE = """
table GDEF { GlyphClassDef [zero one two three four five six seven eight nine x], , , ; } GDEF;
lookup GROW { sub one by one one; } GROW;
lookup TO_X { sub two by x; } TO_X;
lookup CTX { sub one two' lookup TO_X; } CTX;
lookup LIGA { sub one two by x; } LIGA;
feature rlig { lookup GROW; lookup CTX; } rlig;
feature ss02 { lookup LIGA; } ss02;
"""
LINE_LENGTHS = (2, 3)
FONT_FILE_NAME = "path-split-test.ttf"
REPORT_FILE_NAME = "test_path_split.json"


def build_test_font(font_path):
    """Build the tiny test font (empty outlines, digits and x mapped in cmap) and save it.

    Args:
        font_path: output TTF path.
    """
    try:
        glyph_order = [NOTDEF] + DIGIT_NAMES + [EXTRA_GLYPH]
        builder = FontBuilder(UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        cmap = {ord(str(digit)): name for digit, name in enumerate(DIGIT_NAMES)}
        cmap[ord(EXTRA_GLYPH)] = EXTRA_GLYPH
        builder.setupCharacterMap(cmap)
        empty = TTGlyphPen(None).glyph()
        builder.setupGlyf({name: empty for name in glyph_order})
        builder.setupHorizontalMetrics({name: (ADVANCE, 0) for name in glyph_order})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "PathSplitTest", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        addOpenTypeFeaturesFromString(builder.font, FEATURE_SOURCE)
        builder.save(font_path)
        return font_path
    except Exception as error:
        raise RuntimeError(f"build_test_font failed: {error}") from error


def harfbuzz_glyphs(font_path, text):
    """Return HarfBuzz's glyph ids for ``text`` with default features.

    Args:
        font_path: TTF path.
        text: line.
    """
    try:
        with open(font_path, "rb") as handle:
            font = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, {})
        return [info.codepoint for info in buffer.glyph_infos]
    except Exception as error:
        raise RuntimeError(f"harfbuzz_glyphs({text!r}) failed: {error}") from error


def check_length(model, font_path, length):
    """Check every line of ``length`` digits; return a report dict.

    Args:
        model: FontModel of the test font.
        font_path: TTF path.
        length: number of digits.
    """
    try:
        manager = mdd.MddManager(length)
        items = list(range(length))
        paths = model.shape_symbolic(manager, items)
        coverage = manager.disjunction_all(path.guard for path in paths)
        overlap = mdd.FALSE
        seen = mdd.FALSE
        for path in paths:
            overlap = manager.disjunction(overlap, manager.conjunction(seen, path.guard))
            seen = manager.disjunction(seen, path.guard)
        mismatches = []
        for digits in itertools.product(range(pc.RADIX), repeat=length):
            text = "".join(str(digit) for digit in digits)
            expected = harfbuzz_glyphs(font_path, text)
            actual = model.evaluate_paths(manager, paths, list(digits))
            if actual != expected:
                mismatches.append({"line": text, "model": actual, "harfbuzz": expected})
        return {
            "length": length,
            "lines": pc.RADIX ** length,
            "paths": len(paths),
            "path_lengths": sorted({len(path.cells) for path in paths}),
            "paths_partition_inputs": coverage == mdd.TRUE and overlap == mdd.FALSE,
            pc.KEY_BROKEN_CELLS: prove_addsub.broken_cell_partitions(manager, paths),
            pc.KEY_MISMATCHES: len(mismatches),
            "first_mismatches": mismatches[:5],
        }
    except Exception as error:
        raise RuntimeError(f"check_length({length}) failed: {error}") from error


def unreachable_raises(model):
    """Return (index of the ss02 Type 4 lookup, True if applying it raises).

    Args:
        model: FontModel of the test font.
    """
    try:
        stubs = [lookup.index for lookup in model.lookups if lookup.kind == pc.LOOKUP_KIND_UNREACHABLE]
        if len(stubs) != 1:
            raise ValueError(f"expected one unreachable lookup, found {stubs}")
        manager = mdd.MddManager(1)
        paths = [gsub_model.Path(mdd.TRUE, [{model.cmap[ord("1")]: mdd.TRUE}])]
        try:
            model.apply_lookup(manager, paths, stubs[0])
        except RuntimeError:
            return stubs[0], True
        return stubs[0], False
    except Exception as error:
        raise RuntimeError(f"unreachable_raises failed: {error}") from error


def main():
    """Build the font, run the checks, write results/test_path_split.json; return the exit code."""
    try:
        build_dir = os.path.join(pc.BUILD_DIR, "path-split-test")
        os.makedirs(build_dir, exist_ok=True)
        font_path = build_test_font(os.path.join(build_dir, FONT_FILE_NAME))
        model = gsub_model.FontModel(font_path)
        reports = [check_length(model, font_path, length) for length in LINE_LENGTHS]
        stub_index, raised = unreachable_raises(model)
        passed = raised and all(report["paths"] > 1 and report["paths_partition_inputs"]
                                and report[pc.KEY_BROKEN_CELLS] == 0 and report[pc.KEY_MISMATCHES] == 0
                                for report in reports)
        summary = {"rlig_lookups": model.feature_lookups, "reachable_lookups": sorted(model.reachable),
                   "unreachable_lookup": stub_index, "unreachable_lookup_raises_when_applied": raised,
                   "harfbuzz": uharfbuzz.__version__, "lengths": reports, "passed": passed}
        os.makedirs(pc.RESULTS_DIR, exist_ok=True)
        with open(os.path.join(pc.RESULTS_DIR, REPORT_FILE_NAME), "w", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2)
        print(json.dumps(summary))
        return 0 if passed else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
