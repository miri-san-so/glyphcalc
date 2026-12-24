#!/usr/bin/env python3
"""v3.3-speed: is the combined build's final output v3.2's on every input checked (research/speed-dummy.md §7)?

The candidate (shared grid + KDIV_NULLS) has 44 more glyphs than v3.2, all after v3.2's last glyph, so every v3.2
glyph keeps its ID. A 2-digit division's operator is `kd2Op_slash` / `kd2Op_divide` instead of `kdOp_*`: the same
drawing and advance (checked once, below). The candidate's final stream is therefore mapped glyph by glyph to v3.2's
IDs: same name -> same ID, `kd2Op_*` -> `kdOp_*`, and any other `kd2*` glyph -> -1 (it must never survive to the
output). Then the (glyph, cluster, x advance) streams of the full fonts must be equal, with one normalisation on both
sides: a CASCADE output cell `kdvo{d}_{tag}` / `kdvF{d}_{tag}` compares by its family and digit only. A dummy top
cell is written as `kdvo0_I0` / `kdvo9_I0` / `kdvF0_I0` (idle tag) where v3.2 computed the same digit with a
subtraction or addition tag (`kdvo0_S0`, `kdvo9_A0`, ...); the tag is CASCADE's own carry bookkeeping for the cell to
its left, and the dummy is the leftmost cell of its row. Every one of these cells has advance 0.

Modes:
    exhaustive  every `A/B=` with A, B in 0..999 (Strict: with the '=' start marker), plain and ss02; --shard/--shards
    corpus      RT9's corpus (rt9/dynamic_streams.corpus: random A of 1..20 digits over B of 1..3 digits, leading
                zeros, limits, prose, packed lines, RT8's lines) plus 1..12 copies of five grid divisions on one line;
                plain, ss01 and ss02
    context     RT8's left-context fuzz (rt8/context_rt8.corpus), plain and ss02

Usage:
    python3 research/artifacts/v3.3-speed/compare_final.py --mode exhaustive --reference V32.ttf --candidate NEW.ttf
        --style Regular [--shard 0 --shards 1] [--report PATH]
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rt9"))
sys.path.insert(0, os.path.join(HERE, "..", "rt8"))

import uharfbuzz  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

import re  # noqa: E402

import dynamic_streams  # noqa: E402

CELL_PATTERN = re.compile(r"^(kdvo|kdvF)(\d)_[A-Za-z]+\d+$")

MODE_EXHAUSTIVE = "exhaustive"
MODE_CORPUS = "corpus"
MODE_CONTEXT = "context"
OPERAND_LIMIT = 1000
STRICT_STYLE = "Strict"
STRICT_PREFIX = "="
MAX_LISTED = 20
GLYPH_IDS_SUFFIX = ".glyphids.json"
GLYPH_IDS_KEY = "glyph_names_by_id"
SMALL_PREFIX = "kd2"
SMALL_OPERATOR_PREFIX = "kd2Op_"
OPERATOR_PREFIX = "kdOp_"
NO_GLYPH = -1
PACKED_BODIES = ("1000/37=", "1/97=", "17/50=", "1000/123=", "12345678901234567890/77=")
PACKED_MAX = 12
EXHAUSTIVE_FEATURES = ("plain", "ss02")
CORPUS_FEATURES = ("plain", "ss01", "ss02")


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--mode", choices=(MODE_EXHAUSTIVE, MODE_CORPUS, MODE_CONTEXT), required=True)
        parser.add_argument("--reference", required=True, help="v3.2 TTF (its .glyphids.json beside it)")
        parser.add_argument("--candidate", required=True, help="combined TTF (its .glyphids.json beside it)")
        parser.add_argument("--style", default="Regular")
        parser.add_argument("--shard", type=int, default=0)
        parser.add_argument("--shards", type=int, default=1)
        parser.add_argument("--random", type=int, default=400)
        parser.add_argument("--seed", type=int, default=33)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def glyph_names(ttf_path):
    """Return the internal glyph names by glyph ID of a font (from its glyph-ID map).

    Args:
        ttf_path: TTF path.
    """
    try:
        with open(ttf_path[:-len(".ttf")] + GLYPH_IDS_SUFFIX, encoding="utf-8") as handle:
            return json.load(handle)[GLYPH_IDS_KEY]
    except Exception as error:
        raise RuntimeError(f"glyph_names({ttf_path}) failed: {error}") from error


def canonical(name):
    """Return the comparison key of a glyph name: a CASCADE output cell becomes its family and digit.

    Args:
        name: internal glyph name.
    """
    try:
        match = CELL_PATTERN.match(name)
        return f"{match[1]}{match[2]}" if match else name
    except Exception as error:
        raise RuntimeError(f"canonical({name}) failed: {error}") from error


def id_map(reference_path, candidate_path):
    """Return a list mapping each candidate glyph ID to the comparison key of v3.2's glyph for the same output.

    Args:
        reference_path: v3.2 TTF.
        candidate_path: combined TTF.
    """
    try:
        mapping = []
        for name in glyph_names(candidate_path):
            if name.startswith(SMALL_OPERATOR_PREFIX):
                name = OPERATOR_PREFIX + name[len(SMALL_OPERATOR_PREFIX):]
            elif name.startswith(SMALL_PREFIX):
                mapping.append(str(NO_GLYPH))
                continue
            mapping.append(canonical(name))
        return mapping
    except Exception as error:
        raise RuntimeError(f"id_map failed: {error}") from error


def operators_identical(candidate_path):
    """Return True if every kd2Op_* glyph has the outline and advance of its kdOp_* glyph in the candidate.

    Args:
        candidate_path: combined TTF.
    """
    try:
        font = TTFont(candidate_path)
        order = font.getGlyphOrder()
        names = glyph_names(candidate_path)
        by_name = {name: order[glyph_id] for glyph_id, name in enumerate(names)}
        glyf = font["glyf"]
        same = True
        for name in names:
            if not name.startswith(SMALL_OPERATOR_PREFIX):
                continue
            big = OPERATOR_PREFIX + name[len(SMALL_OPERATOR_PREFIX):]
            small_glyph, big_glyph = by_name[name], by_name[big]
            same &= glyf[small_glyph].compile(glyf) == glyf[big_glyph].compile(glyf)
            same &= font["hmtx"][small_glyph] == font["hmtx"][big_glyph]
        return bool(same)
    except Exception as error:
        raise RuntimeError(f"operators_identical failed: {error}") from error


def inkless_glyph_ids(path):
    """Return the set of glyph IDs of a font that draw nothing (no contours, no components).

    Args:
        path: TTF path.
    """
    try:
        font = TTFont(path)
        glyf = font["glyf"]
        return {glyph_id for glyph_id, name in enumerate(font.getGlyphOrder())
                if glyf[name].numberOfContours == 0}
    except Exception as error:
        raise RuntimeError(f"inkless_glyph_ids({path}) failed: {error}") from error


def invisible_difference(first, second, first_raw, second_raw, first_inkless, second_inkless):
    """Return True if two equal-length streams differ only where both glyphs have advance 0 and draw nothing.

    Args:
        first, second: normalised streams.
        first_raw, second_raw: the raw (glyph ID, cluster, advance) streams.
        first_inkless, second_inkless: inkless glyph IDs of each font.
    """
    try:
        if len(first) != len(second):
            return False
        for left, right, left_raw, right_raw in zip(first, second, first_raw, second_raw):
            if left == right:
                continue
            if left[1:] != right[1:] or left[2] != 0:
                return False
            if left_raw[0] not in first_inkless or right_raw[0] not in second_inkless:
                return False
        return True
    except Exception as error:
        raise RuntimeError(f"invisible_difference failed: {error}") from error


def load_font(path):
    """Return a uharfbuzz Font for a TTF path.

    Args:
        path: TTF path.
    """
    try:
        with open(path, "rb") as font_file:
            return uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob(font_file.read())))
    except Exception as error:
        raise RuntimeError(f"load_font({path}) failed: {error}") from error


def final_stream(font, text, features, mapping=None):
    """Shape one line; return the tuple of (glyph ID, cluster, x advance), IDs mapped through mapping if given.

    Args:
        font: uharfbuzz Font.
        text: the line.
        features: feature dictionary.
        mapping: candidate ID -> v3.2 ID list, or None.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, features)
        return tuple((mapping[info.codepoint] if mapping else info.codepoint, info.cluster, position.x_advance)
                     for info, position in zip(buffer.glyph_infos, buffer.glyph_positions))
    except Exception as error:
        raise RuntimeError(f"final_stream failed: {error}") from error


