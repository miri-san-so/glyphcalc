"""Shared machinery of the v3.4 multiplication checker (check_mul.py).

Everything here is import-safe in a spawned worker process: font sets, the shaper with decomposed-outline hashes,
the line generators and the worker functions of the visible-signature comparison.

Labels used in reports: MEASURED (run on this machine) and ESTIMATE (argued).
"""

import hashlib
import os
import random
import shutil
import subprocess
import sys

REPO_DIR = "/Users/miri/Desktop/apps/font-calculator"
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
SRC_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
sys.path.insert(0, TESTS_DIR)
sys.path.insert(0, SRC_DIR)

import uharfbuzz  # noqa: E402
from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

STYLES = ("Regular", "Strict", "LCD")
EXHAUSTIVE_STYLES = ("Regular", "Strict")
FEATURE_SETS = {"plain": {}, "ss01": {"ss01": True}, "ss02": {"ss02": True}}
ORACLE_FEATURES = ("plain", "ss02")
TIMES = "\u00d7"
MINUS = "\u2212"
DIVIDE = "\u00f7"
NBSP = "\u00a0"
MUL_OPERATORS = ("*", TIMES)
FONT_PATTERN = "GlyphCalc-{style}.ttf"
DISPLAY_PATTERN = "GlyphCalc-{style}.display.json"
GLYPH_IDS_PATTERN = "GlyphCalc-{style}.glyphids.json"
MAX_LISTED = 25
RANDOM_SEED = 3400
HASH_BYTES = 8


def run_git(arguments, binary=False):
    """Run a read-only git command in the repository and return its stdout.

    Args:
        arguments: git arguments after `git -C REPO`.
        binary: return bytes instead of text.
    """
    try:
        completed = subprocess.run(["git", "-C", REPO_DIR] + list(arguments), capture_output=True, check=True)
        return completed.stdout if binary else completed.stdout.decode("utf-8")
    except Exception as error:
        raise RuntimeError(f"run_git({arguments}) failed: {error}") from error


def extract_baseline(tag, target_dir):
    """Write the fonts, glyph-ID maps and display maps of a git tag into one flat directory.

    Args:
        tag: git tag, for example v3.3.
        target_dir: destination directory (created).
    """
    try:
        os.makedirs(target_dir, exist_ok=True)
        for style in STYLES:
            sources = {FONT_PATTERN.format(style=style): f"glyphcalc/fonts/{FONT_PATTERN.format(style=style)}",
                       GLYPH_IDS_PATTERN.format(style=style): f"glyphcalc/build/{GLYPH_IDS_PATTERN.format(style=style)}",
                       DISPLAY_PATTERN.format(style=style): f"glyphcalc/build/{DISPLAY_PATTERN.format(style=style)}"}
            for name, git_path in sources.items():
                data = run_git(["show", f"{tag}:{git_path}"], binary=True)
                with open(os.path.join(target_dir, name), "wb") as handle:
                    handle.write(data)
        return target_dir
    except Exception as error:
        raise RuntimeError(f"extract_baseline({tag}) failed: {error}") from error


def find_sibling(ttf_path, name_pattern, style):
    """Find the glyph-ID map or display map that belongs to a font file.

    Looks beside the font, then in ./build, ../build and the directory of the font's parent.

    Args:
        ttf_path: path of the TTF.
        name_pattern: GLYPH_IDS_PATTERN or DISPLAY_PATTERN.
        style: style name.
    """
    try:
        folder = os.path.dirname(os.path.abspath(ttf_path))
        name = name_pattern.format(style=style)
        for candidate in (folder, os.path.join(folder, "build"), os.path.join(folder, "..", "build"),
                          os.path.join(folder, "..", "..", "build")):
            path = os.path.join(candidate, name)
            if os.path.exists(path):
                return os.path.abspath(path)
        return None
    except Exception as error:
        raise RuntimeError(f"find_sibling({ttf_path}) failed: {error}") from error


def stage_fontset(ttf_paths, target_dir):
    """Copy a set of fonts (style -> TTF path) with their maps into one flat directory; return the font set.

    Args:
        ttf_paths: {style: ttf path}.
        target_dir: destination directory (recreated).
    """
    try:
        if os.path.isdir(target_dir):
            shutil.rmtree(target_dir)
        os.makedirs(target_dir)
        for style, ttf_path in ttf_paths.items():
            shutil.copy(ttf_path, os.path.join(target_dir, FONT_PATTERN.format(style=style)))
            for pattern in (GLYPH_IDS_PATTERN, DISPLAY_PATTERN):
                source = find_sibling(ttf_path, pattern, style)
                if source is None:
                    raise RuntimeError(f"no {pattern.format(style=style)} found for {ttf_path}")
                shutil.copy(source, os.path.join(target_dir, pattern.format(style=style)))
        return fontset_in(target_dir)
    except Exception as error:
        raise RuntimeError(f"stage_fontset failed: {error}") from error


