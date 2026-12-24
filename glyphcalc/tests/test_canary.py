#!/usr/bin/env python3
"""GSUB-drop canary (decision D21): known expressions MUST compute, or this fails loudly.

HarfBuzz silently discards the whole GSUB when its sanitizer budget runs out; browsers' OTS
sanitizer can reject or strip tables; subsetters can prune lookups (RT1-8). In every case the
text then renders unchanged and nothing looks broken. This canary shapes a few known expressions
in every font (Regular, Strict, LCD) through every path we can reach:

  * HarfBuzz in-process (uharfbuzz) on the TTF and on the decoded WOFF2
  * the hb-shape CLI (a different HarfBuzz version)
  * HarfBuzz on the font after the OTS sanitizer (what Chrome and Firefox load)
  * Apple CoreText (Safari, TextEdit, Pages)
  * HarfBuzz on a pyftsubset copy (default options) and an hb-subset copy: glyph names and IDs
    change, so these are decoded by OUTLINE (tests/outline_decoder.py), not by glyph name

Usage: python3 tests/test_canary.py [--styles Regular Strict LCD] [--tiers-dir DIR]

--tiers-dir DIR runs the same canary on the v3 tiered-rod prototype builds DIR/GlyphCalcTiers-<style>.*
(research/v3-tiers-v2.md; Regular and Strict, LCD is not built for the prototype).
"""

import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import outline_decoder  # noqa: E402
import test_coretext  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

