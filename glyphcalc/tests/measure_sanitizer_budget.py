#!/usr/bin/env python3
"""Measure how far the GlyphCalc GSUB is from HarfBuzz's silent GSUB-drop limits (decision D21).

HarfBuzz drops the WHOLE GSUB, without any error, when its sanitizer runs out of budget:
  * subtable cap: 16,384 lookup subtables visited, counted once per LookupList entry;
  * byte budget: about 64 x the GSUB size in checked bytes, counting shared bodies once per reference.

Method: append K extra LookupList entries that alias the entire lookup program (fontTools stores
identical lookups once, so the GSUB barely grows while the sanitizer work grows by one full walk
per copy) and binary-search the smallest K at which a canary expression stops computing.
The real font is checked (K = 0) exactly once per walk, so it uses at most 1/(K_drop + 1) of
whichever budget binds first. The static subtable count is reported against the 16,384 cap too.

Usage: python3 tests/measure_sanitizer_budget.py [--font PATH] [--report PATH]
"""

import argparse
import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

CANARY_TEXT = " 129+871="   # leading space: a valid left boundary in both Regular (loose) and Strict
CANARY_GLYPH = "res0"   # a visible result digit: only present when the whole pipeline ran
SEARCH_UPPER_BOUND = 100
# Per process: concurrent runs (run_all.sh --parallel, other checkouts) must not share it.
SCRATCH_FONT_NAME = "budget_probe.ttf"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", default=constants.TTF_PATH)
        parser.add_argument("--report", default=os.path.join(constants.REPORTS_DIR, "sanitizer_budget.json"))
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def aliased_font_bytes(font_path, copies):
    """Return (font bytes, GSUB bytes) with ``copies`` extra aliases of every lookup.

    Args:
        font_path: path of the TTF.
        copies: number of extra full copies of the LookupList entries.
    """
    try:
        font = TTFont(font_path)
        lookup_list = font["GSUB"].table.LookupList
        original_lookups = list(lookup_list.Lookup)
        lookup_list.Lookup = original_lookups * (copies + 1)
        lookup_list.LookupCount = len(lookup_list.Lookup)
        stream = io.BytesIO()
        font.save(stream)
        font_bytes = stream.getvalue()
        gsub_size = len(TTFont(io.BytesIO(font_bytes)).reader["GSUB"])
        return font_bytes, gsub_size
    except Exception as error:
        raise RuntimeError(f"aliased_font_bytes(copies={copies}) failed: {error}") from error


def canary_glyph_id(font_path):
    """Return the glyph ID of the canary glyph: through the glyph-ID map when the font has shared or no post names
    (v3.1), else through the font's own (export) names. The aliased copies keep every glyph ID.

    Args:
        font_path: path of the TTF.
    """
    try:
        id_names = constants.load_glyph_id_names(font_path)
        if id_names is None:
            font = TTFont(font_path)
            id_names = [constants.internal_glyph_name(name) for name in font.getGlyphOrder()]
        return id_names.index(CANARY_GLYPH)
    except Exception as error:
        raise RuntimeError(f"canary_glyph_id({font_path}) failed: {error}") from error


def canary_computes(font_bytes, canary_id):
    """Return True if HarfBuzz (uharfbuzz) still computes the canary with this font.

    Args:
        font_bytes: compiled font.
        canary_id: glyph ID of the canary glyph (canary_glyph_id).
    """
    try:
        import uharfbuzz

        face = uharfbuzz.Face(font_bytes)
        font = uharfbuzz.Font(face)
        buffer = uharfbuzz.Buffer()
        buffer.add_str(CANARY_TEXT)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, {})
        return any(info.codepoint == canary_id for info in buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"canary_computes failed: {error}") from error


def canary_computes_cli(font_bytes, canary_id):
    """Return True if the hb-shape CLI (HarfBuzz 14.x) still computes the canary.

    Args:
        font_bytes: compiled font.
        canary_id: glyph ID of the canary glyph (canary_glyph_id); hb-shape prints IDs (--no-glyph-names).
    """
    try:
        scratch_font = os.path.join(testlib.scratch_dir(constants.SCRATCH_LABEL_BUDGET), SCRATCH_FONT_NAME)
        with open(scratch_font, "wb") as font_file:
            font_file.write(font_bytes)
        completed = subprocess.run([constants.HB_SHAPE_BINARY, "--no-positions", "--no-clusters", "--no-glyph-names",
                                    scratch_font, CANARY_TEXT], capture_output=True, text=True, check=True)
        shaped_ids = completed.stdout.strip().strip("[]").split("|")
        return str(canary_id) in shaped_ids
    except Exception as error:
        raise RuntimeError(f"canary_computes_cli failed: {error}") from error


