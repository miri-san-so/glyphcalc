#!/usr/bin/env python3
"""RT10: normal (uncut) shaping of RT10's lines on the real HarfBuzz versions, v3.3-speed vs v3.2.

For each version (tests/hb_versions/build/bin/hbshape-<version>), style and line, the candidate's output is decoded
twice (display map, outline decoder) and classified against the oracle; v3.2's is decoded the same way. A finding is
a line whose candidate shaping is not correct, whose two decoders disagree, whose budget ran out, or whose visible
text differs from v3.2's.

Usage: python3 research/artifacts/rt10/engines_rt10.py --reference-dir V32_FONTS_DIR --report OUT.json
"""

import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "glyphcalc", "tests"))

import outline_decoder  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import test_hb_versions  # noqa: E402
import testlib  # noqa: E402
import visible_rt10  # noqa: E402
from testlib import constants  # noqa: E402

VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
STYLES = ("Regular", "Strict")
DECODERS = {}


def decode_both(font_path, display_map, names, clusters, text):
    """Return (display-map text, outline text) of one shaping.

    Args:
        font_path: TTF path.
        display_map: the font's display map.
        names: internal glyph names.
        clusters: clusters.
        text: input line.
    """
    try:
        by_name = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map), False)
        if font_path not in DECODERS:
            id_names = constants.load_glyph_id_names(font_path)
            DECODERS[font_path] = (outline_decoder.OutlineDecoder(font_path),
                                   {name: glyph_id for glyph_id, name in enumerate(id_names)})
        decoder, name_to_id = DECODERS[font_path]
        by_outline = decoder.decode([name_to_id[name] for name in names], clusters, text, mark_results=False)
        return by_name, by_outline
    except Exception as error:
        raise RuntimeError(f"decode_both({text!r}) failed: {error}") from error


def main(argv=None):
    """Shape every line on every version and style; write the report; return 1 on any finding.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--reference-dir", required=True)
        parser.add_argument("--report", required=True)
        arguments = parser.parse_args(argv)
        raw_lines = (list(visible_rt10.LEADING_ZERO_LINES) + list(visible_rt10.EDGE_LINES)
                     + list(visible_rt10.MIXED_LINES) + visible_rt10.random_lines(count=100))
        raw_lines = [line for line in raw_lines if "\n" not in line]
        findings, counts = [], {}
        scratch = tempfile.mkdtemp(prefix="rt10-engines-")
        for style in STYLES:
            paths = constants.font_paths(style)
            reference_path = os.path.join(arguments.reference_dir, f"GlyphCalc-{style}.ttf")
            max_digits, display_map = testlib.load_display_map(paths["display_map"])
            _ref_digits, reference_map = testlib.load_display_map(
                os.path.join(arguments.reference_dir, "..", "build", f"GlyphCalc-{style}.display.json"))
            boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            prefix = test_harfbuzz.sentinel_prefix(boundary)
            oracle = testlib.build_oracle_pattern(max_digits, boundary)
            lines = raw_lines + [prefix + line for line in raw_lines] if prefix else raw_lines
            for version in VERSIONS:
                _reported, shaped, _stderr = test_hb_versions.run_driver(version, paths["ttf"], lines, scratch)
                _reported, ref_shaped, _stderr = test_hb_versions.run_driver(version, reference_path, lines, scratch)
                for text, (ok_flag, names, clusters), (ref_ok, ref_names, ref_clusters) in zip(lines, shaped,
                                                                                                ref_shaped):
                    by_name, by_outline = decode_both(paths["ttf"], display_map, names, clusters, text)
                    ref_name, _ref_outline = decode_both(reference_path, reference_map, ref_names, ref_clusters, text)
                    outcome = test_abort_safety.classify(by_name, text, oracle)
                    key = f"{style}/{version}/{outcome}"
                    counts[key] = counts.get(key, 0) + 1
                    problems = []
                    if not ok_flag:
                        problems.append("budget")
                    if outcome != test_abort_safety.OUTCOME_CORRECT:
                        problems.append(outcome)
                    if by_name != by_outline:
                        problems.append("decoders disagree")
                    if by_name != ref_name or ok_flag != ref_ok:
                        problems.append("differs from v3.2")
                    if problems:
                        findings.append({"style": style, "version": version, "text": text, "problems": problems,
                                         "seen": by_name[:160], "v32": ref_name[:160],
                                         "expected": oracle.render(text)[:160]})
        print(json.dumps(counts, indent=1))
        print(f"findings: {len(findings)}")
        for finding in findings[:20]:
            print(f"    {finding}")
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump({"counts": counts, "findings": findings}, handle, indent=1, ensure_ascii=False)
        return 1 if findings else 0
    except Exception as error:
        raise RuntimeError(f"engines_rt10 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
