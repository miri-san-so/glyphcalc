#!/usr/bin/env python3
"""Per-op abort sweep on the REAL HarfBuzz versions (decision D50, red team RT4-B F1).

Usage:
    python3 tests/test_abort_engines.py [--versions 14.2.1,15.2.0] [--styles Regular,Strict]
                                        [--samples 24] [--full] [--jobs 6] [--control] [--report PATH]

Prerequisite (once, about 2 minutes after tests/hb_versions/build_harfbuzz.sh has downloaded the tarballs):
    tests/hb_versions/build_abort_probes.sh

It builds tests/hb_versions/build/abort/bin/rt4probe-<version> for HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0,
14.2.1 and 15.2.0: each engine is unchanged except that the budget it computes for a shaping (max_ops) can be
replaced per case, and the probe reports the ops left. An abort then lands exactly where that version's own
accounting puts it. GLYPHCALC_ABORT_PROBES_DIR overrides the directory; research/artifacts/rt4/build/bin
(the red team's build) is used if the test directory has none. A missing version is SKIPPED loudly.

Why: test_abort_safety.py moves the abort with burner passes on uharfbuzz only (one engine version). The
engines disagree on what an abort does:
    <= 11.x       an exhausted budget refuses further nested lookup calls; every lookup keeps running
    12.0 - 15.1   a forward pass stops at the abort; Type 8 passes always run to the end
    >= 15.2       EVERY pass stops at the abort glyph and no later lookup runs, Type 8 included
The last one broke D33's fail-closed argument (REVEAL stopped mid-result showed `129+871=000`); D50 makes
the sealed, unrevealed glyphs draw a pending block. This test checks that on every version.

Method, per version, style and line of the abort corpus (test_abort_safety.test_lines plus two lines of
the red team's sweep):
    cost          shape once with an unlimited budget: the result must be correct, and the ops used are C;
    attribution   shape copies of the font that keep only the first k lookups of rlig (k = 0..n): their
                  costs c_0 <= ... <= c_n = C split [0, C) into one interval per lookup, so the lookup
                  running at an abort with budget b is the first k with c_k > b;
    budgets       every b in SEAL and REVEAL (where a cut can leave digits), and --samples evenly spaced
                  budgets in every other lookup that charges ops (--full: every b in [0, C));
    outcome       each shaping is decoded from the display map AND independently from the glyph outlines
                  (outline_decoder; the two must agree), then classified per expression as in D37 plus
                  D50's pending forms (test_abort_safety.classify): correct / no_result / partial /
                  pending / WRONG.
Pass: 0 WRONG everywhere; 0 pending on every version before 15.2 (there REVEAL finishes, so it must
uncover or re-hide every block); every lookup that charges ops for a line is hit; decoders agree.

D55 (v2.1): every division line of the corpus (exact decimals with repetends: `22/7=`, `1/7=`, `10/3=`, a
20-digit dividend by 7, ...) is swept a second time with ss02 on (the probe's feature argument): the
remainder form is chosen on the hidden result before SEAL, so an expression must show its remainder
form, nothing, or the remainder form's pending forms (never the decimal, never a mixture).

`=?` (v3 item 2.8, D57: a font whose display map lists `=?` glyphs, the default since v3.0): REVEAL_EQ joins
the dense lookups, the corpus gains test_abort_safety.qmark_lines, and every shaping that is not WRONG also
gets the per-'=' states of test_abort_safety.qmark_states, decoded from the display map AND from the outlines
(they must agree). Fail on any MISLEADING (a plain '=' next to blocks) or FALSE_MARK (`=?` on an '=' the
Oracle does not recognise), and on a clean shaping whose marks differ from the marked Oracle.

--control sweeps the pre-D50 Regular font (tests/fixtures/d50-control) on the versions >= 15.2 and must
find WRONG results there: it shows the sweep detects RT4-B F1.

The JSON report goes to tests/reports/abort-engines.json (abort-engines-control.json for --control).
Exit status 1 if a check fails.
"""

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS_DIR)

