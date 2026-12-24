#!/usr/bin/env python3
"""speed-copy: does the KDIV_NULLS build give v3.2's glyph stream on every input (research/speed-copy.md §3)?

Two modes, both with uharfbuzz, glyph IDs compared directly (the two fonts have the same glyph order):

    exhaustive  every `A/B=` with A, B in 0..999 (Strict: with the '=' start marker), plain and ss02; the final
                (glyph ID, cluster, x advance) streams of the full fonts must be equal. --shard / --shards split A.
                --at-copy compares instead the streams right after KDIV_COPY (v3.2's rlig cut after KDIV_COPY,
                the candidate's after KDIV_NULLS and KDIV_COPY): every later lookup is the same in both fonts, so
                equal streams there mean equal outputs (budget cuts aside: test_abort_engines), and the cut fonts
                shape about ten times faster.
    dynamic     RT9's corpus (research/artifacts/rt9/dynamic_streams.py: random A of 1..20 digits over B of 1..3
                digits, leading zeros, limits, prose, packed lines, RT8's lines; plain, ss01 and ss02) on every
                rlig prefix. The candidate has one more rlig lookup (KDIV_NULLS at index j), so its prefix k is
                compared with v3.2's prefix k for k <= j, with v3.2's prefix k - 1 for k >= j + 2, and at k = j + 1
                (KDIV_NULLS run, KDIV_COPY not yet) every glyph must equal v3.2's prefix j glyph, or be kdnull
                where v3.2's prefix j + 1 (KDIV_COPY run) has kdnull too: the pass only writes what KDIV_COPY
                would have written.
    context     RT8's left-context fuzz (research/artifacts/rt8/context_rt8.py: short-A grid divisions after sums,
                products, divisions, over-limit operands, written answers, prose and separators; KDIV_NULLS reads
                exactly that left context), --random lines, plain and ss02; the final streams must be equal.

Usage:
    python3 research/artifacts/speed-copy/compare_streams.py --mode exhaustive --reference V32.ttf
        --candidate NEW.ttf --style Regular [--features plain,ss02] [--shard 0 --shards 1] [--report PATH]
        [--at-copy --candidate-display NEW.display.json]
    python3 research/artifacts/speed-copy/compare_streams.py --mode dynamic --reference V32.ttf
        --candidate NEW.ttf --candidate-display NEW.display.json --style Regular [--random 400] [--report PATH]
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rt9"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "glyphcalc", "src"))

import uharfbuzz  # noqa: E402

import constants  # noqa: E402
import dynamic_streams  # noqa: E402

MODE_EXHAUSTIVE = "exhaustive"
MODE_DYNAMIC = "dynamic"
MODE_CONTEXT = "context"
FEATURES_PLAIN = "plain"
FEATURES_SS02 = "ss02"
OPERAND_LIMIT = 1000
STRICT_STYLE = "Strict"
STRICT_PREFIX = "="
MAX_LISTED = 20
KEY_DIFFERENCES = "differences"
DISPLAY_SUFFIX = ".display.json"
GLYPH_IDS_SUFFIX = ".glyphids.json"
GLYPH_IDS_KEY = "glyph_names_by_id"


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--mode", choices=(MODE_EXHAUSTIVE, MODE_DYNAMIC, MODE_CONTEXT), required=True)
        parser.add_argument("--reference", required=True, help="v3.2 TTF")
        parser.add_argument("--candidate", required=True, help="KDIV_NULLS TTF")
        parser.add_argument("--candidate-display", default=None, help="display map of --candidate (dynamic mode)")
        parser.add_argument("--style", default="Regular")
        parser.add_argument("--features", default=f"{FEATURES_PLAIN},{FEATURES_SS02}", help="exhaustive mode")
        parser.add_argument("--at-copy", action="store_true", help="exhaustive mode: compare right after KDIV_COPY")
        parser.add_argument("--shard", type=int, default=0)
        parser.add_argument("--shards", type=int, default=1)
        parser.add_argument("--random", type=int, default=400, help="dynamic mode: random A / B lines")
        parser.add_argument("--seed", type=int, default=9)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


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


def full_stream(font, text, features):
    """Shape one line; return the tuple of (glyph ID, cluster, x advance).

    Args:
        font: uharfbuzz Font.
        text: the line.
        features: feature dictionary.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, features)
        return tuple((info.codepoint, info.cluster, position.x_advance)
                     for info, position in zip(buffer.glyph_infos, buffer.glyph_positions))
    except Exception as error:
        raise RuntimeError(f"full_stream failed: {error}") from error