# Per process, removed at the end of main: a concurrent run (other checkout) must not clear it under this one.
SCRATCH_DIR = f"/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/canary-{os.getpid()}"
BANNER = "!" * 72
PYFTSUBSET = "pyftsubset"
HB_SUBSET = "/opt/homebrew/bin/hb-subset"
ALL_UNICODES = "*"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--styles", nargs="+", default=None,
                            help="default: every style, or Regular and Strict with --tiers-dir")
        parser.add_argument("--tiers-dir", default=None, help="canary the tiered-rod prototype builds in this directory")
        arguments = parser.parse_args(argv)
        if arguments.styles is None:
            arguments.styles = (list(test_harfbuzz.STYLE_BOUNDARY) if arguments.tiers_dir is None
                                else [constants.STYLE_REGULAR, constants.STYLE_STRICT])
        return arguments
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def canary_cases(style_name):
    """Return the (input, expected rendering) canary pairs for one font style.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style_name])
        return [(prefix + text, prefix + expected) for text, expected in constants.CANARY_CASES]
    except Exception as error:
        raise RuntimeError(f"canary_cases failed: {error}") from error


def decoded_woff2_path(woff2_path):
    """Decode the WOFF2 back to a plain sfnt file and return its path.

    Args:
        woff2_path: path of the WOFF2.
    """
    try:
        font = TTFont(woff2_path)
        font.flavor = None
        output_path = os.path.join(SCRATCH_DIR, "from_woff2_" + os.path.basename(woff2_path) + ".ttf")
        font.save(output_path)
        return output_path
    except Exception as error:
        raise RuntimeError(f"decoded_woff2_path failed: {error}") from error


def ots_sanitized_path(font_path):
    """Run the OTS sanitizer (as Chrome/Firefox do) and return the sanitized font path.

    Args:
        font_path: path of the TTF or WOFF2.
    """
    try:
        output_path = os.path.join(SCRATCH_DIR, "ots_" + os.path.basename(font_path) + ".ttf")
        completed = subprocess.run([sys.executable, "-m", "ots", font_path, output_path],
                                   capture_output=True, text=True)
        if completed.returncode != 0:
            raise RuntimeError(f"OTS rejected {font_path}: {completed.stdout} {completed.stderr}")
        return output_path
    except Exception as error:
        raise RuntimeError(f"ots_sanitized_path failed: {error}") from error


def pyftsubset_path(font_path):
    """Subset the font with pyftsubset's DEFAULT options (all code points kept) and return the path.

    Args:
        font_path: path of the TTF.
    """
    try:
        output_path = os.path.join(SCRATCH_DIR, "pyftsubset_" + os.path.basename(font_path))
        subprocess.run([PYFTSUBSET, font_path, f"--unicodes={ALL_UNICODES}", f"--output-file={output_path}"],
                       check=True, capture_output=True, text=True)
        return output_path
    except Exception as error:
        raise RuntimeError(f"pyftsubset_path failed: {error}") from error


def hb_subset_path(font_path):
    """Subset the font with hb-subset's default options (all code points kept) and return the path.

    Args:
        font_path: path of the TTF.
    """
    try:
        output_path = os.path.join(SCRATCH_DIR, "hb-subset_" + os.path.basename(font_path))
        subprocess.run([HB_SUBSET, font_path, f"--unicodes={ALL_UNICODES}", "-o", output_path],
                       check=True, capture_output=True, text=True)
        return output_path
    except Exception as error:
        raise RuntimeError(f"hb_subset_path failed: {error}") from error


def name_decoder(shape_function, display_map):
    """Return render(texts) -> decoded strings, decoding glyph NAMES with the display map.

    Args:
        shape_function: callable(list of texts) -> list of (names, clusters).
        display_map: from testlib.load_display_map.
    """
    try:
        def render_all(texts):
            """Shape and decode every text."""
            try:
                return [testlib.decode_glyphs(names, clusters, text, display_map)
                        for text, (names, clusters) in zip(texts, shape_function(texts))]
            except Exception as inner_error:
                raise RuntimeError(f"render_all failed: {inner_error}") from inner_error
        return render_all
    except Exception as error:
        raise RuntimeError(f"name_decoder failed: {error}") from error


def outline_render(font_path):
    """Return render(texts) -> decoded strings for a font whose glyph names may be gone.

    Shapes with uharfbuzz and decodes glyph IDs by outline.

    Args:
        font_path: path of the (subset) TTF.
    """
    try:
        import uharfbuzz

        with open(font_path, "rb") as font_file:
            font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        decoder = outline_decoder.OutlineDecoder(font_path)

        def render_all(texts):
            """Shape and outline-decode every text."""
            try:
                decoded = []
                for text in texts:
                    buffer = uharfbuzz.Buffer()
                    buffer.add_codepoints([ord(character) for character in text])
                    buffer.guess_segment_properties()
                    uharfbuzz.shape(font, buffer, {}, shapers=[testlib.HB_OT_SHAPER])
                    glyph_ids = [info.codepoint for info in buffer.glyph_infos]
                    clusters = [info.cluster for info in buffer.glyph_infos]
                    decoded.append(decoder.decode(glyph_ids, clusters, text, mark_results=False))
                return decoded
            except Exception as inner_error:
                raise RuntimeError(f"render_all failed: {inner_error}") from inner_error
        return render_all
    except Exception as error:
        raise RuntimeError(f"outline_render({font_path}) failed: {error}") from error


def in_process_shaper(font_path, id_names=None):
    """Return a batch shape function backed by uharfbuzz (hb_shape_full; aborts raise).

    Args:
        font_path: font file path.
        id_names: the original font's glyph-ID map for a derived copy (v3.1 shared post names), else None.
    """
    try:
        shaper = testlib.HarfBuzzShaper(font_path, id_names)

        def shape_all(texts):
            """Shape every text with uharfbuzz."""
            try:
                return [shaper.shape(text) for text in texts]
            except Exception as inner_error:
                raise RuntimeError(f"shape_all failed: {inner_error}") from inner_error

        return shape_all
    except Exception as error:
        raise RuntimeError(f"in_process_shaper failed: {error}") from error


def check_path(label, render_function, cases):
    """Render every canary case through one path; return a list of failure strings.

    Args:
        label: path description.
        render_function: callable(list of texts) -> list of decoded strings.
        cases: list of (input, expected) pairs.
    """
    try:
        texts = [text for text, _ in cases]
        failures = []
        for (text, expected), actual in zip(cases, render_function(texts)):
            status = "ok  " if actual == expected else "FAIL"
            print(f"  [{status}] {label:40s} {text!r:16} -> {actual!r}")
            if actual != expected:
                failures.append(f"{label}: {text!r} rendered {actual!r}, expected {expected!r}")
        return failures
    except Exception as error:
        print(f"  [FAIL] {label:40s} engine error {error}")
        return [f"{label}: engine error {error}"]


def check_style(style_name, tiers_dir=None):
    """Run the canary for one font style through every path; return the failure list.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
        tiers_dir: build directory of the tiered-rod prototype, or None for the default fonts.
    """
    try:
        paths = constants.font_paths(style_name) if tiers_dir is None else testlib.tiers_font_paths(tiers_dir, style_name)
        _, display_map = testlib.load_display_map(paths["display_map"])
        cases = canary_cases(style_name)
        failures = []
        tag = f"{style_name}:" if tiers_dir is None else f"{style_name} (tiers):"
        failures += check_path(f"{tag} HarfBuzz TTF", name_decoder(in_process_shaper(paths["ttf"]), display_map), cases)
        # The decoded WOFF2 and the OTS output are derived files: decode them through the shipped font's ID map.
        id_names = constants.load_glyph_id_names(paths["ttf"])
        failures += check_path(f"{tag} HarfBuzz WOFF2", name_decoder(
            in_process_shaper(decoded_woff2_path(paths["woff2"]), id_names), display_map), cases)
        cli_scratch = os.path.join(SCRATCH_DIR, f"canary_{style_name}.txt")
        failures += check_path(f"{tag} hb-shape CLI", name_decoder(
            lambda texts: testlib.shape_with_cli(paths["ttf"], texts, cli_scratch), display_map), cases)
        failures += check_path(f"{tag} HarfBuzz after OTS (WOFF2)",
                               name_decoder(in_process_shaper(ots_sanitized_path(paths["woff2"]), id_names),
                                            display_map), cases)
        failures += check_path(f"{tag} HarfBuzz TTF, outline decoder", outline_render(paths["ttf"]), cases)
        failures += check_path(f"{tag} pyftsubset (defaults), outline", outline_render(pyftsubset_path(paths["ttf"])),
                               cases)
        if os.path.exists(HB_SUBSET):
            failures += check_path(f"{tag} hb-subset (defaults), outline", outline_render(hb_subset_path(paths["ttf"])),
                                   cases)
        if sys.platform == "darwin":
            failures += check_path(f"{tag} CoreText", name_decoder(
                lambda texts: test_coretext.shape_with_coretext(paths["ttf"], texts), display_map), cases)
        return failures
    except Exception as error:
        return [f"{style_name}: canary error {error}"]


def main(argv=None):
    """Run the canary on every style and path; return 0 only if every case computes everywhere.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        if os.path.isdir(SCRATCH_DIR):
            shutil.rmtree(SCRATCH_DIR)
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        print("GSUB-drop canary")
        failures = []
        for style_name in arguments.styles:
            failures += check_style(style_name, arguments.tiers_dir)
        if failures:
            print(BANNER)
            print("CANARY FAILED: a font does NOT compute on some path. The GSUB was probably dropped by")
            print("a sanitizer (HarfBuzz budget or OTS), pruned by a subsetter, or a lookup is broken.")
            print("Do not ship this build.")
            for failure in failures:
                print("  - " + failure)
            print(BANNER)
            return 1
        print(f"CANARY OK: every path computes every canary expression ({', '.join(arguments.styles)}).")
        return 0
    except Exception as error:
        raise RuntimeError(f"test_canary main failed: {error}") from error
    finally:
        shutil.rmtree(SCRATCH_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
