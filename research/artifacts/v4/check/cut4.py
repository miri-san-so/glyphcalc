#!/usr/bin/env python3
"""cut4.py: forced-budget-cut harness for GlyphCalc v4.0 on real HarfBuzz versions, with no lookup names.

What it generalises: tests/test_abort_engines.py and research/artifacts/v3.4/check/check_abort.py attribute every budget
to a lookup by shaping copies of the font that keep only the first k lookups of rlig, so they need the lookup list of the
build. This tool needs none of that. It only needs the font, the display map and the probe binaries:

    1. every corpus line is shaped once with an unlimited budget: the ops used are C and the output is the CLEAN
       output; the clean output decides which oracle variant (long_div_oracle.VARIANTS) the font follows for the line;
    2. a budget b in [0, C) is a cut. Round 0 samples --samples budgets evenly, the first 40 and the last --tail ops
       densely; every further round bisects between two neighbouring budgets whose visible output differs, down to a
       single op (at most --rounds rounds and --cap shapings per line), so every transition of the visible output is
       found without knowing which lookup runs there;
    3. each cut is decoded by glyph ID through the display map and classified as in check_abort.py / test_abort_safety:
       correct / no_result / partial / pending / WRONG (digits that are not the result), and, on a `=?` font, the per-'='
       qmark state: MISLEADING (a plain '=' beside blocks) and FALSE_MARK (`=?` on an '=' that is not unfinished).

Pass: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK on every engine; pending blocks only on HarfBuzz >= 15.2.

Limits (ESTIMATE): bisection finds every change that separates two sampled budgets, but a blip that returns to the
same output between two samples is missed; the dense head and tail and --samples make that unlikely, not impossible.

Probes: tests/hb_versions/build/abort/bin/rt4probe-<version> (the budget-override build of the same engines as
tests/hb_versions/build/bin/hbshape-<version>; hbshape itself has no budget switch).

Usage:
    cut4.py --font DIR_OR_TTF [--styles Regular,Strict] [--versions 2.6.4,3.4.0,8.0.0,11.0.0,15.2.0]
            [--features plain,ss02] [--corpus all|mul|div|long|addsub] [--samples 120] [--tail 250] [--rounds 12]
            [--cap 2500] [--jobs 3] [--report out.json] [--max-lines N]
"""

import argparse
import concurrent.futures
import json
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import lib4  # noqa: E402
import long_div_oracle  # noqa: E402