def find_drop_point(font_path):
    """Binary-search the smallest number of extra full aliases that makes HarfBuzz drop the GSUB.

    Args:
        font_path: path of the TTF.
    """
    try:
        canary_id = canary_glyph_id(font_path)
        working_bytes, _ = aliased_font_bytes(font_path, 0)
        if not canary_computes(working_bytes, canary_id):
            raise RuntimeError("the unmodified font does not compute the canary")
        # v4 (D68): a font with many lookups (the serial division has 370) cannot alias 100 copies (the LookupList's
        # 16-bit offsets overflow). The search needs no more copies than the subtable cap allows: past them every
        # HarfBuzz with the cap drops the GSUB, so the bound is the copies that surely exceed it, at most 100.
        subtables_per_walk = sum(lookup.SubTableCount for lookup in TTFont(font_path)["GSUB"].table.LookupList.Lookup)
        cap_copies = constants.HB_SANITIZE_MAX_SUBTABLES // max(subtables_per_walk, 1) + 1
        low, high = 0, min(SEARCH_UPPER_BOUND, cap_copies)
        high_bytes, _ = aliased_font_bytes(font_path, high)
        if canary_computes(high_bytes, canary_id):
            return None
        while high - low > 1:
            middle = (low + high) // 2
            middle_bytes, _ = aliased_font_bytes(font_path, middle)
            if canary_computes(middle_bytes, canary_id):
                low = middle
            else:
                high = middle
        return high
    except Exception as error:
        raise RuntimeError(f"find_drop_point failed: {error}") from error


def main(argv=None):
    """Measure, print and save the sanitizer headroom; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        font = TTFont(arguments.font)
        lookups = font["GSUB"].table.LookupList.Lookup
        subtables_per_walk = sum(lookup.SubTableCount for lookup in lookups)
        gsub_bytes = len(font.reader["GSUB"])
        drop_copies = find_drop_point(arguments.font)
        report = {
            "font": arguments.font,
            "gsub_bytes": gsub_bytes,
            "lookup_list_entries": len(lookups),
            "subtables_per_full_walk": subtables_per_walk,
            "subtable_cap": constants.HB_SANITIZE_MAX_SUBTABLES,
            "subtable_cap_used_percent": round(100.0 * subtables_per_walk / constants.HB_SANITIZE_MAX_SUBTABLES, 2),
            "extra_full_aliases_until_gsub_dropped": drop_copies,
        }
        if drop_copies is not None:
            walks_that_fit = drop_copies
            report["full_walks_that_fit"] = walks_that_fit
            report["headroom_factor"] = walks_that_fit
            report["budget_used_percent_upper_bound"] = round(100.0 / walks_that_fit, 2)
            subtables_at_drop = subtables_per_walk * (drop_copies + 1)
            report["subtables_visited_at_drop"] = subtables_at_drop
            report["binding_limit_at_drop"] = (
                "subtable cap (16384)" if subtables_at_drop >= constants.HB_SANITIZE_MAX_SUBTABLES
                else "byte budget (64 x GSUB size)"
            )
            last_working, _ = aliased_font_bytes(arguments.font, drop_copies - 1)
            first_failing, failing_gsub = aliased_font_bytes(arguments.font, drop_copies)
            report["gsub_bytes_at_drop"] = failing_gsub
            canary_id = canary_glyph_id(arguments.font)
            report["hb_shape_cli_agrees"] = (canary_computes_cli(last_working, canary_id)
                                             and not canary_computes_cli(first_failing, canary_id))
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=2)
        print(json.dumps(report, indent=2))
        return 0 if drop_copies is None or drop_copies >= 8 else 1
    except Exception as error:
        raise RuntimeError(f"measure_sanitizer_budget main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
