"""Measure GSUB statistics and HarfBuzz stress behaviour for the generated test fonts.

Usage: python3.12 measure_fonts.py
Prints, per font: glyph count, lookup count, subtable count, GSUB byte size; then checks
long lines with many expressions (buffer growth / max_ops limits) for correctness and time.
"""

import subprocess
import time

from fontTools.ttLib import TTFont

HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"


def gsub_statistics(font_path):
    """Return (glyph_count, lookup_count, subtable_count, gsub_bytes) for one font file."""
    try:
        font = TTFont(font_path)
        gsub_table = font["GSUB"].table
        lookups = gsub_table.LookupList.Lookup
        subtable_count = sum(lookup.SubTableCount for lookup in lookups)
        gsub_bytes = len(font.reader["GSUB"])
        return len(font.getGlyphOrder()), len(lookups), subtable_count, gsub_bytes
    except Exception as error:
        raise RuntimeError(f"statistics failed for {font_path}") from error


def shape_glyph_count(font_path, text):
    """Shape text once; return (output glyph count, wall seconds, output glyph names)."""
    try:
        start_time = time.perf_counter()
        completed = subprocess.run(
            [HB_SHAPE_BINARY, "--no-positions", "--no-clusters", font_path, text],
            capture_output=True, text=True, check=True,
        )
        elapsed = time.perf_counter() - start_time
        glyph_names = completed.stdout.strip()[1:-1].split("|")
        return len(glyph_names), elapsed, glyph_names
    except Exception as error:
        raise RuntimeError("shaping failed") from error


def main():
    """Print the statistics table and the stress-test results."""
    try:
        print("font            glyphs lookups subtables gsub_bytes")
        for font_path in ["div8.ttf", "div20.ttf", "div50.ttf", "div120.ttf",
                          "addmul8.ttf", "addmul20.ttf", "addmul50.ttf"]:
            glyph_count, lookup_count, subtable_count, gsub_bytes = gsub_statistics(font_path)
            print(f"{font_path:15} {glyph_count:6} {lookup_count:7} {subtable_count:9} {gsub_bytes:10}")
        baseline_seconds = shape_glyph_count("addmul20.ttf", "x")[1]
        print(f"process baseline (1 glyph): {baseline_seconds * 1000:.1f} ms")
        for font_path, max_digits in [("addmul20.ttf", 20), ("addmul50.ttf", 50), ("div50.ttf", 50)]:
            operator = "/" if font_path.startswith("div") else "+"
            for expression_count in [1, 20, 200, 1000]:
                if operator == "+":
                    expression = "9" * max_digits + "+1="
                    expected_tail = ["r1_0"] + ["r0_1"] * max_digits
                else:
                    expression = "9" * max_digits + "/7="
                    expected_tail = None
                text = " ".join([expression] * expression_count)
                glyph_count, elapsed, glyph_names = shape_glyph_count(font_path, text)
                if expected_tail is not None:
                    correct = glyph_names[-len(expected_tail):] == expected_tail
                else:
                    correct = glyph_names[-1].startswith("rd") or glyph_names[-1].startswith("q")
                print(f"{font_path} x{expression_count:5}: input {len(text):6} chars -> "
                      f"{glyph_count:7} glyphs, {elapsed * 1000:8.1f} ms, last expression ok={correct}")
            tiny_text = " ".join(["1+1=" if operator == "+" else "1/1="] * 2000)
            glyph_count, elapsed, glyph_names = shape_glyph_count(font_path, tiny_text)
            last_ok = glyph_names[-1] in ("r2_0", "q1_0_1")
            print(f"{font_path} 2000 tiny: input {len(tiny_text)} chars -> {glyph_count} glyphs, "
                  f"{elapsed * 1000:.1f} ms, last expression ok={last_ok}, last glyph {glyph_names[-1]}")
    except Exception as error:
        raise RuntimeError("measurement failed") from error


if __name__ == "__main__":
    main()
