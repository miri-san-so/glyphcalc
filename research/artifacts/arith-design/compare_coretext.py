"""Cross-check: shape the same test lines with CoreText (sibling ctshape tool) and HarfBuzz.

Usage: python3.12 compare_coretext.py <font.ttf> <cases.txt> <line_limit>
Prints the number of lines whose glyph-name sequences are identical in both engines.
"""

import subprocess
import sys

CORETEXT_SHAPER = "/private/tmp/claude-501/s/953631655332/scratchpad/coretext-dwrite/ctshape"
HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"


def coretext_glyphs(font_path, text):
    """Return the CoreText glyph-name list for one line (ignoring '# run' diagnostics)."""
    try:
        completed = subprocess.run([CORETEXT_SHAPER, font_path, text], capture_output=True, text=True)
        glyph_lines = [line for line in completed.stdout.splitlines() if line.startswith("[")]
        if not glyph_lines:
            return ["<error:" + completed.stderr.strip() + ">"]
        expanded_names = []
        for compressed_name in glyph_lines[0].strip()[1:-1].split("|"):
            glyph_name, _, repeat_text = compressed_name.partition("*")
            expanded_names.extend([glyph_name] * (int(repeat_text) if repeat_text else 1))
        return expanded_names
    except Exception as error:
        raise RuntimeError("CoreText shaping failed") from error


def harfbuzz_glyphs(font_path, text):
    """Return the HarfBuzz glyph-name list for one line."""
    try:
        completed = subprocess.run(
            [HB_SHAPE_BINARY, "--no-positions", "--no-clusters", font_path, text],
            capture_output=True, text=True, check=True,
        )
        return completed.stdout.strip()[1:-1].split("|")
    except Exception as error:
        raise RuntimeError("HarfBuzz shaping failed") from error


def main():
    """Compare both engines on the first line_limit lines of a case file."""
    try:
        font_path, cases_path, line_limit = sys.argv[1], sys.argv[2], int(sys.argv[3])
        with open(cases_path, encoding="utf-8") as cases_file:
            lines = [line.rstrip("\n") for line in cases_file if line.strip()][:line_limit]
        mismatches = []
        for text in lines:
            coretext_result = coretext_glyphs(font_path, text)
            harfbuzz_result = harfbuzz_glyphs(font_path, text)
            if coretext_result != harfbuzz_result:
                mismatches.append((text, harfbuzz_result, coretext_result))
        print(f"{font_path}: {len(lines) - len(mismatches)}/{len(lines)} identical (CoreText vs HarfBuzz)")
        for text, harfbuzz_result, coretext_result in mismatches[:3]:
            print(f"  {text!r}\n    hb {harfbuzz_result[:40]}\n    ct {coretext_result[:40]}")
    except Exception as error:
        raise RuntimeError("comparison failed") from error


if __name__ == "__main__":
    main()
