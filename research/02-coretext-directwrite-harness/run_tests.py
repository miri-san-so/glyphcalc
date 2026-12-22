"""Run every semantic test through CoreText (ctshape) and HarfBuzz (hb-shape).

Prints a markdown results table and writes results.json next to this script.
Expected values encode the OpenType-spec / HarfBuzz-documented semantics the
calculator design relies on.
"""

import json
import os
import re
import subprocess
import sys

SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
FONT_DIRECTORY = os.path.join(SCRIPT_DIRECTORY, "fonts")
CORETEXT_SHAPER = os.path.join(SCRIPT_DIRECTORY, "ctshape")
NOT_APPLICABLE = "n/a"

# (test id, semantic, font, compact input, expected RLE, coretext flags, hb flags)
TEST_CASES = [
    ("a1", "Type8 ripple N=1", "TRsub", "ab", "[c|b]", [], []),
    ("a2", "Type8 ripple N=101", "TRsub", "a{101}b", "[c*101|b]", [], []),
    ("a3", "Type8 ripple N=1000", "TRsub", "a{1000}b", "[c*1000|b]", [], []),
    ("a4", "Type8 ripple N=5000", "TRsub", "a{5000}b", "[c*5000|b]", [], []),
    ("a5", "Type8 broken chain", "TRsub", "aaxab", "[a*2|x|c|b]", [], []),
    ("a6", "Type8 calt off", "TRsub", "aab", "[a*2|b]", ["--features", "calt=0"], ["--features=-calt"]),
    ("a7", "Type8 with tracking", "TRsub", "aab", "[c*2|b]", ["--tracking", "5"], []),
    ("b1", "Type6 backtrack ripple N=101", "TChainFwd", "ba{101}", "[b|c*101]", [], []),
    ("b2", "Type6 backtrack ripple N=1000", "TChainFwd", "ba{1000}", "[b|c*1000]", [], []),
    ("b3", "Type6 backtrack ripple N=5000", "TChainFwd", "ba{5000}", "[b|c*5000]", [], []),
    ("b4", "Type6 no trigger", "TChainFwd", "xaa", "[x|a*2]", [], []),
    ("c1", "ignore, same lookup (blocks)", "TIgnore", "za", "[z|a]", [], []),
    ("c2", "ignore, same lookup (passes)", "TIgnore", "xa", "[x|c]", [], []),
    ("c3", "ignore, earlier subtable (blocks)", "TIgnore", "ye", "[y|e]", [], []),
    ("c4", "ignore, earlier subtable (passes)", "TIgnore", "xe", "[x|f]", [], []),
    ("d1", "Type2 insert 21", "TMulti", "e", "[f*21]", [], []),
    ("d2", "Type2 insert 101", "TMulti", "g", "[f*101]", [], []),
    ("d3", "Type2 insert 255", "TMulti", "h", "[f*255]", [], []),
    ("d4", "Type2 insert 256", "TMulti", "i", "[f*256]", [], []),
    ("d5", "Type2 insert 1000", "TMulti", "j", "[f*1000]", [], []),
    ("d6", "Type2 x20 of 1000 (20000 glyphs)", "TMulti", "j{20}", "[f*20000]", [], []),
    ("d7", "Type2 via chain context", "TMulti", "xk", "[x|k|m*3]", [], []),
    ("d8", "Type2 via chain context, no ctx", "TMulti", "yk", "[y|k]", [], []),
    ("d9", "later lookup sees inserted glyphs", "TMulti", "bg", "[b|c*101]", [], []),
    ("e1", "120 lookups in LookupList order", "TOrder120", "a", "[s120]", [], []),
    ("e2", "650 lookups in LookupList order", "TOrder650", "a", "[s650]", [], []),
    ("e3", "LookupList order beats feature-ref order", "TOrder120", "p", "[q]", [], []),
    ("e4", "calt/liga merged by lookup index (pair1)", "TOrder120", "b", "[d]", [], []),
    ("e5", "calt/liga merged by lookup index (pair2)", "TOrder120", "t", "[u]", [], []),
    ("f1", "inline class->class (x a z)", "TInline", "xaz", "[x|c|z]", [], []),
    ("f2", "inline class->class (y e w)", "TInline", "yew", "[y|f|w]", [], []),
    ("f3", "inline class->class (no lookahead)", "TInline", "xa", "[x|a]", [], []),
    ("g1", "default features probe", "TFeatures", "abdefghiklmnopqrtuvw", NOT_APPLICABLE, [], []),
    *[
        (f"g-{feature_tag}", f"feature '{feature_tag}' applied by default?", "TFeatures", letter, NOT_APPLICABLE, [], [])
        for feature_tag, letter in [
            ("calt", "a"), ("rlig", "b"), ("ccmp", "d"), ("liga", "e"), ("clig", "f"),
            ("rclt", "g"), ("dlig", "h"), ("locl", "i"), ("salt", "k"), ("ss01", "l"),
            ("rvrn", "m"), ("kern", "n"), ("init", "o"), ("isol", "p"), ("frac", "q"),
            ("pnum", "r"), ("tnum", "t"), ("onum", "u"), ("zero", "v"), ("swsh", "w"),
        ]
    ],
    ("h1", "DFLT-only font, letter", "TScriptDflt", "a", "[s1]", [], []),
    ("h2", "DFLT-only font, digits only", "TScriptDflt", "1+1", "[s2|s3|s2]", [], []),
    ("h3", "DFLT-only font, letter+digit", "TScriptDflt", "a1", "[s1|s2]", [], []),
    ("h4", "latn-only font, letter", "TScriptLatn", "a", "[s1]", [], []),
    ("h5", "latn-only font, digits only", "TScriptLatn", "1+1", "[s2|s3|s2]", [], []),
    ("h6", "latn-only font, letter+digit", "TScriptLatn", "a1", "[s1|s2]", [], []),
    ("h7", "DFLT+latn font, digits only", "TScriptBoth", "1+1", "[s2|s3|s2]", [], []),
    ("i1", "morx+GSUB: which wins (a)", "TMorxPrec", "a", NOT_APPLICABLE, [], []),
    ("i2", "morx-only font", "TMorxOnly", "a", "[morxonly]", [], []),
    ("i3", "morx(a) + GSUB(b): is GSUB still applied?", "TMorxPlusOther", "ab", NOT_APPLICABLE, [], []),
    ("j1", "Type8 inside Extension (Type 7)", "TExtension", "a{200}b", "[c*200|b]", [], []),
    ("j2", "Type6 inside Extension (Type 7)", "TExtension", "xe{200}", "[x|d*200]", [], []),
    ("k1", "600 chain rules in one lookup", "TManyRules", "ab", "[s599|c]", [], []),
]


