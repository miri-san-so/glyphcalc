"""Shared machinery of the v4.0 checkers (check4.py, cut4.py).

Reuses research/artifacts/v3.4/check/check_lib.py (Shaper: uharfbuzz shaping with decomposed-outline hashes, glyph IDs
decoded through the display map, compact post names resolved by the glyph-ID map). Import-safe in a spawned worker.

Labels used in reports: MEASURED (run on this machine) and ESTIMATE (argued).
"""

import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import repo_location  # noqa: E402  (finds the repository, loads the v3.4 check_lib for it)
import check_lib  # noqa: E402  (also puts the repo's tests and src on sys.path)
import long_div_oracle  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

GIT_PREFIX = "git:"
STYLES = check_lib.STYLES
TIMES = check_lib.TIMES
MINUS = check_lib.MINUS
DIVIDE = check_lib.DIVIDE
FEATURE_SETS = check_lib.FEATURE_SETS
MAX_EXAMPLES = 20
FEATURE_PLAIN = "plain"
FEATURE_SS01 = "ss01"
FEATURE_SS02 = "ss02"
DIV_FEATURES = (FEATURE_PLAIN, FEATURE_SS02)
ALL_FEATURES = (FEATURE_PLAIN, FEATURE_SS01, FEATURE_SS02)
LONG_DIVISOR = re.compile("[/" + DIVIDE + "][0-9]{4,}")
DOCTOR_MARK = "doctored"
DOCTOR_SWAP = "swap38"
DOCTOR_DROPCUT = "dropcut"
DOCTOR_DROPLAST = "droplast"
DOCTOR_DUP = "dupdigit"
DOCTORS = (DOCTOR_SWAP, DOCTOR_DROPCUT, DOCTOR_DROPLAST, DOCTOR_DUP)
OUTCOME_OK = "ok"
OUTCOME_NONE = "none"
OUTCOME_WRONG = "wrong"
OUTCOME_ALT_PREFIX = "alt:"
SEED_BASE = 4000
DIGITS = "0123456789"
FIXED_DIVISORS = ("0", "00", "000", "007", "010", "001", "099", "100", "999", "256", "512", "625", "128", "10",
                  "11", "12", "16", "25", "37", "64", "97", "99", "101", "125", "333", "500")


GLYPH_IDS_SUFFIX = ".glyphids.json"
DISPLAY_SUFFIX = ".display.json"
_MAP_CACHE = {}


def build_dirs_of(ttf_path):
    """Return the directories that may hold a font's build maps, in order: beside the font, ../build of its
    directory, build/ beside it, and $GLYPHCALC_REPO/glyphcalc/build.

    Args:
        ttf_path: path of the TTF.
    """
    try:
        folder = os.path.dirname(os.path.abspath(ttf_path))
        dirs = [folder, os.path.join(folder, "..", "build"), os.path.join(folder, "build")]
        repo = os.environ.get(repo_location.ENV_REPO)
        if repo:
            dirs.append(os.path.join(repo, "glyphcalc", "build"))
        return [os.path.abspath(path) for path in dirs]
    except Exception as error:
        raise RuntimeError(f"build_dirs_of failed: {error}") from error


def find_build_maps(ttf_path):
    """Return (glyph-ID map path, display map path) of a font: the first directory whose glyph-ID map has exactly the
    font's glyph count (a map of another build with the same file name is never accepted). Raises when none matches.

    Args:
        ttf_path: path of the TTF.
    """
    try:
        key = os.path.abspath(ttf_path)
        if key in _MAP_CACHE:
            return _MAP_CACHE[key]
        import json
        base = os.path.splitext(os.path.basename(ttf_path))[0]
        count = constants.font_glyph_count(ttf_path)
        tried = []
        for folder in build_dirs_of(ttf_path):
            ids_path = os.path.join(folder, base + GLYPH_IDS_SUFFIX)
            if not os.path.exists(ids_path):
                continue
            with open(ids_path, encoding="utf-8") as handle:
                names = json.load(handle)[constants.GLYPH_IDS_KEY]
            if len(names) != count:
                tried.append(f"{ids_path} has {len(names)} glyphs, the font {count}")
                continue
            display_path = os.path.join(folder, base + DISPLAY_SUFFIX)
            if not os.path.exists(display_path):
                tried.append(f"{ids_path} matches but {display_path} is missing")
                continue
            _MAP_CACHE[key] = (ids_path, display_path)
            return _MAP_CACHE[key]
        raise RuntimeError(f"no glyph-ID map with {count} glyphs and display map for {ttf_path} (set "
                           f"{repo_location.ENV_REPO} or put the maps beside the font or in ../build); rejected: {tried}")
    except Exception as error:
        raise RuntimeError(f"find_build_maps({ttf_path}) failed: {error}") from error


_ORIGINAL_LOAD_IDS = constants.load_glyph_id_names