def fontset_in(directory):
    """Return {style: {ttf, display, glyph_ids}} for a flat directory of fonts.

    Args:
        directory: directory with GlyphCalc-<style>.ttf and the maps.
    """
    try:
        result = {}
        for style in STYLES:
            ttf = os.path.join(directory, FONT_PATTERN.format(style=style))
            if os.path.exists(ttf):
                result[style] = {"ttf": ttf, "display": os.path.join(directory, DISPLAY_PATTERN.format(style=style)),
                                 "glyph_ids": os.path.join(directory, GLYPH_IDS_PATTERN.format(style=style))}
        return result
    except Exception as error:
        raise RuntimeError(f"fontset_in({directory}) failed: {error}") from error


class Shaper:
    """One font: uharfbuzz shaping, internal names and decomposed outline hashes."""

    def __init__(self, ttf_path):
        """Load the font.

        Args:
            ttf_path: TTF path (its .glyphids.json beside it).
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
        """Return the internal (build) name of a glyph ID.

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
        """Return an integer hash of the decomposed outline of a glyph (0 when it draws nothing).

        Args:
            glyph_id: glyph ID.
        """
        try:
            cached = self.hashes.get(glyph_id)
            if cached is None:
                pen = DecomposingRecordingPen(self.glyph_set)
                self.glyph_set[self.order[glyph_id]].draw(pen)
                cached = (int(hashlib.sha1(repr(pen.value).encode()).hexdigest()[:HASH_BYTES * 2], 16)
                          if pen.value else 0)
                self.hashes[glyph_id] = cached
            return cached
        except Exception as error:
            raise RuntimeError(f"outline_hash({glyph_id}) failed: {error}") from error

    def shape(self, text, features):
        """Return (visible signature, glyph IDs, clusters) of one line.

        The signature is the tuple of (outline hash, x advance, cluster) of the glyphs that draw something or
        advance.

        Args:
            text: line.
            features: uharfbuzz feature dict.
        """
        try:
            buffer = uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            uharfbuzz.shape(self.hb_font, buffer, features)
            glyph_ids = [info.codepoint for info in buffer.glyph_infos]
            clusters = [info.cluster for info in buffer.glyph_infos]
            signature = []
            for glyph_id, cluster, position in zip(glyph_ids, clusters, buffer.glyph_positions):
                shape_hash = self.outline_hash(glyph_id)
                if position.x_advance or shape_hash:
                    signature.append((shape_hash, position.x_advance, cluster))
            return tuple(signature), glyph_ids, clusters
        except Exception as error:
            raise RuntimeError(f"shape({text!r}) failed: {error}") from error


class StyleContext:
    """A candidate font, a baseline font and the display map, oracles and boundary of one style."""

    def __init__(self, style, candidate_paths, baseline_paths):
        """Load both fonts of one style.

        Args:
            style: style name.
            candidate_paths: {ttf, display, glyph_ids} of the candidate.
            baseline_paths: the same for the baseline.
        """
        try:
            self.style = style
            self.candidate = Shaper(candidate_paths["ttf"])
            self.baseline = Shaper(baseline_paths["ttf"])
            self.candidate_widths, self.candidate_display = testlib.load_display_map(candidate_paths["display"])
            self.baseline_widths, self.baseline_display = testlib.load_display_map(baseline_paths["display"])
            self.boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            self.prefix = test_harfbuzz.sentinel_prefix(self.boundary)
            self.oracles = {"plain": testlib.build_oracle_pattern(self.candidate_widths, self.boundary)}
            self.oracles["ss02"] = test_abort_safety.remainder_form_oracle(self.oracles["plain"])
        except Exception as error:
            raise RuntimeError(f"StyleContext({style}) failed: {error}") from error

    def decode(self, shaper, display, glyph_ids, clusters, text):
        """Return the visible text of a shaping, decoded through a display map.

        Args:
            shaper: the font's Shaper (internal names).
            display: its display map.
            glyph_ids: shaped glyph IDs.
            clusters: clusters.
            text: input line.
        """
        try:
            names = [shaper.internal(glyph_id) for glyph_id in glyph_ids]
            return test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display), False)
        except Exception as error:
            return f"<decode failed: {error}>"