def expand_repeats(compact_text):
    """Expand ``x{N}`` markers into N copies of the preceding character.

    Args:
        compact_text (str): text with optional repeat markers.

    Returns:
        str: expanded text.
    """
    try:
        return re.sub(r"(.)\{(\d+)\}", lambda match: match.group(1) * int(match.group(2)), compact_text)
    except Exception as error:
        raise RuntimeError(f"expansion failed: {error}") from error


def run_length_encode(glyph_names):
    """Collapse consecutive identical glyph names into name*count form.

    Args:
        glyph_names (list[str]): glyph names in output order.

    Returns:
        str: bracketed, pipe separated RLE string.
    """
    try:
        encoded_parts = []
        previous_name = None
        repeat_count = 0
        for glyph_name in glyph_names:
            if glyph_name == previous_name:
                repeat_count += 1
                continue
            if previous_name is not None:
                encoded_parts.append(f"{previous_name}*{repeat_count}" if repeat_count > 1 else previous_name)
            previous_name = glyph_name
            repeat_count = 1
        if previous_name is not None:
            encoded_parts.append(f"{previous_name}*{repeat_count}" if repeat_count > 1 else previous_name)
        return "[" + "|".join(encoded_parts) + "]"
    except Exception as error:
        raise RuntimeError(f"RLE failed: {error}") from error