def strict_load_glyph_id_names(font_path):
    """Replacement for constants.load_glyph_id_names: the glyph-ID map whose glyph count equals the font's, searched in
    build_dirs_of order; an error (never None, never post names) when the font has no such map.

    Args:
        font_path: path of the font.
    """
    try:
        if not isinstance(font_path, (str, os.PathLike)) or not os.path.exists(os.fspath(font_path)):
            return _ORIGINAL_LOAD_IDS(font_path)
        import json
        ids_path = find_build_maps(os.fspath(font_path))[0]
        with open(ids_path, encoding="utf-8") as handle:
            return json.load(handle)[constants.GLYPH_IDS_KEY]
    except Exception as error:
        raise RuntimeError(f"strict_load_glyph_id_names({font_path}) failed: {error}") from error


constants.load_glyph_id_names = strict_load_glyph_id_names


def log_line(message):
    """Return a message with a timestamp prefix.

    Args:
        message: text.
    """
    try:
        import time
        return f"[{time.strftime('%H:%M:%S')}] {message}"
    except Exception as error:
        raise RuntimeError(f"log_line failed: {error}") from error


def resolve_fontset(path):
    """Return {style: {ttf, display, glyph_ids}} for a directory of GlyphCalc-<style>.ttf files or one TTF.

    A directory is searched itself and in its fonts/ and build/ subdirectories; the maps are looked for beside the
    font, in build/ and in ../build/ (check_lib.find_sibling).

    A path "git:v3.4" extracts that tag's fonts and maps (git show, read-only) into a new temporary directory.

    Args:
        path: directory, TTF path or git:<tag>.
    """
    try:
        found = {}
        candidates = []
        if path.startswith(GIT_PREFIX):
            import tempfile
            path = check_lib.extract_baseline(path[len(GIT_PREFIX):],
                                              tempfile.mkdtemp(prefix="glyphcalc-baseline-"))
        if os.path.isfile(path):
            name = os.path.basename(path)
            for style in STYLES:
                if name == check_lib.FONT_PATTERN.format(style=style):
                    candidates.append((style, path))
            if not candidates:
                raise ValueError(f"{path}: file name is not GlyphCalc-<style>.ttf")
        else:
            for style in STYLES:
                for folder in (path, os.path.join(path, "fonts"), os.path.join(path, "build")):
                    ttf = os.path.join(folder, check_lib.FONT_PATTERN.format(style=style))
                    if os.path.exists(ttf):
                        candidates.append((style, ttf))
                        break
        for style, ttf in candidates:
            glyph_ids, display = find_build_maps(ttf)
            found[style] = {"ttf": os.path.abspath(ttf), "display": display, "glyph_ids": glyph_ids}
        if not found:
            raise RuntimeError(f"no GlyphCalc-<style>.ttf under {path}")
        return found
    except Exception as error:
        raise RuntimeError(f"resolve_fontset({path}) failed: {error}") from error


class Side:
    """One font of one style: shaper, display map and decoding helpers."""

    def __init__(self, paths, style):
        """Load the font.

        Args:
            paths: {ttf, display, glyph_ids}.
            style: style name.
        """
        try:
            self.paths = paths
            self.style = style
            self.shaper = check_lib.Shaper(paths["ttf"])
            self.widths, self.display = testlib.load_display_map(paths["display"])
            self.result_glyphs = self.display.get(testlib.RESULT_GLYPHS_KEY, frozenset())
            self.doctor = None
            self.name_to_id = {self.shaper.internal(glyph_id): glyph_id for glyph_id in range(len(self.shaper.order))}
        except Exception as error:
            raise RuntimeError(f"Side({paths['ttf']}) failed: {error}") from error

    def apply_doctor(self, glyph_ids, clusters):
        """Return glyph IDs and clusters altered by the negative-control doctor (a deliberately wrong font).

        swap38: the result digits 3 and 8 swap places; dropcut: the cut marker is removed; droplast: the last
        visible result glyph is removed; dupdigit: the first result digit is drawn twice.

        Args:
            glyph_ids: shaped glyph IDs.
            clusters: clusters.
        """
        try:
            ids, spots = list(glyph_ids), list(clusters)
            if self.doctor == DOCTOR_SWAP:
                three, eight = self.name_to_id["res3"], self.name_to_id["res8"]
                ids = [eight if glyph_id == three else three if glyph_id == eight else glyph_id for glyph_id in ids]
            elif self.doctor == DOCTOR_DROPCUT:
                cut = self.name_to_id.get("resCut")
                keep = [index for index, glyph_id in enumerate(ids) if glyph_id != cut]
                ids, spots = [ids[index] for index in keep], [spots[index] for index in keep]
            elif self.doctor == DOCTOR_DROPLAST:
                visible = [index for index, glyph_id in enumerate(ids)
                           if self.shaper.internal(glyph_id) in self.result_glyphs and self.display.get(self.shaper.internal(glyph_id))]
                if visible:
                    ids.pop(visible[-1])
                    spots.pop(visible[-1])
            elif self.doctor == DOCTOR_DUP:
                visible = [index for index, glyph_id in enumerate(ids)
                           if self.shaper.internal(glyph_id) in self.result_glyphs and self.display.get(self.shaper.internal(glyph_id))]
                if visible:
                    ids.insert(visible[0], ids[visible[0]])
                    spots.insert(visible[0], spots[visible[0]])
            return ids, spots
        except Exception as error:
            raise RuntimeError(f"apply_doctor failed: {error}") from error

    def run(self, text, feature):
        """Shape one line; return (signature, glyph IDs, clusters). With a doctor set (negative controls) the glyph IDs
        are altered after shaping, and the signature is rebuilt from them.

        Args:
            text: line.
            feature: key of FEATURE_SETS.
        """
        try:
            signature, glyph_ids, clusters = self.shaper.shape(text, FEATURE_SETS[feature])
            if self.doctor:
                doctored_ids, doctored_clusters = self.apply_doctor(glyph_ids, clusters)
                if doctored_ids != list(glyph_ids):
                    signature = signature + ((DOCTOR_MARK, tuple(doctored_ids), 0),)
                glyph_ids, clusters = doctored_ids, doctored_clusters
            return signature, glyph_ids, clusters
        except Exception as error:
            raise RuntimeError(f"Side.run({text!r}) failed: {error}") from error

    def seen(self, glyph_ids, clusters, text):
        """Return the visible text of a shaping, decoded by glyph ID through the display map.

        Args:
            glyph_ids: shaped glyph IDs.
            clusters: clusters.
            text: input line.
        """
        try:
            names = [self.shaper.internal(glyph_id) for glyph_id in glyph_ids]
            return test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, self.display), False)
        except Exception as error:
            return f"<decode failed: {error}>"

    def result_outlines(self, glyph_ids):
        """Return [(text, outline hash)] of the visible result glyphs of a shaping, in logical order.

        Args:
            glyph_ids: shaped glyph IDs.
        """
        try:
            pairs = []
            for glyph_id in glyph_ids:
                name = self.shaper.internal(glyph_id)
                if name in self.result_glyphs and self.display.get(name):
                    pairs.append((self.display[name], self.shaper.outline_hash(glyph_id)))
            return pairs
        except Exception as error:
            raise RuntimeError(f"result_outlines failed: {error}") from error