def mode_lines(arguments):
    """Return [(feature name, line)] for the mode.

    Args:
        arguments: parsed arguments.
    """
    try:
        prefix = STRICT_PREFIX if arguments.style == STRICT_STYLE else ""
        if arguments.mode == MODE_EXHAUSTIVE:
            lines = [f"{prefix}{dividend}/{divisor}=" for dividend in range(arguments.shard, OPERAND_LIMIT,
                                                                            arguments.shards)
                     for divisor in range(OPERAND_LIMIT)]
            return [(feature, line) for feature in EXHAUSTIVE_FEATURES for line in lines]
        if arguments.mode == MODE_CORPUS:
            lines = [entry[1] if isinstance(entry, tuple) else entry
                     for entry in dynamic_streams.corpus(arguments.style, arguments.random, arguments.seed, 1500)]
            lines += [prefix + " ".join([body] * count) for body in PACKED_BODIES for count in range(1, PACKED_MAX + 1)]
            return [(feature, line) for feature in CORPUS_FEATURES for line in lines]
        import context_rt8
        lines = context_rt8.corpus(arguments.style, arguments.random, arguments.seed)
        return [(feature, line) for feature in EXHAUSTIVE_FEATURES for line in lines]
    except Exception as error:
        raise RuntimeError(f"mode_lines failed: {error}") from error