_CONTEXTS = {}


def get_context(style, candidate_paths, baseline_paths):
    """Return the per-process cached StyleContext.

    Args:
        style: style name.
        candidate_paths: candidate font paths.
        baseline_paths: baseline font paths.
    """
    try:
        key = (style, candidate_paths["ttf"], baseline_paths["ttf"])
        if key not in _CONTEXTS:
            _CONTEXTS[key] = StyleContext(style, candidate_paths, baseline_paths)
        return _CONTEXTS[key]
    except Exception as error:
        raise RuntimeError(f"get_context({style}) failed: {error}") from error


def random_digits(source, length, allow_zero_lead=False):
    """Return a random digit string of the given length (no leading zero unless allowed).

    Args:
        source: random.Random.
        length: digit count.
        allow_zero_lead: permit a leading zero.
    """
    try:
        first = source.choice("0123456789" if allow_zero_lead else "123456789")
        return first + "".join(source.choice("0123456789") for _ in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"random_digits failed: {error}") from error


def random_mul_lines(chunk_index, chunk_size, prefix):
    """Return the lines of one chunk of the random 1..20 x 1..20 digit set (deterministic per chunk).

    Args:
        chunk_index: chunk number.
        chunk_size: lines per chunk.
        prefix: sentinel prefix of the style.
    """
    try:
        source = random.Random(RANDOM_SEED * 1000 + chunk_index)
        lines = []
        for _index in range(chunk_size):
            left = random_digits(source, source.randint(1, 20))
            right = random_digits(source, source.randint(1, 20))
            lines.append(f"{prefix}{left}{source.choice(MUL_OPERATORS)}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"random_mul_lines failed: {error}") from error


def nines(count):
    """Return a string of count nines.

    Args:
        count: length.
    """
    try:
        return "9" * count
    except Exception as error:
        raise RuntimeError(f"nines failed: {error}") from error


def special_groups(prefix):
    """Return {group: [lines]} of the hand-picked groups: overflow, malformed, packed, prose.

    Packed and prose lines carry the style's prefix before every expression (strict mode needs it).

    Args:
        prefix: sentinel prefix of the style ("" or "=").
    """
    try:
        source = random.Random(RANDOM_SEED)
        overflow = []
        for left_digits, right_digits in ((21, 1), (1, 21), (21, 21), (22, 3), (3, 22), (25, 25), (30, 2), (21, 20),
                                          (20, 21), (40, 40)):
            for operator in MUL_OPERATORS:
                overflow.append(f"{nines(left_digits)}{operator}{nines(right_digits)}=")
                overflow.append(f"1{'0' * (left_digits - 1)}{operator}{random_digits(source, right_digits)}=")
        malformed = ["3\u00d74\u00d75=", "3*4*5=", "1.5\u00d72=", "2\u00d71.5=", "-3\u00d74=", "3\u00d7-4=", "2\u00d7=",
                     "\u00d73=", "0\u00d70=", "007\u00d78=", "9\u00d79=81", "9*9=81", "0*5=", "5*0=", "00\u00d700=",
                     "000\u00d7000=", "10\u00d710=", "100\u00d7100=", "1\u00d71=1", "1\u00d71==", "1\u00d71=?",
                     "1\u00d71 =", "1 \u00d7 1=", "1\u00d7 1=", "1 \u00d71=", "\u00d7=", "1\u00d7\u00d71=",
                     "12\u00d734=5", "12\u00d734=408", "12\u00d734=409", "a12\u00d734=", "12\u00d734=b",
                     "(12\u00d734=)", "x12\u00d734=", "12x34=", "12X34=", "1,000\u00d72=", "1_0\u00d72=",
                     "0.5\u00d70.5=", "5\u00d75=\u00d75=", "1+1\u00d73=", "1\u00d73+1=", "2\u00d73\u00f72=",
                     "6\u00f72\u00d73=", "-2\u00d7-3=", "+2\u00d73="]
        packed = []
        pieces = ["12\u00d734=", "5*6=", "999\u00d7999=", "7+8=", "9-4=", "6/3=", "8\u00f72=", "100\u00d7100=",
                  "0\u00d79=", "1\u00d71=", f"{nines(20)}\u00d7{nines(20)}=", "17/5=", f"5{MINUS}9=", "2*2*=", "11\u00d711="]
        for count in (2, 3, 4, 5, 6):
            for _round in range(4):
                parts = [prefix + source.choice(pieces) for _ in range(count)]
                if _round == 0:
                    parts = [prefix + "9\u00d79="] * count
                packed.append(" ".join(parts))
            packed.append(" ".join(prefix + f"{random_digits(source, source.randint(1, 8))}{source.choice(MUL_OPERATORS)}"
                                   f"{random_digits(source, source.randint(1, 8))}=" for _ in range(count)))
        packed.append(prefix + "12\u00d734=" + prefix + "5\u00d76=")
        packed.append(prefix + "12\u00d734= " + "x" * 30 + " " + prefix + "5\u00d76=")
        prose = [f"Total: {prefix}12\u00d734= and {prefix}5*6= done.", f"{prefix}12\u00d734= is the answer",
                 f"The area is {prefix}12\u00d734=", f"x {prefix}12\u00d734=", f"\u00a0{prefix}12\u00d734=",
                 f"{prefix}12\u00d734=\u00a0{prefix}5\u00d76=", f"12{NBSP}\u00d734=", f"12\u00d7{NBSP}34=",
                 f"{prefix}12\u00d734={NBSP}", f"{NBSP}{NBSP}{prefix}999\u00d7999=", f"Result:{NBSP}{prefix}9*9=",
                 f"{prefix}12\u00d734=\n{prefix}5\u00d76=", f"\t{prefix}12\u00d734=", f"\u200b{prefix}12\u00d734=",
                 f"({prefix}12\u00d734=)", f"{prefix}12\u00d734=,{prefix}5\u00d76=", f"a{prefix}12\u00d734=",
                 f"{prefix}12\u00d734=a", "x" * 40 + f" {prefix}9\u00d79=", f"{prefix}9\u00d79= " + "x" * 40,
                 f"1+1= {prefix}12\u00d734= 2+2=", f"7\u00f72= {prefix}12\u00d734= 7/2="]
        return {"overflow": overflow, "malformed": malformed, "packed": packed, "prose": prose}
    except Exception as error:
        raise RuntimeError(f"special_groups failed: {error}") from error


def variants_of(lines, prefix):
    """Return each line as typed and, for a strict style, also behind the sentinel.

    Args:
        lines: raw lines.
        prefix: sentinel prefix.
    """
    try:
        output = []
        for line in lines:
            output.append(line)
            if prefix and not line.startswith(prefix):
                output.append(prefix + line)
        return output
    except Exception as error:
        raise RuntimeError(f"variants_of failed: {error}") from error


def compare_lines(context, lines, feature_name, group, oracle_check, summary):
    """Shape lines on both fonts, compare signatures, and classify the candidate (and baseline) by the Oracle.

    Args:
        context: StyleContext.
        lines: lines to shape.
        feature_name: key of FEATURE_SETS.
        group: group name for the report.
        oracle_check: True to classify both fonts against the Oracle.
        summary: dict updated in place (lines, differences, oracle counts, examples).
    """
    try:
        features = FEATURE_SETS[feature_name]
        oracle = context.oracles.get(feature_name)
        for text in lines:
            summary["lines"] += 1
            summary["groups"][group] = summary["groups"].get(group, 0) + 1
            cand_sig, cand_ids, cand_clusters = context.candidate.shape(text, features)
            base_sig, base_ids, base_clusters = context.baseline.shape(text, features)
            if cand_sig != base_sig:
                summary["differences"] += 1
                if len(summary["difference_examples"]) < MAX_LISTED:
                    summary["difference_examples"].append({
                        "text": text, "features": feature_name, "style": context.style, "group": group,
                        "candidate": context.decode(context.candidate, context.candidate_display, cand_ids,
                                                    cand_clusters, text)[:200],
                        "baseline": context.decode(context.baseline, context.baseline_display, base_ids,
                                                   base_clusters, text)[:200]})
            if oracle_check and oracle is not None:
                for label, shaper, display, ids, clusters in (
                        ("candidate", context.candidate, context.candidate_display, cand_ids, cand_clusters),
                        ("baseline", context.baseline, context.baseline_display, base_ids, base_clusters)):
                    seen = context.decode(shaper, display, ids, clusters, text)
                    outcome = test_abort_safety.classify(seen, text, oracle)
                    key = f"{label}/{outcome}"
                    summary["oracle"][key] = summary["oracle"].get(key, 0) + 1
                    if outcome != test_abort_safety.OUTCOME_CORRECT and len(summary["oracle_examples"]) < MAX_LISTED:
                        summary["oracle_examples"].append({"who": label, "text": text, "features": feature_name,
                                                           "style": context.style, "outcome": outcome,
                                                           "seen": seen[:160], "expected": oracle.render(text)[:160]})
    except Exception as error:
        raise RuntimeError(f"compare_lines failed: {error}") from error


def new_summary(task):
    """Return an empty result dict for a task.

    Args:
        task: the task dict.
    """
    try:
        return {"task": {key: value for key, value in task.items() if key not in ("candidate", "baseline")},
                "lines": 0, "differences": 0, "difference_examples": [], "oracle": {}, "oracle_examples": [],
                "product_checked": 0, "product_wrong": 0, "product_examples": [], "groups": {}}
    except Exception as error:
        raise RuntimeError(f"new_summary failed: {error}") from error


def run_visible_task(task):
    """Worker: one visible-signature task (exhaustive shard, random chunk or special group).

    Args:
        task: dict with kind, style, feature, candidate and baseline font paths, and kind-specific fields.
    """
    try:
        context = get_context(task["style"], task["candidate"], task["baseline"])
        summary = new_summary(task)
        feature_name = task["feature"]
        features = FEATURE_SETS[feature_name]
        if task["kind"] == "exhaustive":
            prefix = context.prefix
            for left in range(task["a_start"], task["a_stop"], task["a_step"]):
                for right in range(0, 1000):
                    text = f"{prefix}{left}{task['operator']}{right}="
                    summary["lines"] += 1
                    cand_sig, cand_ids, cand_clusters = context.candidate.shape(text, features)
                    base_sig, base_ids, base_clusters = context.baseline.shape(text, features)
                    if cand_sig != base_sig:
                        summary["differences"] += 1
                        if len(summary["difference_examples"]) < MAX_LISTED:
                            summary["difference_examples"].append({
                                "text": text, "features": feature_name, "style": context.style, "group": "exhaustive",
                                "candidate": context.decode(context.candidate, context.candidate_display, cand_ids,
                                                            cand_clusters, text)[:200],
                                "baseline": context.decode(context.baseline, context.baseline_display, base_ids,
                                                           base_clusters, text)[:200]})
                    seen = context.decode(context.candidate, context.candidate_display, cand_ids, cand_clusters, text)
                    summary["product_checked"] += 1
                    if seen != f"{text}{left * right}":
                        summary["product_wrong"] += 1
                        if len(summary["product_examples"]) < MAX_LISTED:
                            summary["product_examples"].append({"text": text, "features": feature_name,
                                                                "style": context.style, "seen": seen[:160],
                                                                "expected": f"{text}{left * right}"})
        elif task["kind"] == "random":
            lines = random_mul_lines(task["chunk"], task["chunk_size"], context.prefix)
            compare_lines(context, lines, feature_name, "random", feature_name in ORACLE_FEATURES, summary)
        elif task["kind"] == "special":
            groups = special_groups(context.prefix)
            for group, lines in groups.items():
                compare_lines(context, variants_of(lines, context.prefix), feature_name, group,
                              feature_name in ORACLE_FEATURES, summary)
        elif task["kind"] == "lines":
            compare_lines(context, task["lines"], feature_name, task.get("group", "lines"),
                          feature_name in ORACLE_FEATURES, summary)
        else:
            raise ValueError(f"unknown task kind {task['kind']}")
        return summary
    except Exception as error:
        raise RuntimeError(f"run_visible_task({task.get('kind')}, {task.get('style')}) failed: {error}") from error


def merge_summaries(summaries):
    """Merge worker summaries: sum the counters and keep the first examples.

    Args:
        summaries: list of dicts from run_visible_task.
    """
    try:
        merged = {"lines": 0, "differences": 0, "difference_examples": [], "oracle": {}, "oracle_examples": [],
                  "product_checked": 0, "product_wrong": 0, "product_examples": [], "groups": {}}
        for summary in summaries:
            for key in ("lines", "differences", "product_checked", "product_wrong"):
                merged[key] += summary[key]
            for key in ("difference_examples", "oracle_examples", "product_examples"):
                merged[key] = (merged[key] + summary[key])[:MAX_LISTED]
            for key, count in summary.get("groups", {}).items():
                merged["groups"][key] = merged["groups"].get(key, 0) + count
            for key, count in summary["oracle"].items():
                merged["oracle"][key] = merged["oracle"].get(key, 0) + count
        return merged
    except Exception as error:
        raise RuntimeError(f"merge_summaries failed: {error}") from error