def run_exhaustive(arguments):
    """Compare every A/B= with A, B in 0..999 on the full fonts; return the summary dictionary.

    Args:
        arguments: parsed arguments.
    """
    try:
        if arguments.at_copy:
            null_index, _count = null_pass_index(arguments.candidate_display)
            reference = dynamic_streams.prefix_fonts(arguments.reference)[null_index + 1]
            candidate = dynamic_streams.prefix_fonts(arguments.candidate)[null_index + 2]
        else:
            reference = load_font(arguments.reference)
            candidate = load_font(arguments.candidate)
        prefix = STRICT_PREFIX if arguments.style == STRICT_STYLE else ""
        feature_names = [name for name in arguments.features.split(",") if name]
        compared, differences = 0, []
        for feature_name in feature_names:
            features = dynamic_streams.FEATURE_SETS[feature_name]
            for dividend in range(arguments.shard, OPERAND_LIMIT, arguments.shards):
                for divisor in range(OPERAND_LIMIT):
                    line = f"{prefix}{dividend}/{divisor}="
                    compared += 1
                    if full_stream(reference, line, features) != full_stream(candidate, line, features):
                        differences.append({"feature": feature_name, "line": line})
        return {"mode": MODE_EXHAUSTIVE, "at_copy": arguments.at_copy, "style": arguments.style,
                "features": feature_names,
                "shard": arguments.shard, "shards": arguments.shards, "lines_compared": compared,
                "different": len(differences), KEY_DIFFERENCES: differences[:MAX_LISTED]}
    except Exception as error:
        raise RuntimeError(f"run_exhaustive failed: {error}") from error