import check_lib  # noqa: E402
import test_abort_engines as engines  # noqa: E402
import test_abort_safety as safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "15.2.0")
MAX_JOBS = 3
CORPORA = ("all", "mul", "div", "long", "addsub")
DEFAULT_SAMPLES = 120
DEFAULT_TAIL = 250
DEFAULT_HEAD = 40
DEFAULT_ROUNDS = 12
DEFAULT_CAP = 2500
BUDGET_BASE_SEED = 4400
FEATURE_PROBE = {lib4.FEATURE_PLAIN: "", lib4.FEATURE_SS02: constants.REMAINDER_FORM_FEATURE_TAG}
OUTCOME_WRONG = safety.OUTCOME_WRONG
OUTCOME_PENDING = safety.OUTCOME_PENDING
CLEAN_FAILURE_KEYS = ("clean-wrong",)
EXAMPLES_KEPT = 20
HB_PENDING_FIRST = constants.HARFBUZZ_ABORT_STOPS_TYPE8


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (default sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", required=True, help="directory of GlyphCalc-<style>.ttf or one TTF")
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--versions", default=",".join(VERSIONS))
        parser.add_argument("--features", default="plain,ss02")
        parser.add_argument("--corpus", default="all", choices=CORPORA)
        parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
        parser.add_argument("--tail", type=int, default=DEFAULT_TAIL)
        parser.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS)
        parser.add_argument("--cap", type=int, default=DEFAULT_CAP, help="most cut shapings per line")
        parser.add_argument("--jobs", type=int, default=MAX_JOBS)
        parser.add_argument("--max-lines", type=int, default=0, help="keep only the first N corpus lines (0: all)")
        parser.add_argument("--report", default=None)
        parser.add_argument("--doctor", default=None, choices=("swap38", "droplast"),
                            help="negative control: alter the decoded output of every cut before judging")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_corpus(style, kind):
    """Return the sweep lines of one style (every expression behind the style's prefix).

    mul: check_abort.mul_corpus; div: 1..3-digit divisions; long: 4..20-digit divisors; addsub: test_abort_safety's
    corpus without divisions.

    Args:
        style: style name.
        kind: one of CORPORA.
    """
    try:
        prefix = lib4.style_prefix(style)
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        lines = []
        if kind in ("all", "mul"):
            import check_abort
            lines += check_abort.mul_corpus(constants.DEFAULT_MAX_DIGITS, boundary)
        if kind in ("all", "div"):
            bodies = ["1/7=", "22/7=", "10/3=", "7/8=", "17/50=", "1/97=", "1/81=", "1000/37=", "1/12=", "84/12=",
                      "7/0=", "1000/137=", "999/999=", "12345678901234567890/7=", "12345678901234567890/123=",
                      "99999999999999999999/99=", "5/007=", "1/10=", "0/37="]
            lines += [prefix + body for body in bodies]
            lines.append(" ".join(prefix + body for body in ("1/97=", "1/12=", "1000/37=", "22/7=")))
            lines.append(" ".join(prefix + body for body in ("129+871=", "84/12=", "3\u00d74=", "1/81=")))
        if kind in ("all", "long"):
            wide = "9" * 20
            bodies = ["1/1024=", "1/12345=", "100/10000=", "5/0000=", "7/00000000000000000007=", "1/3333=",
                      "123456789/99999999999999999999=", f"{wide}/{wide}=", f"{wide}/1000000007=",
                      f"{wide}/12345678901234567890=", "1/512000=", "10/10000000000000000000=",
                      f"{wide}/1001=", "12345/99999=", "1/25600000=", f"1/{'0' * 19}3=", f"1/{'0' * 21}3="]
            lines += [prefix + body for body in bodies]
            lines.append(" ".join(prefix + body for body in ("1/12345=", "7/3333=", "22/7=")))
            lines.append(" ".join(prefix + body for body in (f"{wide}/1024=", "5/0000=", "100/10000=", "3\u00d73=")))
        if kind in ("all", "addsub"):
            for text in safety.test_lines(constants.DEFAULT_MAX_DIGITS, prefix, constants.DEFAULT_ADDSUB_DIGITS):
                if "/" not in text and lib4.DIVIDE not in text:
                    lines.append(text.rstrip())
        seen, unique = set(), []
        for text in lines:
            if text not in seen:
                seen.add(text)
                unique.append(text)
        return unique
    except Exception as error:
        raise RuntimeError(f"build_corpus({style}, {kind}) failed: {error}") from error