def shape_with_coretext(font_path, text, extra_flags):
    """Shape with the compiled CoreText helper.

    Args:
        font_path (str): font file path.
        text (str): already expanded input text.
        extra_flags (list[str]): extra ctshape flags.

    Returns:
        tuple[str, str]: (RLE glyph names, diagnostic comment lines).
    """
    try:
        completed = subprocess.run([CORETEXT_SHAPER, font_path, text, *extra_flags], capture_output=True, text=True, timeout=120)
        output_lines = completed.stdout.strip().splitlines()
        if not output_lines:
            return f"ERROR {completed.stderr.strip()}", ""
        diagnostics = " ".join(line for line in output_lines[1:] if line.startswith("# total"))
        fallback_runs = [line for line in output_lines[1:] if line.startswith("# run") and "font0000" not in line]
        if fallback_runs:
            diagnostics += " FALLBACK:" + ";".join(fallback_runs)
        return output_lines[0], diagnostics
    except Exception as error:
        return f"ERROR {error}", ""


def shape_with_harfbuzz(font_path, text, extra_flags):
    """Shape with hb-shape and return RLE glyph names.

    Args:
        font_path (str): font file path.
        text (str): already expanded input text.
        extra_flags (list[str]): extra hb-shape flags.

    Returns:
        str: RLE glyph names.
    """
    try:
        completed = subprocess.run(
            ["hb-shape", font_path, text, "--no-positions", "--no-clusters", *extra_flags],
            capture_output=True, text=True, timeout=120,
        )
        raw_output = completed.stdout.strip()
        if not raw_output.startswith("["):
            return f"ERROR {completed.stderr.strip()[:80]}"
        glyph_names = raw_output.strip("[]").split("|") if raw_output != "[]" else []
        return run_length_encode(glyph_names)
    except Exception as error:
        return f"ERROR {error}"


def verdict(actual_result, expected_result):
    """Compare an engine result with the expected semantic.

    Args:
        actual_result (str): engine RLE output.
        expected_result (str): expected RLE or n/a.

    Returns:
        str: PASS, FAIL or INFO.
    """
    try:
        if expected_result == NOT_APPLICABLE:
            return "INFO"
        return "PASS" if actual_result == expected_result else "FAIL"
    except Exception as error:
        raise RuntimeError(f"verdict failed: {error}") from error


def main():
    """Run all cases, print a markdown table and save results.json.

    Returns:
        None
    """
    try:
        results = []
        print("| id | semantic | input | expected | CoreText | HarfBuzz | CT | HB | CT notes |")
        print("|---|---|---|---|---|---|---|---|---|")
        for test_id, semantic, font_name, compact_input, expected, coretext_flags, harfbuzz_flags in TEST_CASES:
            font_path = os.path.join(FONT_DIRECTORY, f"{font_name}.ttf")
            text = expand_repeats(compact_input)
            coretext_result, coretext_notes = shape_with_coretext(font_path, text, coretext_flags)
            harfbuzz_result = shape_with_harfbuzz(font_path, text, harfbuzz_flags)
            results.append({
                "id": test_id, "semantic": semantic, "font": font_name, "input": compact_input,
                "expected": expected, "coretext": coretext_result, "harfbuzz": harfbuzz_result,
                "coretext_notes": coretext_notes,
            })
            print(
                f"| {test_id} | {semantic} | `{compact_input}` | `{expected}` | `{coretext_result}` | "
                f"`{harfbuzz_result}` | {verdict(coretext_result, expected)} | {verdict(harfbuzz_result, expected)} | {coretext_notes} |"
            )
        with open(os.path.join(SCRIPT_DIRECTORY, "results.json"), "w") as results_file:
            json.dump(results, results_file, indent=2)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