def main(argv=None):
    """Compare and print (and optionally save) the summary."""
    try:
        arguments = parse_arguments(argv)
        started = time.perf_counter()
        mapping = id_map(arguments.reference, arguments.candidate)
        reference_mapping = [canonical(name) for name in glyph_names(arguments.reference)]
        reference = load_font(arguments.reference)
        candidate = load_font(arguments.candidate)
        reference_inkless = inkless_glyph_ids(arguments.reference)
        candidate_inkless = inkless_glyph_ids(arguments.candidate)
        compared, differences, invisible = 0, [], 0
        for feature_name, line in mode_lines(arguments):
            features = dynamic_streams.FEATURE_SETS[feature_name]
            compared += 1
            first = final_stream(reference, line, features, reference_mapping)
            second = final_stream(candidate, line, features, mapping)
            if first != second:
                hidden = invisible_difference(first, second, final_stream(reference, line, features),
                                              final_stream(candidate, line, features), reference_inkless,
                                              candidate_inkless)
                invisible += 1 if hidden else 0
                differences.append({"feature": feature_name, "line": line, "only_zero_advance_inkless": hidden})
        summary = {"mode": arguments.mode, "style": arguments.style, "shard": arguments.shard,
                   "shards": arguments.shards, "lines_compared": compared, "different": len(differences),
                   "different_only_in_zero_advance_inkless_glyphs": invisible,
                   "small_operators_identical_to_kdOp": operators_identical(arguments.candidate),
                   "differences": differences[:MAX_LISTED], "seconds": round(time.perf_counter() - started, 1)}
        print(json.dumps({key: value for key, value in summary.items() if key != "differences"}), flush=True)
        for entry in differences[:MAX_LISTED]:
            print("DIFF", entry)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(summary, handle, indent=1)
        return 1 if differences else 0
    except Exception as error:
        print(f"compare_final failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