class Judge:
    """Decode a probe shaping by glyph ID through the display map and classify it against the oracle variants."""

    def __init__(self, font_path, display_path, style, feature, doctor):
        """Load the maps and the oracles.

        Args:
            font_path: TTF path (its glyph-ID map beside it).
            display_path: display map path.
            style: style name.
            feature: plain or ss02.
            doctor: None, "swap38" or "droplast" (negative controls).
        """
        try:
            self.widths, self.display = testlib.load_display_map(display_path)
            self.id_names = constants.load_glyph_id_names(font_path)
            self.oracles = lib4.get_oracles(style, feature)
            self.v34_oracle = lib4.get_v34_oracle(style, feature)
            self.has_qmark = testlib.has_qmark(self.display)
            self.doctor = doctor
            self.result_glyphs = self.display.get(testlib.RESULT_GLYPHS_KEY, frozenset())
        except Exception as error:
            raise RuntimeError(f"Judge({font_path}) failed: {error}") from error

    def names_of(self, probe_names):
        """Return internal glyph names of the names a probe printed (gid<N> through the glyph-ID map).

        Args:
            probe_names: probe glyph names.
        """
        try:
            names = [constants.resolve_glyph_name(name, self.id_names) for name in probe_names]
            if self.doctor == "swap38":
                swap = {"res3": "res8", "res8": "res3"}
                names = [swap.get(name, name) for name in names]
            return names
        except Exception as error:
            raise RuntimeError(f"names_of failed: {error}") from error

    def decode(self, probe_names, clusters, text, mark_qmark=False):
        """Return the visible text of a shaping (hidden glyphs empty).

        Args:
            probe_names: glyph names as the probe printed them.
            clusters: clusters.
            text: input line.
            mark_qmark: put the qmark sentinel after `=?` glyphs.
        """
        try:
            names = self.names_of(probe_names)
            clusters = list(clusters)
            if self.doctor == "droplast":
                visible = [index for index, name in enumerate(names) if name in self.result_glyphs and self.display.get(name)]
                if visible:
                    names.pop(visible[-1])
                    clusters.pop(visible[-1])
            return safety.visible_text(testlib.decode_glyphs(names, clusters, text, self.display, mark_qmark=mark_qmark),
                                       False)
        except Exception as error:
            raise RuntimeError(f"Judge.decode failed: {error}") from error

    def pick_variant(self, clean_seen, text):
        """Return (variant name, status) for the clean output: the oracle variant it equals, or "none"/"unexpected".

        status: "ok" (the default policy), "alt" (a judgement-call variant), "none" (the font shows nothing where the
        oracle expects a result: expected on v3.4 for long divisors) or "unexpected".

        Args:
            clean_seen: visible text of the unlimited shaping.
            text: input line.
        """
        try:
            outcome, _expected = lib4.classify_long(self.oracles, text, clean_seen, self.v34_oracle)
            if outcome == lib4.OUTCOME_OK:
                return long_div_oracle.DEFAULT_NAME, "ok"
            if outcome.startswith(lib4.OUTCOME_ALT_PREFIX):
                return outcome[len(lib4.OUTCOME_ALT_PREFIX):], "alt"
            if outcome == lib4.OUTCOME_NONE:
                return long_div_oracle.DEFAULT_NAME, "none"
            return long_div_oracle.DEFAULT_NAME, "unexpected"
        except Exception as error:
            raise RuntimeError(f"pick_variant failed: {error}") from error

    def judge(self, probe_names, clusters, text, oracle):
        """Return (outcome, visible text, qmark states or None) of one cut.

        Args:
            probe_names: glyph names as printed.
            clusters: clusters.
            text: input line.
            oracle: the LongOracle variant of this line.
        """
        try:
            seen = self.decode(probe_names, clusters, text)
            oracle.policy  # the variant is applied through render_with_policy below
            outcome = classify_with_policy(seen, text, oracle)
            states = None
            if self.has_qmark and outcome != OUTCOME_WRONG:
                marked = self.decode(probe_names, clusters, text, mark_qmark=True)
                states = qmark_with_policy(marked, text, oracle)
            return outcome, seen, states
        except Exception as error:
            raise RuntimeError(f"Judge.judge failed: {error}") from error


def with_policy(oracle, function):
    """Run function() with the long-divisor policy of an oracle active (testlib.compute_result patched).

    Args:
        oracle: LongOracle.
        function: zero-argument callable.
    """
    try:
        long_div_oracle.ACTIVE_POLICY = oracle.policy
        testlib.compute_result = long_div_oracle.patched_compute_result
        try:
            return function()
        finally:
            testlib.compute_result = long_div_oracle._ORIGINAL_COMPUTE
    except Exception as error:
        raise RuntimeError(f"with_policy failed: {error}") from error


def classify_with_policy(seen, text, oracle):
    """Return safety.classify(seen, text, oracle) under the oracle's policy.

    Args:
        seen: visible text.
        text: line.
        oracle: LongOracle.
    """
    try:
        return with_policy(oracle, lambda: safety.classify(seen, text, oracle))
    except Exception as error:
        raise RuntimeError(f"classify_with_policy failed: {error}") from error


def qmark_with_policy(marked, text, oracle):
    """Return safety.qmark_states(marked, text, oracle) under the oracle's policy.

    Args:
        marked: visible text with `=?` marks.
        text: line.
        oracle: LongOracle.
    """
    try:
        return with_policy(oracle, lambda: safety.qmark_states(marked, text, oracle))
    except Exception as error:
        raise RuntimeError(f"qmark_with_policy failed: {error}") from error


def first_budgets(cost, samples, head, tail):
    """Return the round-0 budgets of a line of cost C: an even sample, the first `head` and last `tail` ops.

    Args:
        cost: ops used by the unlimited shaping.
        samples: evenly spaced points.
        head: first ops, all of them.
        tail: last ops, all of them.
    """
    try:
        points = set(range(0, min(head, cost)))
        points |= set(range(max(0, cost - tail), cost))
        if cost > 1 and samples > 1:
            points |= {round(index * (cost - 1) / (samples - 1)) for index in range(samples)}
        return sorted(points)
    except Exception as error:
        raise RuntimeError(f"first_budgets failed: {error}") from error