_SIDES = {}


def get_side(paths, style, doctor=None):
    """Return the per-process cached Side.

    Args:
        paths: font paths.
        style: style name.
        doctor: negative-control doctor name or None.
    """
    try:
        key = (paths["ttf"], style, doctor)
        if key not in _SIDES:
            _SIDES[key] = Side(paths, style)
            _SIDES[key].doctor = doctor
        return _SIDES[key]
    except Exception as error:
        raise RuntimeError(f"get_side failed: {error}") from error


def style_prefix(style):
    """Return the sentinel prefix of a style ("" or "=").

    Args:
        style: style name.
    """
    try:
        return test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
    except Exception as error:
        raise RuntimeError(f"style_prefix failed: {error}") from error


_ORACLES = {}


def get_oracles(style, feature):
    """Return the per-process cached {variant: LongOracle} of a style and feature.

    Args:
        style: style name.
        feature: FEATURE_PLAIN, FEATURE_SS01 or FEATURE_SS02 (ss01 shows the bead display, no oracle).
    """
    try:
        key = (style, feature == FEATURE_SS02)
        if key not in _ORACLES:
            _ORACLES[key] = long_div_oracle.build_oracles(test_harfbuzz.STYLE_BOUNDARY[style], key[1])
        return _ORACLES[key]
    except Exception as error:
        raise RuntimeError(f"get_oracles failed: {error}") from error


_V34_ORACLES = {}


def get_v34_oracle(style, feature):
    """Return the per-process cached plain testlib.Oracle of v3.4 (divisors of at most 3 typed digits compute, the rest
    show nothing): what an old font must show on every line.

    Args:
        style: style name.
        feature: FEATURE_PLAIN, FEATURE_SS01 or FEATURE_SS02.
    """
    try:
        key = (style, feature == FEATURE_SS02)
        if key not in _V34_ORACLES:
            widths = testlib.OperandWidths(constants.DEFAULT_MAX_DIGITS, constants.DEFAULT_ADDSUB_DIGITS, div_digits=3)
            form = constants.DIVISION_FORM_REMAINDER if key[1] else constants.DIVISION_FORM_DECIMAL
            _V34_ORACLES[key] = testlib.Oracle(widths, test_harfbuzz.STYLE_BOUNDARY[style], True, None,
                                               division_form=form)
        return _V34_ORACLES[key]
    except Exception as error:
        raise RuntimeError(f"get_v34_oracle failed: {error}") from error


def reference_outlines(side):
    """Return {unit text: set of outline hashes} of the result glyphs of a font, learned from lines whose result is
    known to show every unit (digits, point, bars, marker, r, E). Used to check the outlines of a font that shows
    results no old font shows.

    Args:
        side: Side of a trusted font (v3.4).
    """
    try:
        prefix = style_prefix(side.style)
        table = {}
        lines = [f"{prefix}{text}" for text in ("1/97=", "1/81=", "1/7=", "1/13=", "1000/37=", "1/0=", "1/3=",
                                                "1/6=", "97/7=", "12345678901234567890/7=")]
        for feature in DIV_FEATURES:
            for text in lines:
                _signature, glyph_ids, _clusters = side.run(text, feature)
                for unit, shape_hash in side.result_outlines(glyph_ids):
                    table.setdefault(unit, set()).add(shape_hash)
        for unit in DIGITS:
            if unit not in table:
                raise RuntimeError(f"reference outlines miss digit {unit}")
        return table
    except Exception as error:
        raise RuntimeError(f"reference_outlines failed: {error}") from error


