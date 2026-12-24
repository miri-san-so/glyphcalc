#!/usr/bin/env python3
"""RT10: compare v3.3-speed with v3.2 by visible signature on hand-picked and generated lines (uharfbuzz).

A visible signature is the sequence of (outline hash, x advance, cluster) of the glyphs that have a nonzero advance
or a nonempty outline. Outlines are hashed from the decomposed drawing (RecordingPen), so `kd2Op_*` and `kdOp_*`
compare equal exactly when they draw the same thing. Every line is shaped on Regular, Strict and LCD, plain, ss01
and ss02. The candidate's plain and ss02 output is also classified against the test oracle (correct / WRONG / ...).

Usage:
    python3 research/artifacts/rt10/visible_rt10.py --reference-dir V32_FONTS_DIR --report OUT.json
"""

import argparse
import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import uharfbuzz  # noqa: E402
from fontTools.pens.recordingPen import RecordingPen  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

STYLES = ("Regular", "Strict", "LCD")
FEATURE_SETS = {"plain": {}, "ss01": {"ss01": True}, "ss02": {"ss02": True}}
ORACLE_FEATURES = ("plain", "ss02")
DIVIDE = "\u00f7"
TIMES = "\u00d7"
TWENTY = "12345678901234567890"
LEADING_ZERO_LINES = (
    "1000/00=", "7/00=", "0/00=", "00/00=", "1000/0=", "1000/01=", "1000/007=", "1000/000=", "1000/0000=",
    "1000/037=", "1000/0037=", f"1000{DIVIDE}00=", f"1000{DIVIDE}01=", f"7{DIVIDE}007=", "-1000/00=", "-7/01=",
    f"-7{DIVIDE}00=", "-1000/037=", "-0/00=", "99/09=", "99/090=", "1/00=?", "1/00==", "1/00= 1/00=",
    "x 1/00= y", "1/00=1", "1/00=0", f"{TWENTY}/00=", f"{TWENTY}/01=", f"{TWENTY}/001=",
)
EDGE_LINES = (
    f"{TWENTY}/7=", f"{TWENTY}/1=", f"{TWENTY}/9=", f"{TWENTY}/37=", f"{TWENTY}/99=", f"{TWENTY}/10=",
    "99999999999999999999/1=", "99999999999999999999/99=", "10000000000000000000/11=", "0/7=", "-0/7=", "7/1=",
    "99/99=", "1/99=", "0/99=", "-0/99=", "1/10=", "10/10=", "-99/99=", "-1/99=", "1/12=", "1000/37=",
)
MIXED_LINES = (
    "7/3= 1000/37= 1000/123=", "1000/37= 7/3=", "1/12=1/12=", "1/12= 1/123= 1/1=", "12+34= 1000/37= 6*7=",
    f"5{TIMES}5= 1/97= 9-10= 17/50=", "Total: 1000/37= and 1/12= done.", "a1000/37=", "(1000/37=)", "1000/37=?",
    "2+2=5 1000/37= 22/7=", "1000/37== 1/12=", "1000/37 = 1/12=", "1/12/3=", "1/12+1=", "1+1/12=", "-1/12=",
    "1000/-37=", "1,000/37=", "1.5/12=", "1000/37=?1/12=", "=1000/37=", "1000/37=\n1/12=", "100/3=0.5 1/12=",
    "1/12=\u00a01/12=", f"1000{DIVIDE}37= 1000/37=", "1/97=" * 6, "x" * 30 + " 1/97=",
)
RANDOM_LINES = 300
RANDOM_SEED = 1033


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--reference-dir", required=True, help="directory with v3.2 TTFs and .glyphids.json")
        parser.add_argument("--report", required=True)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def random_lines(seed=RANDOM_SEED, count=RANDOM_LINES):
    """Return generated packed lines mixing K = 1, 2, 3 divisions (some with leading-zero divisors) and + - ×.

    Args:
        seed: random seed.
        count: number of lines.
    """
    try:
        source = random.Random(seed)
        pieces = []
        for _index in range(count):
            parts = []
            for _part in range(source.randint(1, 4)):
                kind = source.random()
                left = str(source.randint(0, 10 ** source.randint(1, 20) - 1))
                if kind < 0.6:
                    width = source.randint(1, 3)
                    right = str(source.randint(0, 10 ** width - 1))
                    if source.random() < 0.3:
                        right = "0" * source.randint(1, 2) + right
                    operator = DIVIDE if source.random() < 0.3 else "/"
                    sign = "-" if source.random() < 0.15 else ""
                    parts.append(f"{sign}{left}{operator}{right}=")
                else:
                    operator = source.choice(("+", "-", TIMES, "*"))
                    parts.append(f"{left[:6]}{operator}{source.randint(0, 999)}=")
            separator = source.choice((" ", "  ", " and ", ", "))
            pieces.append(separator.join(parts))
        return pieces
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