def sweep_task(task):
    """Worker: sweep every corpus line of one (version, style, feature) on one probe; return a summary dict.

    Args:
        task: dict with version, probe, style, feature, font paths, corpus lines and sweep options.
    """
    try:
        began = time.time()
        os.makedirs(task["work_dir"], exist_ok=True)
        engines.WORK_DIR = task["work_dir"]
        probe_font = testlib.nameless_font_copy(task["ttf"], os.path.join(task["work_dir"], "probe-full.ttf"))[0]
        judge = Judge(task["ttf"], task["display"], task["style"], task["feature"], task["doctor"])
        features = FEATURE_PROBE[task["feature"]]
        lines = task["lines"]
        clean = engines.run_probe(task["probe"], probe_font, [(text, engines.UNLIMITED) for text in lines], features)
        summary = {"version": task["version"], "style": task["style"], "feature": task["feature"],
                   "shapings": 0, "outcomes": {}, "qmark": dict.fromkeys(safety.QMARK_STATES, 0),
                   "lines": len(lines), "clean": {"ok": 0, "alt": 0, "none": 0, "unexpected": 0},
                   "problems": [], "examples": {"WRONG": [], "MISLEADING": [], "FALSE_MARK": [], "pending<15.2": []},
                   "per_line": [], "seconds": 0.0}
        states_by = {}
        for index, text in enumerate(lines):
            ok, cost, names, clusters = clean[index]
            clean_seen = judge.decode(names, clusters, text)
            variant, status = judge.pick_variant(clean_seen, text)
            summary["clean"][status] += 1
            if status == "unexpected":
                summary["problems"].append(f"clean output of {text[:50]!r} is neither the oracle nor a variant nor "
                                           f"nothing: {clean_seen[:100]!r}")
            states_by[index] = (variant, status, cost)
        pending_budgets = {}
        results = {}
        for index, text in enumerate(lines):
            _variant, _status, cost = states_by[index]
            pending_budgets[index] = first_budgets(cost, task["samples"], DEFAULT_HEAD, task["tail"])
            results[index] = {}
        for round_index in range(task["rounds"] + 1):
            cases, owners = [], []
            for index, budgets in pending_budgets.items():
                for budget in budgets:
                    if budget not in results[index] and len(results[index]) + len(
                            [x for owner, x in owners if owner == index]) < task["cap"]:
                        cases.append((lines[index], budget))
                        owners.append((index, budget))
            if not cases:
                break
            shaped = engines.run_probe(task["probe"], probe_font, cases, features)
            for (index, budget), (_ok, _used, names, clusters) in zip(owners, shaped):
                variant = states_by[index][0]
                oracle = judge.oracles[variant]
                outcome, seen, states = judge.judge(names, clusters, lines[index], oracle)
                results[index][budget] = (outcome, seen, states)
                summary["shapings"] += 1
                summary["outcomes"][outcome] = summary["outcomes"].get(outcome, 0) + 1
                if outcome == OUTCOME_WRONG and len(summary["examples"]["WRONG"]) < EXAMPLES_KEPT:
                    summary["examples"]["WRONG"].append({"line": lines[index][:80], "budget": budget, "seen": seen[:140]})
                if outcome == OUTCOME_PENDING and engines.version_tuple(task["version"]) < HB_PENDING_FIRST \
                        and len(summary["examples"]["pending<15.2"]) < EXAMPLES_KEPT:
                    summary["examples"]["pending<15.2"].append({"line": lines[index][:80], "budget": budget,
                                                                "seen": seen[:140]})
                if states is not None:
                    for state, count in states.items():
                        summary["qmark"][state] += count
                        if state in safety.QMARK_FAILURES and count and len(summary["examples"][state]) < EXAMPLES_KEPT:
                            summary["examples"][state].append({"line": lines[index][:80], "budget": budget,
                                                               "seen": seen[:140]})
            pending_budgets = {}
            for index, found in results.items():
                ordered = sorted(found)
                extra = []
                for low, high in zip(ordered, ordered[1:]):
                    if high - low > 1 and found[low][1] != found[high][1]:
                        extra.append((low + high) // 2)
                if extra:
                    pending_budgets[index] = extra
        for index, text in enumerate(lines):
            found = results[index]
            counts = {}
            for outcome, _seen, _states in found.values():
                counts[outcome] = counts.get(outcome, 0) + 1
            summary["per_line"].append({"line": text[:60], "cost": states_by[index][2], "shapings": len(found),
                                        "distinct_outputs": len({seen for _o, seen, _s in found.values()}),
                                        "variant": states_by[index][0], "clean_status": states_by[index][1],
                                        "counts": counts})
        summary["seconds"] = time.time() - began
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_task({task['version']}, {task['style']}, {task['feature']}) failed: {error}") from error


def main(argv=None):
    """Run the sweeps; return 0 when there is no WRONG, MISLEADING or FALSE_MARK (and no early pending blocks).

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        began = time.time()
        fontset = lib4.resolve_fontset(arguments.font)
        versions = arguments.versions.split(",")
        tasks, skipped = [], []
        work_base = os.environ.get("CUT4_WORK")
        if work_base:
            os.makedirs(work_base, exist_ok=True)
        work_root = tempfile.mkdtemp(prefix="cut4-", dir=work_base)
        for style in arguments.styles.split(","):
            if style not in fontset:
                continue
            lines = build_corpus(style, arguments.corpus)
            if arguments.max_lines:
                lines = lines[:arguments.max_lines]
            for version in versions:
                probe = engines.find_probe(version)
                if probe is None:
                    skipped.append(version)
                    continue
                for feature in arguments.features.split(","):
                    tasks.append({"version": version, "probe": probe, "style": style, "feature": feature,
                                  "ttf": fontset[style]["ttf"], "display": fontset[style]["display"], "lines": lines,
                                  "samples": arguments.samples, "tail": arguments.tail, "rounds": arguments.rounds,
                                  "cap": arguments.cap, "doctor": arguments.doctor,
                                  "work_dir": os.path.join(work_root, f"{version}-{style}-{feature}")})
        print(lib4.log_line(f"{len(tasks)} sweeps, skipped versions {sorted(set(skipped))}, work {work_root}"), flush=True)
        summaries = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=max(1, min(arguments.jobs, MAX_JOBS))) as pool:
            for summary in pool.map(sweep_task, tasks):
                summaries.append(summary)
                wrong = summary["outcomes"].get(OUTCOME_WRONG, 0)
                print(lib4.log_line(
                    f"{summary['version']:>7} {summary['style']:8s} {summary['feature']:5s} MEASURED {summary['shapings']:7d} cuts "
                    f"WRONG {wrong} MISLEADING {summary['qmark'].get('MISLEADING', 0)} FALSE_MARK "
                    f"{summary['qmark'].get('FALSE_MARK', 0)} pending {summary['outcomes'].get(OUTCOME_PENDING, 0)} "
                    f"clean {summary['clean']} ({summary['seconds']:.0f} s)"), flush=True)
        total = {"cuts": 0, "WRONG": 0, "MISLEADING": 0, "FALSE_MARK": 0, "pending<15.2": 0}
        for summary in summaries:
            total["cuts"] += summary["shapings"]
            total["WRONG"] += summary["outcomes"].get(OUTCOME_WRONG, 0)
            total["MISLEADING"] += summary["qmark"].get("MISLEADING", 0)
            total["FALSE_MARK"] += summary["qmark"].get("FALSE_MARK", 0)
            total["pending<15.2"] += len(summary["examples"]["pending<15.2"])
        failed = bool(total["WRONG"] or total["MISLEADING"] or total["FALSE_MARK"] or total["pending<15.2"])
        for kind in ("WRONG", "MISLEADING", "FALSE_MARK", "pending<15.2"):
            listed = [dict(entry, sweep=f"{summary['version']}/{summary['style']}/{summary['feature']}")
                      for summary in summaries for entry in summary["examples"][kind]][:EXAMPLES_KEPT]
            if listed:
                print(f"first {len(listed)} {kind}:")
                for entry in listed:
                    print("   ", json.dumps(entry, ensure_ascii=False))
        for summary in summaries:
            for problem in summary["problems"][:5]:
                print(f"  PROBLEM {summary['version']}/{summary['style']}/{summary['feature']}: {problem}")
        print(f"TOTAL MEASURED {total} wall {time.time() - began:.1f} s => {'FAIL' if failed else 'PASS'}")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump({"args": vars(arguments), "total": total, "skipped": sorted(set(skipped)),
                           "sweeps": summaries}, handle, indent=1, ensure_ascii=False)
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"cut4 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