def new_counters():
    """Return an empty per-task result.

    """
    try:
        return {"lines": 0, "equal": 0, "differ": 0, "wrong": 0, "old_wrong": 0, "groups": {}, "outcomes": {},
                "examples": {"differ": [], "wrong": [], "old_wrong": [], "alt": [], "outline": [], "none": []},
                "old_outcomes": {}, "outline_bad": 0, "v34_like": 0, "none": 0}
    except Exception as error:
        raise RuntimeError(f"new_counters failed: {error}") from error


def add_example(summary, kind, entry):
    """Append an example to a summary if fewer than MAX_EXAMPLES are kept.

    Args:
        summary: result dict.
        kind: key of summary["examples"].
        entry: dict.
    """
    try:
        bucket = summary["examples"][kind]
        if len(bucket) < MAX_EXAMPLES:
            bucket.append(entry)
    except Exception as error:
        raise RuntimeError(f"add_example failed: {error}") from error


def merge_counters(parts):
    """Merge task results in the order given (examples keep the first MAX_EXAMPLES).

    Args:
        parts: list of dicts from new_counters.
    """
    try:
        merged = new_counters()
        for part in parts:
            for key in ("lines", "equal", "differ", "wrong", "old_wrong", "outline_bad", "v34_like", "none"):
                merged[key] += part[key]
            for key in ("groups", "outcomes", "old_outcomes"):
                for name, count in part[key].items():
                    merged[key][name] = merged[key].get(name, 0) + count
            for kind, entries in part["examples"].items():
                merged["examples"][kind] = (merged["examples"][kind] + entries)[:MAX_EXAMPLES]
        return merged
    except Exception as error:
        raise RuntimeError(f"merge_counters failed: {error}") from error


def expected_text(oracles, text, variant=long_div_oracle.DEFAULT_NAME):
    """Return the expected visible text of a line under one policy variant.

    Args:
        oracles: {variant: LongOracle}.
        text: line.
        variant: name in long_div_oracle.VARIANTS.
    """
    try:
        return oracles[variant].render_with_policy(text)
    except Exception as error:
        raise RuntimeError(f"expected_text failed: {error}") from error


def compare_lines(task, lines, feature, group, summary, with_oracle=True, same_font=False):
    """Shape lines on the old and the new font; count equal / differ / wrong and keep examples.

    equal: the visible signature (outline hash, advance, cluster of every glyph that draws or advances) is the same.
    wrong: the new font's visible text differs from the oracle (v3.4's input policy plus the long-divisor rule).

    Args:
        task: task dict with style, old, new paths.
        lines: lines to shape.
        feature: key of FEATURE_SETS.
        group: group label.
        summary: result dict, updated in place.
        with_oracle: also count wrong (needs plain or ss02).
        same_font: old and new are the same file: shape once.
    """
    try:
        style = task["style"]
        old_side = get_side(task["old"], style)
        new_side = old_side if same_font else get_side(task["new"], style, task.get("doctor"))
        oracles = get_oracles(style, feature) if with_oracle and feature != FEATURE_SS01 else None
        summary["groups"][group] = summary["groups"].get(group, 0) + len(lines)
        for entry in lines:
            text, given = entry if isinstance(entry, tuple) else (entry, None)
            summary["lines"] += 1
            new_signature, new_ids, new_clusters = new_side.run(text, feature)
            if same_font:
                old_signature, old_ids, old_clusters = new_signature, new_ids, new_clusters
            else:
                old_signature, old_ids, old_clusters = old_side.run(text, feature)
            if new_signature == old_signature:
                summary["equal"] += 1
            else:
                summary["differ"] += 1
                add_example(summary, "differ", {
                    "line": text, "style": style, "feature": feature, "group": group,
                    "old": old_side.seen(old_ids, old_clusters, text)[:160],
                    "new": new_side.seen(new_ids, new_clusters, text)[:160]})
            if oracles is not None or given is not None:
                expected = given if given is not None else expected_text(oracles, text)
                new_seen = new_side.seen(new_ids, new_clusters, text)
                if new_seen != expected:
                    summary["wrong"] += 1
                    add_example(summary, "wrong", {"line": text, "style": style, "feature": feature, "group": group,
                                                   "seen": new_seen[:160], "expected": expected[:160]})
                if not same_font:
                    old_seen = old_side.seen(old_ids, old_clusters, text)
                    if old_seen != expected:
                        summary["old_wrong"] += 1
                        add_example(summary, "old_wrong", {"line": text, "style": style, "feature": feature,
                                                           "group": group, "seen": old_seen[:160],
                                                           "expected": expected[:160]})
    except Exception as error:
        raise RuntimeError(f"compare_lines({group}) failed: {error}") from error