from fontTools.ttLib import TTFont  # noqa: E402

import outline_decoder  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
PROBE_PREFIX = "rt4probe-"
PROBE_DIR_ENV = "GLYPHCALC_ABORT_PROBES_DIR"
REPO_DIR = os.path.dirname(constants.PROJECT_DIR)
PROBE_DIRS = (os.path.join(TESTS_DIR, "hb_versions", "build", "abort", "bin"),
              os.path.join(REPO_DIR, "research", "artifacts", "rt4", "build", "bin"))
BUILD_HINT = "run tests/hb_versions/build_abort_probes.sh"
# Truncated fonts and case files (git-ignored, next to the probes).
WORK_DIR = os.path.join(TESTS_DIR, "hb_versions", "build", "abort", "work")
UNLIMITED = 1 << 30
DEFAULT_SAMPLES = 24
DEFAULT_JOBS = 6
EXAMPLES_KEPT = 4
VERSION_LINE_PREFIX = "VERSION\t"
FIELD_SEPARATOR = "\t"
GLYPH_SEPARATOR = "|"
CLUSTER_SEPARATOR = "="
OPS_PREFIX = "!"
LEN_PREFIX = "~"
STATUS_OK = "1"
GLYPH_ID_PREFIX = "gid"
FEATURE_RLIG = constants.FEATURE_TAGS[0]
DENSE_LOOKUPS = (constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL, constants.LOOKUP_REVEAL_EQ)
LOOKUP_BEFORE_PIPELINE = "before-rlig"
CONTROL_DIR = os.path.join(TESTS_DIR, "fixtures", "d50-control")
CONTROL_FONT = os.path.join(CONTROL_DIR, "GlyphCalc-preD50-Regular.ttf")
CONTROL_DISPLAY = os.path.join(CONTROL_DIR, "GlyphCalc-preD50-Regular.display.json")
CONTROL_LABEL = "pre-D50-control"
# rlig of the control font, in order: the pipeline before the v2 syntax (D-CHAIN replaced FETCH_B /
# FETCH_A with PAD_OPERANDS, FETCH_1..FETCH_M and NORMALIZE), so the control keeps its own lookup list.
# v3.4: the control font has v3.3's carry-save grid (with MUL_CARRY), so it names MUL_GRID_LOOKUPS_CSA, not
# the ripple grid's MUL_GRID_LOOKUPS (research/mul-ripple.md).
CONTROL_RLIG_LOOKUPS = (
    constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM, constants.LOOKUP_PAD,
    constants.LOOKUP_COPY_A, "FETCH_B", "FETCH_A") + constants.MUL_GRID_LOOKUPS_CSA + (
    constants.LOOKUP_LOCAL, constants.LOOKUP_RIPPLE, constants.LOOKUP_REMAINDER, constants.LOOKUP_ZEROS,
    constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL, constants.LOOKUP_CLOSURE)
REPORT_NAME = "abort-engines.json"
CONTROL_REPORT_NAME = "abort-engines-control.json"
OUTCOMES = test_abort_safety.OUTCOMES
REMAINDER_FORM_FEATURE = constants.REMAINDER_FORM_FEATURE_TAG


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default=None,
                            help="comma-separated (default: all six; with --control: the versions >= 15.2)")
        parser.add_argument("--styles", default=f"{constants.STYLE_REGULAR},{constants.STYLE_STRICT}")
        parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES,
                            help="budgets per lookup outside SEAL and REVEAL (those get every op)")
        parser.add_argument("--full", action="store_true", help="every budget 0 .. C-1 of every line")
        parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
        parser.add_argument("--control", action="store_true",
                            help="sweep the pre-D50 Regular font: WRONG expected on >= 15.2, none before")
        parser.add_argument("--font", default=None, help="sweep this TTF instead of the shipped styles")
        parser.add_argument("--display", default=None, help="display map of --font")
        parser.add_argument("--boundary", default=constants.BOUNDARY_LOOSE, choices=constants.BOUNDARY_MODES,
                            help="boundary mode of --font")
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def version_tuple(version):
    """Return (major, minor, micro) of a version string.

    Args:
        version: e.g. "15.2.0".
    """
    try:
        return tuple(int(part) for part in version.split(".")[:3])
    except Exception as error:
        raise RuntimeError(f"version_tuple({version!r}) failed: {error}") from error