class Shaper:
    """One font: uharfbuzz shaping, internal names and decomposed outline hashes."""

    def __init__(self, ttf_path):
        """Load the font.

        Args:
            ttf_path: TTF path (its .glyphids.json beside it or in ../build).
        """
        try:
            with open(ttf_path, "rb") as handle:
                blob = handle.read()
            self.hb_font = uharfbuzz.Font(uharfbuzz.Face(blob))
            self.font = TTFont(ttf_path)
            self.order = self.font.getGlyphOrder()
            self.glyph_set = self.font.getGlyphSet()
            self.id_names = constants.load_glyph_id_names(ttf_path)
            self.hashes = {}
        except Exception as error:
            raise RuntimeError(f"Shaper({ttf_path}) failed: {error}") from error

    def internal(self, glyph_id):
        """Return the internal name of a glyph ID.

        Args:
            glyph_id: glyph ID.
        """
        try:
            if self.id_names is not None:
                return self.id_names[glyph_id]
            return constants.resolve_glyph_name(self.order[glyph_id], self.id_names)
        except Exception as error:
            raise RuntimeError(f"internal({glyph_id}) failed: {error}") from error

    def outline_hash(self, glyph_id):
        """Return a hash of the decomposed outline of a glyph ("" when it has none).

        Args:
            glyph_id: glyph ID.
        """
        try:
            if glyph_id not in self.hashes:
                pen = RecordingPen()
                self.glyph_set[self.order[glyph_id]].draw(pen)
                self.hashes[glyph_id] = (hashlib.sha1(repr(pen.value).encode()).hexdigest()[:12]
                                         if pen.value else "")
            return self.hashes[glyph_id]
        except Exception as error:
            raise RuntimeError(f"outline_hash({glyph_id}) failed: {error}") from error

    def shape(self, text, features):
        """Return (glyph IDs, clusters, x advances) of one line.

        Args:
            text: line.
            features: uharfbuzz feature dict.
        """
        try:
            buffer = uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            uharfbuzz.shape(self.hb_font, buffer, features)
            return ([info.codepoint for info in buffer.glyph_infos], [info.cluster for info in buffer.glyph_infos],
                    [position.x_advance for position in buffer.glyph_positions])
        except Exception as error:
            raise RuntimeError(f"shape({text!r}) failed: {error}") from error

    def signature(self, text, features):
        """Return (visible signature, internal names, clusters) of one line.

        Args:
            text: line.
            features: uharfbuzz feature dict.
        """
        try:
            glyph_ids, clusters, advances = self.shape(text, features)
            visible = [(self.outline_hash(glyph_id), advance, cluster)
                       for glyph_id, cluster, advance in zip(glyph_ids, clusters, advances)
                       if advance or self.outline_hash(glyph_id)]
            return visible, [self.internal(glyph_id) for glyph_id in glyph_ids], clusters
        except Exception as error:
            raise RuntimeError(f"signature({text!r}) failed: {error}") from error