def classify_long(oracles, text, seen, v34_oracle=None):
    """Return (OUTCOME_OK | OUTCOME_ALT_PREFIX + variant | OUTCOME_NONE | OUTCOME_WRONG, expected text) for a line with
    a long divisor. NONE means the font shows exactly what v3.4 shows (nothing for the long divisors, everything else
    computed).

    Args:
        oracles: {variant: LongOracle}.
        text: line.
        seen: visible text of the font under test.
        v34_oracle: plain testlib.Oracle of v3.4 (get_v34_oracle); without it NONE means "the line, untouched".
    """
    try:
        expected = expected_text(oracles, text)
        if seen == expected:
            return OUTCOME_OK, expected
        for name in oracles:
            if name != long_div_oracle.DEFAULT_NAME and seen == expected_text(oracles, text, name):
                return OUTCOME_ALT_PREFIX + name, expected
        if seen == text or (v34_oracle is not None and seen == v34_oracle.render(text)):
            return OUTCOME_NONE, expected
        return OUTCOME_WRONG, expected
    except Exception as error:
        raise RuntimeError(f"classify_long failed: {error}") from error


def check_outlines(side, reference, glyph_ids, expected_result_text):
    """Return True if the visible result glyphs of a shaping draw the reference outlines of the expected units.

    Only the first expression's result is compared when the expected text is that result (lines with one
    expression). The units are compared in order; a unit missing from the reference table is ignored.

    Args:
        side: Side of the font under test.
        reference: table from reference_outlines.
        glyph_ids: shaped glyph IDs.
        expected_result_text: the result text of the line's single expression.
    """
    try:
        expected_units = long_div_oracle.result_glyph_units(expected_result_text)
        drawn = side.result_outlines(glyph_ids)
        if [unit for unit, _hash in drawn] != expected_units:
            return False
        for unit, shape_hash in drawn:
            allowed = reference.get(unit)
            if allowed is not None and shape_hash not in allowed:
                return False
        return True
    except Exception as error:
        raise RuntimeError(f"check_outlines failed: {error}") from error


def long_lines_check(task, lines, feature, group, summary):
    """Shape long-divisor lines on the new and old font; classify the new by the oracle (ok / alt / none / wrong) and
    require the old (v3.4) to show nothing.

    Args:
        task: task dict.
        lines: lines (each with at most one expression).
        feature: FEATURE_PLAIN or FEATURE_SS02.
        group: group label.
        summary: result dict.
    """
    try:
        style = task["style"]
        old_side = get_side(task["old"], style)
        new_side = get_side(task["new"], style, task.get("doctor"))
        oracles = get_oracles(style, feature)
        reference = task.get("reference_table") or get_reference(old_side)
        summary["groups"][group] = summary["groups"].get(group, 0) + len(lines)
        for text in lines:
            summary["lines"] += 1
            _signature, new_ids, new_clusters = new_side.run(text, feature)
            _old_signature, old_ids, old_clusters = old_side.run(text, feature)
            new_seen = new_side.seen(new_ids, new_clusters, text)
            old_seen = old_side.seen(old_ids, old_clusters, text)
            if task.get("fake"):
                new_seen = fake_seen(task["fake"], oracles, text)
            v34_oracle = get_v34_oracle(style, feature)
            outcome, expected = classify_long(oracles, text, new_seen, v34_oracle)
            key = f"{outcome}"
            summary["outcomes"][key] = summary["outcomes"].get(key, 0) + 1
            old_outcome = "none" if old_seen in (text, v34_oracle.render(text)) else "shows-result"
            summary["old_outcomes"][old_outcome] = summary["old_outcomes"].get(old_outcome, 0) + 1
            if outcome == OUTCOME_OK:
                summary["equal"] += 1
                if expected != text and expected.startswith(text) and task.get("check_outlines", True) \
                        and not task.get("fake"):
                    result_text = expected[len(text):]
                    if result_text and not check_outlines(new_side, reference, new_ids, result_text):
                        summary["outline_bad"] += 1
                        add_example(summary, "outline", {"line": text, "style": style, "feature": feature,
                                                         "seen": new_seen[:160]})
            elif outcome.startswith(OUTCOME_ALT_PREFIX):
                summary["differ"] += 1
                add_example(summary, "alt", {"line": text, "style": style, "feature": feature, "variant": outcome,
                                             "seen": new_seen[:160], "default expected": expected[:160]})
            elif outcome == OUTCOME_NONE:
                summary["none"] += 1
                add_example(summary, "none", {"line": text, "style": style, "feature": feature,
                                              "seen": new_seen[:160], "expected": expected[:160]})
            else:
                summary["wrong"] += 1
                add_example(summary, "wrong", {"line": text, "style": style, "feature": feature, "outcome": outcome,
                                               "seen": new_seen[:160], "expected": expected[:160]})
            if new_seen == v34_oracle.render(text):
                summary["v34_like"] += 1
            if old_outcome != "none":
                summary["old_wrong"] += 1
                add_example(summary, "old_wrong", {"line": text, "style": style, "feature": feature,
                                                   "seen": old_seen[:160]})
    except Exception as error:
        raise RuntimeError(f"long_lines_check({group}) failed: {error}") from error