def null_pass_index(display_path):
    """Return the rlig index of KDIV_NULLS in the candidate (its top-level lookups minus the display lookups).

    Args:
        display_path: the candidate's display map.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            display = json.load(display_file)
        top_level = display[constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS]
        display_only = constants.display_lookups(display.get(constants.DISPLAY_KEY_DIV_DIGITS))
        rlig = [name for name in top_level if name not in display_only]
        return rlig.index(constants.LOOKUP_KDIV_NULLS), len(rlig)
    except Exception as error:
        raise RuntimeError(f"null_pass_index({display_path}) failed: {error}") from error


def nulls_only_where_copy_nulls(before_copy, after_copy, candidate_stream, null_id):
    """Return True if the candidate's stream after KDIV_NULLS equals v3.2's before KDIV_COPY, except glyphs that
    are kdnull in the candidate and in v3.2's stream after KDIV_COPY.

    Args:
        before_copy: v3.2's (glyph ID, cluster) stream before KDIV_COPY.
        after_copy: v3.2's stream after KDIV_COPY.
        candidate_stream: the candidate's stream after KDIV_NULLS.
        null_id: glyph ID of kdnull.
    """
    try:
        if not len(before_copy) == len(after_copy) == len(candidate_stream):
            return False
        for old_glyph, copied_glyph, new_glyph in zip(before_copy, after_copy, candidate_stream):
            if new_glyph == old_glyph:
                continue
            if new_glyph[0] != null_id or copied_glyph[0] != null_id or new_glyph[1] != old_glyph[1]:
                return False
        return True
    except Exception as error:
        raise RuntimeError(f"nulls_only_where_copy_nulls failed: {error}") from error


def glyph_id_of(display_path, glyph_name):
    """Return the glyph ID of a glyph name from the build's glyph-ID map (the post table has short names).

    Args:
        display_path: the font's display map; its glyph-ID map sits beside it (.glyphids.json).
        glyph_name: glyph name.
    """
    try:
        map_path = display_path.replace(DISPLAY_SUFFIX, GLYPH_IDS_SUFFIX)
        with open(map_path, encoding="utf-8") as map_file:
            return json.load(map_file)[GLYPH_IDS_KEY].index(glyph_name)
    except Exception as error:
        raise RuntimeError(f"glyph_id_of({glyph_name}) failed: {error}") from error


def run_dynamic(arguments):
    """Compare every aligned rlig prefix over RT9's corpus; return the summary dictionary.

    Args:
        arguments: parsed arguments.
    """
    try:
        null_index, candidate_count = null_pass_index(arguments.candidate_display)
        reference_fonts = dynamic_streams.prefix_fonts(arguments.reference)
        candidate_fonts = dynamic_streams.prefix_fonts(arguments.candidate)
        if len(candidate_fonts) != len(reference_fonts) + 1 or len(candidate_fonts) != candidate_count + 1:
            raise RuntimeError(f"prefix counts {len(reference_fonts)} / {len(candidate_fonts)}, rlig {candidate_count}")
        null_id = glyph_id_of(arguments.candidate_display, constants.KDIV_GLYPH_NULL)
        lines = dynamic_streams.corpus(arguments.style, arguments.random, arguments.seed)
        compared, differences = 0, []
        for feature_name, features in dynamic_streams.FEATURE_SETS.items():
            for group, line in lines:
                reference_streams = [dynamic_streams.stream(font, line, features) for font in reference_fonts]
                differing = []
                for lookup_count, candidate_font in enumerate(candidate_fonts):
                    candidate_stream = dynamic_streams.stream(candidate_font, line, features)
                    compared += 1
                    if lookup_count <= null_index:
                        same = candidate_stream == reference_streams[lookup_count]
                    elif lookup_count == null_index + 1:
                        same = nulls_only_where_copy_nulls(reference_streams[null_index],
                                                           reference_streams[null_index + 1], candidate_stream,
                                                           null_id)
                    else:
                        same = candidate_stream == reference_streams[lookup_count - 1]
                    if not same:
                        differing.append(lookup_count)
                if differing:
                    differences.append({"feature": feature_name, "group": group, "line": line,
                                        "prefixes": differing})
        return {"mode": MODE_DYNAMIC, "style": arguments.style, "null_pass_rlig_index": null_index,
                "candidate_prefixes": len(candidate_fonts), "lines": len(lines),
                "line_feature_prefix_comparisons": compared, "different": len(differences),
                KEY_DIFFERENCES: differences[:MAX_LISTED]}
    except Exception as error:
        raise RuntimeError(f"run_dynamic failed: {error}") from error


def run_context(arguments):
    """Compare RT8's left-context fuzz lines on the full fonts; return the summary dictionary.

    Args:
        arguments: parsed arguments.
    """
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "rt8"))
        import context_rt8
        reference = load_font(arguments.reference)
        candidate = load_font(arguments.candidate)
        lines = context_rt8.corpus(arguments.style, arguments.random, arguments.seed)
        feature_names = [name for name in arguments.features.split(",") if name]
        compared, differences = 0, []
        for feature_name in feature_names:
            features = dynamic_streams.FEATURE_SETS[feature_name]
            for line in lines:
                compared += 1
                if full_stream(reference, line, features) != full_stream(candidate, line, features):
                    differences.append({"feature": feature_name, "line": line})
        return {"mode": MODE_CONTEXT, "style": arguments.style, "features": feature_names, "lines_compared": compared,
                "different": len(differences), KEY_DIFFERENCES: differences[:MAX_LISTED]}
    except Exception as error:
        raise RuntimeError(f"run_context failed: {error}") from error


def main(argv=None):
    """Run one mode and write the report; exit status 1 on any difference.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        started = time.perf_counter()
        runners = {MODE_EXHAUSTIVE: run_exhaustive, MODE_DYNAMIC: run_dynamic, MODE_CONTEXT: run_context}
        summary = runners[arguments.mode](arguments)
        summary["seconds"] = round(time.perf_counter() - started, 1)
        print(json.dumps({key: value for key, value in summary.items() if key != KEY_DIFFERENCES}))
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(summary, report_file, indent=1)
        return 1 if summary["different"] else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