def find_probe(version):
    """Return the path of the probe binary of one version, or None if it is not built.

    Args:
        version: HarfBuzz version string.
    """
    try:
        directories = ([os.environ[PROBE_DIR_ENV]] if os.environ.get(PROBE_DIR_ENV) else []) + list(PROBE_DIRS)
        for directory in directories:
            path = os.path.join(directory, PROBE_PREFIX + version)
            if os.access(path, os.X_OK):
                return path
        return None
    except Exception as error:
        raise RuntimeError(f"find_probe({version}) failed: {error}") from error


def case_line(text, max_ops):
    """Return one probe case: the ops budget prefix, an unlimited growth cap, then the code points in hex.

    Args:
        text: input line.
        max_ops: max_ops for this shaping.
    """
    try:
        return f"{OPS_PREFIX}{int(max_ops)} {LEN_PREFIX}{UNLIMITED} " + " ".join(f"{ord(character):x}" for character in text)
    except Exception as error:
        raise RuntimeError(f"case_line failed: {error}") from error


def run_probe(probe_path, font_path, cases, features=""):
    """Shape (text, max_ops) cases with one probe process; return [(ok, ops used, names, clusters)].

    Args:
        probe_path: probe binary.
        font_path: TTF to shape with.
        cases: list of (text, max_ops).
        features: comma-separated hb_feature_from_string items for every shaping ("" = defaults).
    """
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=WORK_DIR, delete=False, encoding="utf-8") as handle:
            handle.write("\n".join(case_line(text, max_ops) for text, max_ops in cases) + "\n")
            cases_path = handle.name
        try:
            command = [probe_path, font_path, cases_path] + ([features] if features else [])
            completed = subprocess.run(command, capture_output=True, text=True, check=True)
        finally:
            os.unlink(cases_path)
        results = []
        for line in completed.stdout.splitlines():
            if line.startswith(VERSION_LINE_PREFIX):
                continue
            fields = line.split(FIELD_SEPARATOR, 4)
            names, clusters = [], []
            if len(fields) > 4 and fields[4]:
                for item in fields[4].split(GLYPH_SEPARATOR):
                    name, cluster = item.rsplit(CLUSTER_SEPARATOR, 1)
                    names.append(name)
                    clusters.append(int(cluster))
            results.append((fields[0] == STATUS_OK, int(fields[1]) - int(fields[2]), names, clusters))
        if len(results) != len(cases):
            raise RuntimeError(f"expected {len(cases)} results, got {len(results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"run_probe({os.path.basename(probe_path)}, {len(cases)} cases) failed: {error}") from error


def rlig_lookup_names(control=False, display_path=None):
    """Return the names of the lookups of rlig, in order (every top-level lookup but the display ones).

    Args:
        control: True for the pre-D50 control font, which has the pipeline before the v2 syntax.
        display_path: display map of the font; a tiered-rod prototype build names its own lookup list
            there (testlib.build_options). None: main's list.
    """
    try:
        if control:
            return list(CONTROL_RLIG_LOOKUPS)
        top_level = constants.TOP_LEVEL_LOOKUPS if display_path is None else testlib.build_options(display_path)[0]
        return [name for name in top_level if name not in constants.DISPLAY_LOOKUPS + constants.KDIV_DISPLAY_LOOKUPS]
    except Exception as error:
        raise RuntimeError(f"rlig_lookup_names failed: {error}") from error


def truncated_fonts(font_path, label, control=False, display_path=None):
    """Write copies of the font whose rlig keeps only its first k lookups (k = 0..n); return their paths.

    Args:
        font_path: TTF path.
        label: name of the work subdirectory.
        control: True for the pre-D50 control font (its own lookup list).
        display_path: display map of the font (its lookup list, rlig_lookup_names).
    """
    try:
        names = rlig_lookup_names(control, display_path)
        directory = os.path.join(WORK_DIR, label)
        os.makedirs(directory, exist_ok=True)
        has_id_map = constants.load_glyph_id_names(font_path) is not None
        paths = []
        for lookup_count in range(len(names) + 1):
            font = TTFont(font_path)
            if has_id_map:
                # v3.1 shared post names: the probes must print glyph IDs (testlib.nameless_font_copy).
                testlib.set_post_nameless(font)
            for feature_record in font["GSUB"].table.FeatureList.FeatureRecord:
                if feature_record.FeatureTag == FEATURE_RLIG:
                    if len(feature_record.Feature.LookupListIndex) != len(names):
                        raise RuntimeError(f"rlig has {len(feature_record.Feature.LookupListIndex)} lookups, "
                                           f"expected {len(names)}")
                    feature_record.Feature.LookupListIndex = feature_record.Feature.LookupListIndex[:lookup_count]
                    feature_record.Feature.LookupCount = lookup_count
            path = os.path.join(directory, f"first-{lookup_count:02d}.ttf")
            font.save(path)
            paths.append(path)
        return paths
    except Exception as error:
        raise RuntimeError(f"truncated_fonts({font_path}) failed: {error}") from error


def corpus(max_digits, boundary_mode, tier1_digits=None, qmark=False):
    """Return the sweep lines: test_abort_safety's corpus plus two of the red team's (RT4-B C1) lines, and for a
    `=?` font the qmark lines.

    Args:
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        tier1_digits: W1 of a tiered build (adds the tier-boundary lines), or None.
        qmark: True for a `=?` font (v3 item 2.8, D57: the qmark lines).
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        lines = [line.rstrip() for line in test_abort_safety.test_lines(max_digits, prefix,
                                                                        constants.DEFAULT_ADDSUB_DIGITS, tier1_digits)]
        longest = "9" * max_digits
        power = "1" + "0" * (max_digits - 1)
        lines += [f"{prefix}{longest}\u00d7{longest}= {prefix}{'9' * (constants.DEFAULT_ADDSUB_DIGITS + 1)}+1= "
                  f"{prefix}17/5=",
                  f"{prefix}{power}\u00d7{power}= {prefix}2-3= {prefix}99*99="]
        if qmark:
            lines += [line.rstrip() for line in test_abort_safety.qmark_lines(max_digits, prefix,
                                                                              constants.DEFAULT_ADDSUB_DIGITS)]
        return lines
    except Exception as error:
        raise RuntimeError(f"corpus failed: {error}") from error


def plan_budgets(costs, lookup_names, samples, full):
    """Return [(budget, lookup name)] for one line: dense in SEAL/REVEAL, sampled elsewhere.

    Args:
        costs: [c_0 .. c_n], ops used with the first k lookups of rlig.
        lookup_names: the n lookup names.
        samples: budgets per sampled lookup.
        full: every budget.
    """
    try:
        plan = []
        intervals = [(LOOKUP_BEFORE_PIPELINE, 0, costs[0])]
        intervals += [(lookup_names[index], costs[index], costs[index + 1]) for index in range(len(lookup_names))]
        for name, start, stop in intervals:
            if stop <= start:
                continue
            if full or name in DENSE_LOOKUPS or stop - start <= samples:
                budgets = range(start, stop)
            else:
                step = (stop - 1 - start) / (samples - 1)
                budgets = sorted({start + round(step * index) for index in range(samples)})
            plan.extend((budget, name) for budget in budgets)
        return plan
    except Exception as error:
        raise RuntimeError(f"plan_budgets failed: {error}") from error


def internal_name(glyph_name, id_names=None):
    """Return the build (internal) name of a glyph name printed by the probe.

    Args:
        glyph_name: post-table name, e.g. `uni0020.hs3` from a v3.0 font, `hs3` from an older build, or `gid<N>`
            from a v3.1 font's nameless probe copy.
        id_names: the font's glyph-ID map (constants.load_glyph_id_names), or None for a font with unique names.
    """
    try:
        return constants.resolve_glyph_name(glyph_name, id_names)
    except Exception as error:
        raise RuntimeError(f"internal_name({glyph_name!r}) failed: {error}") from error


class Judge:
    """Decode a shaping twice (display map, outlines) and classify it per expression (D37, D50)."""

    def __init__(self, font_path, display_path, boundary_mode, remainder_form=False):
        """Load the display map, the oracle and the outline decoder of one font.

        Args:
            font_path: TTF path.
            display_path: display map path.
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            remainder_form: True when ss02 is on (D55): judge by the remainder-form oracle.
        """
        try:
            self.max_digits, self.display_map = testlib.load_display_map(display_path)
            self.oracle = testlib.build_oracle_pattern(self.max_digits, boundary_mode)
            if remainder_form:
                self.oracle = test_abort_safety.remainder_form_oracle(self.oracle)
            self.decoder = outline_decoder.OutlineDecoder(font_path)
            self.id_names = constants.load_glyph_id_names(font_path)
            self.name_to_id = {internal_name(name): glyph_id for glyph_id, name in enumerate(self.decoder.glyph_order)}
            self.has_qmark = testlib.has_qmark(self.display_map)
        except Exception as error:
            raise RuntimeError(f"Judge({font_path}) failed: {error}") from error

    def glyph_id(self, name):
        """Return the glyph ID of a probe glyph name ("gid<n>" when the font has no name for it).

        Args:
            name: glyph name printed by the probe.
        """
        try:
            if name in self.name_to_id:
                return self.name_to_id[name]
            if name.startswith(GLYPH_ID_PREFIX):
                return int(name[len(GLYPH_ID_PREFIX):])
            raise KeyError(name)
        except Exception as error:
            raise RuntimeError(f"glyph_id({name!r}) failed: {error}") from error

    def judge_qmark(self, names, clusters, text, outcome):
        """Return (qmark states or None, visible text with `=?` marked, decoders agree) for one shaping of a `=?`
        font (v3 item 2.8); states is None for a WRONG line.

        Args:
            names: shaped glyph names.
            clusters: clusters.
            text: input line.
            outcome: the shaping's outcome from judge().
        """
        try:
            internal_names = [internal_name(name, self.id_names) for name in names]
            by_name = test_abort_safety.visible_text(
                testlib.decode_glyphs(internal_names, clusters, text, self.display_map, mark_qmark=True), False)
            by_outline = self.decoder.decode([self.glyph_id(name) for name in internal_names], clusters, text,
                                             mark_results=False, mark_qmark=True)
            states = (None if outcome == test_abort_safety.OUTCOME_WRONG
                      else test_abort_safety.qmark_states(by_name, text, self.oracle))
            return states, by_name, by_name == by_outline
        except Exception as error:
            raise RuntimeError(f"Judge.judge_qmark failed: {error}") from error

    def judge(self, names, clusters, text):
        """Return (outcome, visible text, decoders agree) for one shaping.

        Args:
            names: shaped glyph names.
            clusters: clusters.
            text: input line.
        """
        try:
            # Shipped fonts name their internal glyphs `uniXXXX.<internal>` (RT4-C C-1); the display map
            # is keyed by the internal names.
            internal_names = [internal_name(name, self.id_names) for name in names]
            by_name = test_abort_safety.visible_text(
                testlib.decode_glyphs(internal_names, clusters, text, self.display_map), False)
            by_outline = self.decoder.decode([self.glyph_id(name) for name in internal_names], clusters, text,
                                             mark_results=False)
            return test_abort_safety.classify(by_name, text, self.oracle), by_name, by_name == by_outline
        except Exception as error:
            raise RuntimeError(f"Judge.judge failed: {error}") from error


def sweep_font(task):
    """Sweep every corpus line of one font on one engine version; return a summary dict.

    Args:
        task: dict with version, probe, label, font, display, boundary, samples, full, prefix_fonts
            (the truncated copies of the font, k = 0..n lookups of rlig) and control.
    """
    try:
        features = task.get("features", "")
        judge = Judge(task["font"], task["display"], task["boundary"], remainder_form=bool(features))
        display_path = None if task["control"] else task["display"]
        tier1_digits = None if display_path is None else testlib.build_options(display_path)[1]
        lines = corpus(judge.max_digits, task["boundary"], tier1_digits, judge.has_qmark)
        if features:
            lines = [text for text in lines if test_harfbuzz.is_division_line(text)]
        lookup_names = rlig_lookup_names(task["control"], display_path)
        fonts = task["prefix_fonts"]
        per_prefix = [run_probe(task["probe"], path, [(text, UNLIMITED) for text in lines], features) for path in fonts]
        probe_font = task.get("probe_font", task["font"])
        label = task["label"] + (f" {features}" if features else "")
        summary = {"version": task["version"], "font": label, "lines": [], "totals": dict.fromkeys(OUTCOMES, 0),
                   "lookup_hits": {}, "problems": []}
        if judge.has_qmark:
            summary.update({"qmark_states": dict.fromkeys(test_abort_safety.QMARK_STATES, 0),
                            "qmark_gaps_by_lookup": {}, "qmark_states_by_lookup": {}, "qmark_examples": []})
        for line_index, text in enumerate(lines):
            costs = [per_prefix[count][line_index][1] for count in range(len(fonts))]
            full_ok, cost, full_names, full_clusters = per_prefix[-1][line_index]
            clean_outcome, clean_seen, _agree = judge.judge(full_names, full_clusters, text)
            if not full_ok or clean_outcome != test_abort_safety.OUTCOME_CORRECT:
                summary["problems"].append(f"{text[:40]!r}: unlimited shaping {clean_outcome} {clean_seen[:80]!r}")
            if judge.has_qmark:
                _states, clean_marked, clean_agree = judge.judge_qmark(full_names, full_clusters, text, clean_outcome)
                if clean_marked != judge.oracle.render(text, mark_qmark=True) or not clean_agree:
                    summary["problems"].append(f"{text[:40]!r}: unlimited shaping `=?` marks differ from the marked "
                                               f"oracle or between decoders {clean_marked[:80]!r}")
            if any(later < earlier for earlier, later in zip(costs, costs[1:])):
                summary["problems"].append(f"{text[:40]!r}: prefix costs not monotone {costs}")
            plan = plan_budgets(costs, lookup_names, task["samples"], task["full"])
            shaped = run_probe(task["probe"], probe_font, [(text, budget) for budget, _name in plan], features)
            counts = dict.fromkeys(OUTCOMES, 0)
            hits, examples, mismatches = {}, [], []
            for (budget, name), (_ok, _used, names, clusters) in zip(plan, shaped):
                outcome, seen, agree = judge.judge(names, clusters, text)
                counts[outcome] += 1
                hits[name] = hits.get(name, 0) + 1
                if outcome in (test_abort_safety.OUTCOME_WRONG, test_abort_safety.OUTCOME_PENDING) \
                        and len(examples) < EXAMPLES_KEPT:
                    examples.append({"budget": budget, "lookup": name, "outcome": outcome, "seen": seen[:160]})
                if not agree and len(mismatches) < EXAMPLES_KEPT:
                    mismatches.append({"budget": budget, "lookup": name, "seen": seen[:160]})
                if judge.has_qmark:
                    states, marked_seen, marked_agree = judge.judge_qmark(names, clusters, text, outcome)
                    if not marked_agree and len(mismatches) < EXAMPLES_KEPT:
                        mismatches.append({"budget": budget, "lookup": name, "seen": marked_seen[:160], "qmark": True})
                    if states is not None:
                        test_abort_safety.add_states_by_lookup(summary["qmark_states_by_lookup"], name, states)
                        for state, count in states.items():
                            summary["qmark_states"][state] += count
                        gaps = sum(states[state] for state in test_abort_safety.QMARK_GAPS)
                        if gaps:
                            summary["qmark_gaps_by_lookup"][name] = summary["qmark_gaps_by_lookup"].get(name, 0) + gaps
                        failures = sum(states[state] for state in test_abort_safety.QMARK_FAILURES)
                        if failures:
                            summary["problems"].append(f"{text[:40]!r}: `=?` failure at budget {budget} in {name}: "
                                                       f"{states} {marked_seen[:120]!r}")
                        if (failures or states[test_abort_safety.QMARK_RESULT_MARKED]) \
                                and len(summary["qmark_examples"]) < EXAMPLES_KEPT:
                            summary["qmark_examples"].append({"budget": budget, "lookup": name, "states": states,
                                                              "seen": marked_seen[:160]})
            charging = [lookup_names[index] for index in range(len(lookup_names)) if costs[index + 1] > costs[index]]
            missing = [name for name in charging if not hits.get(name)]
            for outcome, count in counts.items():
                summary["totals"][outcome] += count
            for name, count in hits.items():
                summary["lookup_hits"][name] = summary["lookup_hits"].get(name, 0) + count
            if counts[test_abort_safety.OUTCOME_WRONG]:
                summary["problems"].append(f"{text[:40]!r}: {counts[test_abort_safety.OUTCOME_WRONG]} WRONG")
            if counts[test_abort_safety.OUTCOME_PENDING] and version_tuple(task["version"]) < constants.HARFBUZZ_ABORT_STOPS_TYPE8:
                summary["problems"].append(f"{text[:40]!r}: {counts[test_abort_safety.OUTCOME_PENDING]} pending "
                                           f"blocks left on {task['version']} (< 15.2: REVEAL must clear them)")
            if mismatches:
                summary["problems"].append(f"{text[:40]!r}: outline and display decoders disagree ({mismatches[0]})")
            if missing:
                summary["problems"].append(f"{text[:40]!r}: lookups that charge ops but were not hit: {missing}")
            summary["lines"].append({"text": text[:120], "cost": cost, "prefix_costs": costs, "shapes": len(plan),
                                     "counts": counts, "lookup_hits": hits, "examples": examples})
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_font({task['label']}, {task['version']}) failed: {error}") from error


def make_tasks(arguments):
    """Return (tasks, skipped versions) for the requested versions and fonts.

    Args:
        arguments: parsed arguments.
    """
    try:
        tasks, skipped = [], []
        if arguments.control:
            fonts = [(CONTROL_LABEL, CONTROL_FONT, CONTROL_DISPLAY, constants.BOUNDARY_LOOSE)]
        elif arguments.font:
            label = os.path.splitext(os.path.basename(arguments.font))[0]
            fonts = [(label, arguments.font, arguments.display, arguments.boundary)]
        else:
            fonts = []
            for style in arguments.styles.split(","):
                paths = constants.font_paths(style)
                fonts.append((style, paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style]))
        prefix_fonts = {label: truncated_fonts(font_path, label, arguments.control,
                                               None if arguments.control else display_path)
                        for label, font_path, display_path, _boundary in fonts}
        probe_fonts = {label: testlib.nameless_font_copy(font_path, os.path.join(WORK_DIR, label, "probe-full.ttf"))[0]
                       for label, font_path, _display_path, _boundary in fonts}
        versions = arguments.versions.split(",") if arguments.versions else list(VERSIONS)
        for version in versions:
            if arguments.control and not arguments.versions \
                    and version_tuple(version) < constants.HARFBUZZ_ABORT_STOPS_TYPE8:
                continue
            probe = find_probe(version)
            if probe is None:
                skipped.append(version)
                continue
            for label, font_path, display_path, boundary in fonts:
                # D55: the shipped fonts are swept again with ss02 on (division lines only).
                for features in ("",) if arguments.control else ("", REMAINDER_FORM_FEATURE):
                    tasks.append({"version": version, "probe": probe, "label": label, "font": font_path,
                                  "display": display_path, "boundary": boundary, "samples": arguments.samples,
                                  "full": arguments.full, "prefix_fonts": prefix_fonts[label],
                                  "probe_font": probe_fonts[label],
                                  "control": arguments.control, "features": features})
        return tasks, skipped
    except Exception as error:
        raise RuntimeError(f"make_tasks failed: {error}") from error


def main(argv=None):
    """Run the sweep on every built engine version and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(WORK_DIR, exist_ok=True)
        tasks, skipped = make_tasks(arguments)
        for version in skipped:
            print(f"!!!!!! SKIPPED HarfBuzz {version}: no {PROBE_PREFIX}{version} ({BUILD_HINT}) !!!!!!")
        if not tasks:
            print(f"!!!!!! SKIPPED: no abort probe built ({BUILD_HINT}) !!!!!!")
            return 0
        with concurrent.futures.ProcessPoolExecutor(max_workers=max(1, arguments.jobs)) as pool:
            summaries = list(pool.map(sweep_font, tasks))
        failed = False
        for summary in summaries:
            totals = summary["totals"]
            print(f"[{summary['version']:>6} {summary['font']:>15}] {sum(totals.values()):6d} budget-cut shapings: "
                  + " ".join(f"{outcome} {totals[outcome]}" for outcome in OUTCOMES))
            if arguments.control:
                continue
            if "qmark_states" in summary:
                print(f"      `=?` states {summary['qmark_states']}; gaps by lookup {summary['qmark_gaps_by_lookup']}")
            for problem in summary["problems"][:6]:
                print(f"      PROBLEM {problem}")
            failed = failed or bool(summary["problems"])
        if arguments.control:
            # The pre-D50 font is fail-closed where Type 8 passes finish (< 15.2) and unsafe from 15.2 on.
            late = [summary for summary in summaries
                    if version_tuple(summary["version"]) >= constants.HARFBUZZ_ABORT_STOPS_TYPE8]
            early = [summary for summary in summaries if summary not in late]
            wrong = sum(summary["totals"][test_abort_safety.OUTCOME_WRONG] for summary in late)
            early_wrong = sum(summary["totals"][test_abort_safety.OUTCOME_WRONG] for summary in early)
            verdict = "detected" if wrong and not early_wrong else "NOT AS EXPECTED"
            print(f"ABORT ENGINES CONTROL: pre-D50 font shows {wrong} WRONG shapings on HarfBuzz >= 15.2 "
                  f"({len(late)} sweeps) and {early_wrong} before 15.2 ({len(early)} sweeps) => {verdict}")
            failed = not wrong or bool(early_wrong)
        else:
            wrong = sum(summary["totals"][test_abort_safety.OUTCOME_WRONG] for summary in summaries)
            pending = {summary["version"]: summary["totals"][test_abort_safety.OUTCOME_PENDING] for summary in summaries}
            print(f"ABORT ENGINES: {len(summaries)} version x font sweeps, WRONG {wrong}, pending per version {pending}"
                  f"{', SKIPPED ' + ','.join(skipped) if skipped else ''} => {'FAIL' if failed else 'PASS'}")
        report_path = arguments.report or os.path.join(constants.REPORTS_DIR,
                                                       CONTROL_REPORT_NAME if arguments.control else REPORT_NAME)
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump({"skipped_versions": skipped, "samples_per_lookup": arguments.samples, "full": arguments.full,
                       "control": arguments.control, "sweeps": summaries}, report_file, indent=1, ensure_ascii=False)
        print(f"report -> {report_path}")
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"test_abort_engines main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