FAKE_EXACT = "exact"
FAKE_ROUND = "round"
FAKE_DROPCUT = "dropcut"
FAKE_NOTHING = "nothing"
FAKE_ALT_PREFIX = "alt:"
FAKES = (FAKE_EXACT, FAKE_ROUND, FAKE_DROPCUT, FAKE_NOTHING)


def fake_seen(kind, oracles, text):
    """Return a fabricated output of a "new font" for the oracle's own self-test (no font involved): the oracle's
    exact answer, a variant's answer, a rounded one (last digit + 1), one without the marker, or nothing.

    Args:
        kind: FAKE_EXACT, FAKE_ROUND, FAKE_DROPCUT, FAKE_NOTHING or "alt:<variant>".
        oracles: {variant: LongOracle}.
        text: line.
    """
    try:
        expected = expected_text(oracles, text)
        if kind == FAKE_EXACT:
            return expected
        if kind == FAKE_NOTHING:
            return text
        if kind.startswith(FAKE_ALT_PREFIX):
            return expected_text(oracles, text, kind[len(FAKE_ALT_PREFIX):])
        if kind == FAKE_DROPCUT:
            return expected.replace(long_div_oracle.CUT_MARKER, "")
        if kind == FAKE_ROUND:
            digits = [index for index, character in enumerate(expected) if character in DIGITS]
            if expected.endswith(long_div_oracle.CUT_MARKER) and len(digits) > len(text) // 2:
                index = digits[-1]
                return expected[:index] + str((int(expected[index]) + 1) % 10) + expected[index + 1:]
            return expected
        raise ValueError(f"unknown fake {kind}")
    except Exception as error:
        raise RuntimeError(f"fake_seen failed: {error}") from error


_REFERENCES = {}


def get_reference(old_side):
    """Return the per-process cached reference outline table of an old-font Side.

    Args:
        old_side: Side.
    """
    try:
        key = (old_side.paths["ttf"], old_side.style)
        if key not in _REFERENCES:
            _REFERENCES[key] = reference_outlines(old_side)
        return _REFERENCES[key]
    except Exception as error:
        raise RuntimeError(f"get_reference failed: {error}") from error


# ---------------------------------------------------------------------------------------------------------------
# Line generators (all deterministic; every function takes the style prefix).
# ---------------------------------------------------------------------------------------------------------------

def digits_text(source, length, leading_zero=False):
    """Return a random digit string.

    Args:
        source: random.Random.
        length: digit count.
        leading_zero: allow a leading 0.
    """
    try:
        return check_lib.random_digits(source, length, leading_zero) if length > 0 else ""
    except Exception as error:
        raise RuntimeError(f"digits_text failed: {error}") from error


def operand_samples(source, length):
    """Return a few operands of one length: all nines, a power of ten, all ones, and two random ones.

    Args:
        source: random.Random.
        length: digit count.
    """
    try:
        return ["9" * length, "1" + "0" * (length - 1), "1" * length, digits_text(source, length),
                digits_text(source, length)]
    except Exception as error:
        raise RuntimeError(f"operand_samples failed: {error}") from error