def decode(names, clusters, text, display_map):
    """Return the visible text of a shaping, decoded by the display map.

    Args:
        names: internal glyph names.
        clusters: clusters.
        text: input line.
        display_map: the font's display map.
    """
    try:
        return test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map), False)
    except Exception as error:
        return f"<decode failed: {error}>"


def run_style(style, reference_dir, groups):
    """Compare one style on every line and feature set; return the per-style summary.

    Args:
        style: style name.
        reference_dir: v3.2 fonts directory.
        groups: {group name: [lines]}.
    """
    try:
        paths = constants.font_paths(style)
        candidate = Shaper(paths["ttf"])
        reference = Shaper(os.path.join(reference_dir, f"GlyphCalc-{style}.ttf"))
        max_digits, display_map = testlib.load_display_map(paths["display_map"])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        prefix = test_harfbuzz.sentinel_prefix(boundary)
        oracles = {"plain": testlib.build_oracle_pattern(max_digits, boundary)}
        oracles["ss02"] = test_abort_safety.remainder_form_oracle(oracles["plain"])
        summary = {"style": style, "lines": 0, "differences": [], "oracle": {}, "kd2_names_left": [],
                   "outcome_examples": []}
        for group, lines in groups.items():
            for raw in lines:
                for variant in (raw, prefix + raw) if prefix else (raw,):
                    for feature_name, features in FEATURE_SETS.items():
                        summary["lines"] += 1
                        cand_sig, cand_names, cand_clusters = candidate.signature(variant, features)
                        ref_sig, ref_names, ref_clusters = reference.signature(variant, features)
                        leftovers = sorted({name for name in cand_names
                                            if name.startswith("kd2") and not name.startswith("kd2Op_")})
                        seen = decode(cand_names, cand_clusters, variant, display_map)
                        if cand_sig != ref_sig:
                            summary["differences"].append({
                                "group": group, "text": variant, "features": feature_name,
                                "candidate": seen, "reference": decode(ref_names, ref_clusters, variant, display_map),
                                "candidate_visible": len(cand_sig), "reference_visible": len(ref_sig)})
                        if leftovers:
                            summary["kd2_names_left"].append({"text": variant, "features": feature_name,
                                                              "names": leftovers})
                        if feature_name in ORACLE_FEATURES:
                            outcome = test_abort_safety.classify(seen, variant, oracles[feature_name])
                            key = f"{group}/{feature_name}/{outcome}"
                            summary["oracle"][key] = summary["oracle"].get(key, 0) + 1
                            if outcome != test_abort_safety.OUTCOME_CORRECT and len(summary["outcome_examples"]) < 60:
                                summary["outcome_examples"].append({"text": variant, "features": feature_name,
                                                                    "outcome": outcome, "seen": seen[:120],
                                                                    "expected": oracles[feature_name].render(variant)
                                                                    [:120]})
        return summary
    except Exception as error:
        raise RuntimeError(f"run_style({style}) failed: {error}") from error


def main(argv=None):
    """Run every style and write the report; return 1 if any visible difference was found.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        groups = {"leading_zero": list(LEADING_ZERO_LINES), "edge": list(EDGE_LINES), "mixed": list(MIXED_LINES),
                  "random": random_lines()}
        summaries = [run_style(style, arguments.reference_dir, groups) for style in STYLES]
        for summary in summaries:
            print(f"[{summary['style']}] {summary['lines']} shapings, {len(summary['differences'])} visible "
                  f"differences vs v3.2, kd2 glyphs left in output: {len(summary['kd2_names_left'])}")
            print(f"    oracle: {summary['oracle']}")
            for difference in summary["differences"][:10]:
                print(f"    DIFF {difference}")
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump(summaries, handle, indent=1, ensure_ascii=False)
        return 1 if any(summary["differences"] for summary in summaries) else 0
    except Exception as error:
        raise RuntimeError(f"visible_rt10 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