def mul_width_lines(prefix, seed):
    """Return multiplication lines for every width pair 1..20 x 1..20 (nines, powers of ten, ones, random).

    Args:
        prefix: style prefix.
        seed: random seed.
    """
    try:
        source = random.Random(SEED_BASE + seed)
        lines = []
        for left_width in range(1, 21):
            for right_width in range(1, 21):
                lefts = operand_samples(source, left_width)
                rights = operand_samples(source, right_width)
                for index in range(len(lefts)):
                    lines.append(f"{prefix}{lefts[index]}{source.choice(check_lib.MUL_OPERATORS)}{rights[index]}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"mul_width_lines failed: {error}") from error


def mul_mixed_lines(prefix, seed, count):
    """Return multiplication lines in other contexts: chains, decimals, signs, packed lines and prose.

    Args:
        prefix: style prefix.
        seed: random seed.
        count: number of lines.
    """
    try:
        source = random.Random(SEED_BASE + 77 + seed)
        lines = []
        for _index in range(count):
            kind = source.randint(0, 7)
            first = digits_text(source, source.randint(1, 20))
            second = digits_text(source, source.randint(1, 20))
            third = digits_text(source, source.randint(1, 6))
            operator = source.choice(check_lib.MUL_OPERATORS)
            if kind == 0:
                lines.append(f"{prefix}{first}{operator}{second}= {prefix}{third}{operator}{third}=")
            elif kind == 1:
                lines.append(f"{prefix}{first}{operator}{second}{operator}{third}=")
            elif kind == 2:
                lines.append(f"{prefix}{first}.{third}{operator}{second}=")
            elif kind == 3:
                lines.append(f"{prefix}{first}+{second}{operator}{third}=")
            elif kind == 4:
                lines.append(f"{prefix}{first}{operator}{second}= {prefix}{third}+{third}= {prefix}{third}/{source.randint(1, 9)}=")
            elif kind == 5:
                lines.append(f"Total {prefix}{first}{operator}{second}= and {prefix}{third}{operator}{third}= end")
            elif kind == 6:
                lines.append(f"{prefix}-{first}{operator}{second}=")
            else:
                lines.append(f"{prefix}{first}{operator}{second}={first[:3]}")
        return lines
    except Exception as error:
        raise RuntimeError(f"mul_mixed_lines failed: {error}") from error


def short_div_exhaustive(prefix, operator, a_start, a_stop, a_step):
    """Yield A op B= for A in range(a_start, a_stop, a_step) and B in 0..999.

    Args:
        prefix: style prefix.
        operator: operator character.
        a_start: first A.
        a_stop: stop.
        a_step: step.
    """
    try:
        lines = []
        for left in range(a_start, a_stop, a_step):
            for right in range(0, 1000):
                lines.append(f"{prefix}{left}{operator}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"short_div_exhaustive failed: {error}") from error


def wide_dividend_lines(prefix, seed, random_count):
    """Return divisions with long dividends: A of 1..20 digits (nines, powers of ten, random) over 1-3 digit divisors
    (every divisor of FIXED_DIVISORS and all 1-digit ones, typed with leading zeros too), plus random ones.

    Args:
        prefix: style prefix.
        seed: random seed.
        random_count: number of random lines.
    """
    try:
        source = random.Random(SEED_BASE + 200 + seed)
        lines = []
        divisors = list(DIGITS) + list(FIXED_DIVISORS)
        for width in range(1, 21):
            for left in operand_samples(source, width):
                for right in divisors:
                    lines.append(f"{prefix}{left}{source.choice('/' + DIVIDE)}{right}=")
        for _index in range(random_count):
            left = digits_text(source, source.randint(1, 20), leading_zero=source.random() < 0.1)
            right = digits_text(source, source.randint(1, 3), leading_zero=source.random() < 0.3)
            lines.append(f"{prefix}{left}{source.choice('/' + DIVIDE)}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"wide_dividend_lines failed: {error}") from error


def short_div_context_lines(prefix, seed, count):
    """Return division lines in packed, chained and prose contexts with 1..3 digit divisors.

    Args:
        prefix: style prefix.
        seed: random seed.
        count: number of lines.
    """
    try:
        source = random.Random(SEED_BASE + 300 + seed)
        lines = []
        for _index in range(count):
            first = digits_text(source, source.randint(1, 20))
            second = digits_text(source, source.randint(1, 8))
            right = digits_text(source, source.randint(1, 3), leading_zero=source.random() < 0.3)
            kind = source.randint(0, 5)
            if kind == 0:
                lines.append(f"{prefix}{first}/{right}= {prefix}{second}/{right}=")
            elif kind == 1:
                lines.append(f"Result {prefix}{first}/{right}= and {prefix}{second}+{second}= done")
            elif kind == 2:
                lines.append(f"{prefix}{first}/{right}/{second}=")
            elif kind == 3:
                lines.append(f"{prefix}{first}/{right}={second}")
            elif kind == 4:
                lines.append(f"{prefix}{first}{DIVIDE}{right}= {prefix}{second}*{second}= {prefix}{second}/{right}=")
            else:
                lines.append(f"{prefix}-{first}/{right}= {prefix}{first}.{second}/{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"short_div_context_lines failed: {error}") from error


def long_divisor_edge_lines(prefix):
    """Return hand-picked A op B lines with a divisor of 4..20 typed digits (and 21..25 for the limits).

    Args:
        prefix: style prefix.
    """
    try:
        lines = []
        nines_20 = "9" * 20
        for width in (4, 5, 6, 7, 8, 9, 10, 15, 19, 20):
            divisor_nines = "9" * width
            divisor_power = "1" + "0" * (width - 1)
            divisor_half = "5" + "0" * (width - 1)
            divisor_prime_like = ("7919" * 6)[:width]
            for left in ("0", "1", "7", "10", "99", "1000", "12345678", nines_20, "1" + "0" * 19, "1" * 20):
                for divisor in (divisor_nines, divisor_power, divisor_half, divisor_prime_like, "1" + "0" * (width - 2) + "1",
                                "0" + divisor_nines[1:], "0" * (width - 1) + "7" if width <= 20 else divisor_nines):
                    lines.append(f"{prefix}{left}/{divisor}=")
            # multiples, A equal to B, A one less / more than B, A a multiple of B + remainder
            value = int(divisor_nines)
            for left_value in (value, value - 1, value + 1, value * 3, value * 3 + 5, value // 2, 1):
                if len(str(left_value)) <= 20:
                    lines.append(f"{prefix}{left_value}/{divisor_nines}=")
                    lines.append(f"{prefix}{left_value}{DIVIDE}{divisor_nines}=")
            for exponent in (1, 3, 8, 9):
                lines.append(f"{prefix}1/{2 ** (10 + exponent)}=")
                lines.append(f"{prefix}1/{5 ** (5 + exponent)}=")
        for width in range(4, 21):
            lines.append(f"{prefix}5/{'0' * width}=")
            lines.append(f"{prefix}0/{'0' * width}=")
            lines.append(f"{prefix}0/{'0' * (width - 1)}1=")
            lines.append(f"{prefix}12/{'0' * (width - 2)}12=")
            lines.append(f"{prefix}1/{'0' * (width - 1)}3=")
        for width in range(21, 26):
            lines.append(f"{prefix}5/{'0' * width}=")
            lines.append(f"{prefix}5/{'0' * (width - 1)}7=")
            lines.append(f"{prefix}12345/{'9' * width}=")
            lines.append(f"{prefix}12345/1{'0' * (width - 1)}=")
        for width in (21, 22, 25, 30):
            lines.append(f"{prefix}{'9' * width}/{'9' * 4}=")
            lines.append(f"{prefix}{'9' * width}/{'9' * 20}=")
            lines.append(f"{prefix}{'0' * (width - 1)}1/12345=")
        # an A of exactly 20 digits that starts with zeros (counts its typed length)
        lines.append(f"{prefix}{'0' * 19}5/12345=")
        lines.append(f"{prefix}{'0' * 20}/12345=")
        return lines
    except Exception as error:
        raise RuntimeError(f"long_divisor_edge_lines failed: {error}") from error


def long_divisor_random_lines(prefix, seed, count):
    """Return random A op B lines with B of 4..20 typed digits (a few with leading zeros) and A of 1..20 digits.

    Args:
        prefix: style prefix.
        seed: random seed.
        count: number of lines.
    """
    try:
        source = random.Random(SEED_BASE + 500 + seed)
        lines = []
        for _index in range(count):
            right_width = source.randint(4, 20)
            left_width = source.randint(1, 20)
            right = digits_text(source, right_width, leading_zero=source.random() < 0.15)
            left = digits_text(source, left_width, leading_zero=source.random() < 0.05)
            if source.random() < 0.15:
                left = str(int(right) * source.randint(1, 50))[-20:] if int(right) else left
            lines.append(f"{prefix}{left}{source.choice('/' + DIVIDE)}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"long_divisor_random_lines failed: {error}") from error


def long_divisor_context_lines(prefix, seed, count):
    """Return long-divisor lines in packed, chained and prose contexts (several per line, next to other operators).

    Args:
        prefix: style prefix.
        seed: random seed.
        count: number of lines.
    """
    try:
        source = random.Random(SEED_BASE + 700 + seed)
        lines = []
        for _index in range(count):
            long_right = digits_text(source, source.randint(4, 20))
            long_left = digits_text(source, source.randint(1, 20))
            short = digits_text(source, source.randint(1, 8))
            kind = source.randint(0, 6)
            if kind == 0:
                lines.append(f"{prefix}{long_left}/{long_right}= {prefix}{short}/{long_right}=")
            elif kind == 1:
                lines.append(f"{prefix}{short}/7= {prefix}{long_left}/{long_right}= {prefix}{short}*{short}=")
            elif kind == 2:
                lines.append(f"Ratio {prefix}{long_left}/{long_right}= of the total, {prefix}{short}+{short}= more")
            elif kind == 3:
                lines.append(f"{prefix}{long_left}/{long_right}/{short}=")
            elif kind == 4:
                lines.append(f"{prefix}{long_left}/{long_right}={short}")
            elif kind == 5:
                lines.append(f"{prefix}{long_left}{DIVIDE}{long_right}= {prefix}{long_left}{DIVIDE}{long_right}=")
            else:
                lines.append(f"{prefix}{short}.{short}/{long_right}= {prefix}-{long_left}/{long_right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"long_divisor_context_lines failed: {error}") from error


def regression_lines(prefix, seed, count):
    """Return operator lines that are neither x nor / with a 4+ digit divisor: + - chains, decimals, signs, written
    answers, guards, prose, the v3.4 abort corpus and the `=?` lines. Lines with a divisor of 4+ digits are dropped
    (div-long covers them; v4 changes them on purpose).

    Args:
        prefix: style prefix.
        seed: random seed.
        count: number of random chain lines.
    """
    try:
        source = random.Random(SEED_BASE + 900 + seed)
        widths = testlib.OperandWidths(constants.DEFAULT_MAX_DIGITS, constants.DEFAULT_ADDSUB_DIGITS, div_digits=3)
        lines = []
        for _index in range(count):
            lines.append(prefix + testlib.random_chain_expression(source, widths, integer_cap=source.choice((3, 12, 40, 169))))
        for _index in range(count // 4):
            lines.append(prefix + testlib.random_expression(source, widths, testlib.ADD_SUB_OPERATORS))
        for group_lines in check_lib.special_groups(prefix).values():
            lines += group_lines
        lines += test_abort_safety.test_lines(widths, prefix, constants.DEFAULT_ADDSUB_DIGITS)
        lines += test_abort_safety.qmark_lines(constants.DEFAULT_MAX_DIGITS, prefix, constants.DEFAULT_ADDSUB_DIGITS)
        lines += ["129+871=", "1.5+2.25=", "0.1+0.2=", "-3+5=", "1-2+3-4=", "7-9=(-2)", "2+2=5", "10-2-3=",
                  "2024-12-23=", "a1+1=", "1+1=b", "1 + 1=", "1+1==", "1+1=?", "=1+1=", "= 1+1=", "x= 1+1="]
        return [text for text in lines if not LONG_DIVISOR.search(text)]
    except Exception as error:
        raise RuntimeError(f"regression_lines failed: {error}") from error
