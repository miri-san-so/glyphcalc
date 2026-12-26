#!/usr/bin/env python3
"""check4.py: independent checker of GlyphCalc v4.0 against v3.4 (--old) and against the long-division oracle.

Modes (--mode, repeatable or comma-separated; default all):
    mul-equal   every A x B for A, B in 0..999 (x and *), random 1..20 x 1..20 digit lines, packed lines, chains,
                decimals and the guards (check_lib.special_groups). new must equal old.
    div-equal   every A / B for A, B in 0..999 (and a sample with the division sign), 20-digit dividends over 1..3 digit
                divisors, packed and prose lines. new must equal old, plain and ss02.
    div-long    random and edge divisors of 4..20 digits (and 21..25 for the limit). new must equal the oracle
                (long_div_oracle.py; judgement calls are reported as `alt:<variant>`, never as wrong); old must show
                nothing (sanity).
    regression  every other operator line of the v3.4 harness's classes (+ - chains, decimals, signs, guards, prose,
                the abort corpus, the `=?` lines). new must equal old.

"equal" = the visible signature (outline hash, advance and cluster of every glyph that draws or advances) is identical.
"wrong" = the visible text is not what the oracle (v3.4's input policy plus the long-divisor rule) says. Both fonts are
decoded by glyph ID through their display maps.

Usage:
    check4.py --old DIR_OR_TTF --new DIR_OR_TTF [--mode ...] [--styles Regular,Strict] [--jobs 3] [--a-step 1]
              [--random-lines 20000] [--report out.json] [--doctor swap38|dropcut|droplast|dupdigit]
              [--fake exact|round|dropcut|nothing|alt:<variant>]   (div-long oracle self-test, no new font needed)

At most 3 worker processes. Labels in output: MEASURED (run now); estimates are marked ESTIMATE.
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import lib4  # noqa: E402
import long_div_oracle  # noqa: E402
from lib4 import FEATURE_PLAIN, FEATURE_SS01, FEATURE_SS02  # noqa: E402

import check_lib  # noqa: E402
from testlib import constants  # noqa: E402
import testlib  # noqa: E402

MODES = ("mul-equal", "div-equal", "div-long", "regression")
MAX_JOBS = 3
EXHAUSTIVE_SHARDS = 20
RANDOM_CHUNK = 1000
DIVIDE_SIGN_STEP = 37
SHARDS_KEY = "shard"
KIND_EXHAUSTIVE_MUL = "exhaustive-mul"
KIND_EXHAUSTIVE_DIV = "exhaustive-div"
KIND_LINES = "lines"
KIND_LONG = "long"


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (default sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--old", required=True, help="v3.4 fonts: a directory of GlyphCalc-<style>.ttf or one TTF")
        parser.add_argument("--new", required=True, help="v4 fonts (same layout); may equal --old for a self-test")
        parser.add_argument("--mode", default="all", help="comma-separated modes or 'all'")
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--jobs", type=int, default=MAX_JOBS)
        parser.add_argument("--a-step", type=int, default=1, help="exhaustive A runs over range(0, 1000, a-step)")
        parser.add_argument("--random-lines", type=int, default=20000, help="random lines per kind and style")
        parser.add_argument("--report", default=None)
        parser.add_argument("--doctor", default=None, choices=lib4.DOCTORS, help="negative control: alter new's output")
        parser.add_argument("--fake", default=None, help="div-long self-test: fabricate new's output from the oracle")
        parser.add_argument("--expect-none", action="store_true",
                            help="div-long self-test on v3.4: pass when the new (= old) font shows nothing on every line")
        parser.add_argument("--no-outlines", action="store_true", help="div-long: skip the outline check of results")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_tasks(arguments, old_set, new_set):
    """Return the ordered list of worker tasks for the requested modes.

    Args:
        arguments: parsed arguments.
        old_set: {style: paths} of the v3.4 fonts.
        new_set: {style: paths} of the fonts under test.
    """
    try:
        modes = MODES if arguments.mode == "all" else tuple(arguments.mode.split(","))
        for mode in modes:
            if mode not in MODES:
                raise ValueError(f"unknown mode {mode}")
        styles = [style for style in arguments.styles.split(",") if style in new_set and style in old_set]
        if not styles:
            raise RuntimeError("no common style in --old, --new and --styles")
        tasks = []
        chunks = max(1, arguments.random_lines // RANDOM_CHUNK)
        for style in styles:
            same_font = (old_set[style]["ttf"] == new_set[style]["ttf"]) and not arguments.doctor
            base = {"style": style, "old": old_set[style], "new": new_set[style], "same_font": same_font,
                    "doctor": arguments.doctor, "fake": arguments.fake, "check_outlines": not arguments.no_outlines}
            prefix = lib4.style_prefix(style)
            if "mul-equal" in modes:
                for operator in check_lib.MUL_OPERATORS:
                    for shard in range(EXHAUSTIVE_SHARDS):
                        tasks.append(dict(base, mode="mul-equal", kind=KIND_EXHAUSTIVE_MUL, feature=FEATURE_PLAIN,
                                          operator=operator, a_start=shard * arguments.a_step,
                                          a_step=EXHAUSTIVE_SHARDS * arguments.a_step, group="exhaustive-mul"))
                for feature in lib4.ALL_FEATURES:
                    for chunk in range(chunks):
                        lines = check_lib.random_mul_lines(chunk, RANDOM_CHUNK, prefix)
                        tasks.append(dict(base, mode="mul-equal", kind=KIND_LINES, feature=feature, lines=lines,
                                          group="random-mul-1to20", oracle=feature != FEATURE_SS01))
                    groups = dict(check_lib.special_groups(prefix))
                    groups["width-pairs"] = lib4.mul_width_lines(prefix, 1)
                    groups["mixed-contexts"] = lib4.mul_mixed_lines(prefix, 1, arguments.random_lines // 4)
                    for group, lines in groups.items():
                        tasks.append(dict(base, mode="mul-equal", kind=KIND_LINES, feature=feature,
                                          lines=lib4.check_lib.variants_of(lines, prefix), group=group,
                                          oracle=False))
            if "div-equal" in modes:
                for feature in lib4.DIV_FEATURES:
                    for shard in range(EXHAUSTIVE_SHARDS):
                        tasks.append(dict(base, mode="div-equal", kind=KIND_EXHAUSTIVE_DIV, feature=feature,
                                          operator="/", a_start=shard * arguments.a_step,
                                          a_step=EXHAUSTIVE_SHARDS * arguments.a_step, group="exhaustive-div"))
                    tasks.append(dict(base, mode="div-equal", kind=KIND_EXHAUSTIVE_DIV, feature=feature,
                                      operator=lib4.DIVIDE, a_start=0, a_step=DIVIDE_SIGN_STEP * arguments.a_step,
                                      group="exhaustive-divide-sign"))
                    tasks.append(dict(base, mode="div-equal", kind=KIND_LINES, feature=feature, group="wide-dividends",
                                      lines=lib4.wide_dividend_lines(prefix, 1, arguments.random_lines), oracle=True))
                    tasks.append(dict(base, mode="div-equal", kind=KIND_LINES, feature=feature, group="div-contexts",
                                      lines=lib4.short_div_context_lines(prefix, 1, arguments.random_lines // 2),
                                      oracle=True))
            if "div-long" in modes:
                for feature in lib4.DIV_FEATURES:
                    tasks.append(dict(base, mode="div-long", kind=KIND_LONG, feature=feature, group="edges",
                                      lines=lib4.long_divisor_edge_lines(prefix)))
                    for chunk in range(chunks):
                        tasks.append(dict(base, mode="div-long", kind=KIND_LONG, feature=feature, group="random",
                                          lines=lib4.long_divisor_random_lines(prefix, chunk, RANDOM_CHUNK)))
                    tasks.append(dict(base, mode="div-long", kind=KIND_LONG, feature=feature, group="contexts",
                                      lines=lib4.long_divisor_context_lines(prefix, 1, arguments.random_lines // 4),
                                      context_lines=True))
            if "regression" in modes:
                for feature in lib4.ALL_FEATURES:
                    tasks.append(dict(base, mode="regression", kind=KIND_LINES, feature=feature, group="regression",
                                      lines=lib4.regression_lines(prefix, 1, arguments.random_lines),
                                      oracle=feature != FEATURE_SS01))
        return tasks
    except Exception as error:
        raise RuntimeError(f"build_tasks failed: {error}") from error


def exhaustive_pairs(prefix, operator, a_start, a_step, feature, is_mul):
    """Return [(line, expected visible text)] for A in range(a_start, 1000, a_step) and B in 0..999.

    Args:
        prefix: style prefix.
        operator: operator character.
        a_start: first A.
        a_step: step of A.
        feature: plain or ss02 (division only).
        is_mul: True for multiplication.
    """
    try:
        form = constants.DIVISION_FORM_REMAINDER if feature == FEATURE_SS02 else constants.DIVISION_FORM_CUT
        pairs = []
        for left in range(a_start, 1000, a_step):
            for right in range(0, 1000):
                text = f"{prefix}{left}{operator}{right}="
                if is_mul:
                    pairs.append((text, f"{text}{left * right}"))
                else:
                    pairs.append((text, text + testlib.compute_result(str(left), operator, str(right), form)))
        return pairs
    except Exception as error:
        raise RuntimeError(f"exhaustive_pairs failed: {error}") from error


def run_task(task):
    """Worker: run one task; return (task index placeholder, summary, seconds).

    Args:
        task: task dict from build_tasks.
    """
    try:
        began = time.time()
        summary = lib4.new_counters()
        style = task["style"]
        prefix = lib4.style_prefix(style)
        if task["kind"] in (KIND_EXHAUSTIVE_MUL, KIND_EXHAUSTIVE_DIV):
            pairs = exhaustive_pairs(prefix, task["operator"], task["a_start"], task["a_step"], task["feature"],
                                     task["kind"] == KIND_EXHAUSTIVE_MUL)
            lib4.compare_lines(task, pairs, task["feature"], task["group"], summary, True, task["same_font"])
        elif task["kind"] == KIND_LINES:
            lib4.compare_lines(task, task["lines"], task["feature"], task["group"], summary, task.get("oracle", True),
                               task["same_font"])
        elif task["kind"] == KIND_LONG:
            lib4.long_lines_check(task, task["lines"], task["feature"], task["group"], summary)
        else:
            raise ValueError(f"unknown kind {task['kind']}")
        return summary, time.time() - began
    except Exception as error:
        raise RuntimeError(f"run_task({task.get('mode')}, {task.get('group')}, {task.get('style')}) failed: {error}") from error


def run_pool(tasks, jobs, log):
    """Run tasks on at most MAX_JOBS processes; return per-mode merged summaries and total CPU seconds.

    Args:
        tasks: list of tasks.
        jobs: requested workers.
        log: callable taking a message.
    """
    try:
        workers = max(1, min(jobs, MAX_JOBS))
        per_mode = {}
        cpu_seconds = 0.0
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run_task, task) for task in tasks]
            done = 0
            for task, future in zip(tasks, futures):
                summary, seconds = future.result()
                per_mode.setdefault(task["mode"], []).append((task, summary))
                cpu_seconds += seconds
                done += 1
                if done % 20 == 0 or done == len(tasks):
                    log(f"  {done}/{len(tasks)} tasks done")
        return per_mode, cpu_seconds
    except Exception as error:
        raise RuntimeError(f"run_pool failed: {error}") from error


def summarise_mode(mode, entries):
    """Merge the summaries of one mode, also per (style, feature, group).

    Args:
        mode: mode name.
        entries: [(task, summary)].
    """
    try:
        merged = lib4.merge_counters([summary for _task, summary in entries])
        rows = {}
        for task, summary in entries:
            key = f"{task['style']}/{task['feature']}/{task['group']}"
            rows.setdefault(key, []).append(summary)
        by_row = {key: lib4.merge_counters(parts) for key, parts in rows.items()}
        return merged, by_row
    except Exception as error:
        raise RuntimeError(f"summarise_mode({mode}) failed: {error}") from error


def print_mode(mode, merged, by_row, seconds, out):
    """Print the result of one mode.

    Args:
        mode: mode name.
        merged: merged counters.
        by_row: per (style/feature/group) counters.
        seconds: wall seconds of the whole run.
        out: callable that prints one line.
    """
    try:
        if mode == "div-long":
            out(f"[{mode}] MEASURED lines {merged['lines']}  ok {merged['outcomes'].get(lib4.OUTCOME_OK, 0)}  "
                f"alt(judgement) {merged['differ']}  none {merged['none']}  "
                f"wrong {merged['wrong']}  outline-mismatch {merged['outline_bad']}")
            out(f"    outcomes {json.dumps(merged['outcomes'], sort_keys=True)}; lines equal to what v3.4 shows: "
                f"{merged['v34_like']}")
            out(f"    old (v3.4) {json.dumps(merged['old_outcomes'], sort_keys=True)}  (expected: all none)")
        else:
            out(f"[{mode}] MEASURED lines {merged['lines']}  equal {merged['equal']}  differ {merged['differ']}  "
                f"wrong(new vs oracle) {merged['wrong']}  wrong(old vs oracle) {merged['old_wrong']}")
        for key in sorted(by_row):
            part = by_row[key]
            out(f"    {key:45s} lines {part['lines']:8d} equal {part['equal']:8d} differ {part['differ']:6d} "
                f"wrong {part['wrong']:6d}" + (f" none {part['none']:6d}" if mode == "div-long" else ""))
        for kind in ("differ", "alt", "wrong", "old_wrong", "outline", "none"):
            entries = merged["examples"][kind]
            if entries:
                out(f"  first {len(entries)} examples of {kind}:")
                for entry in entries:
                    out(f"    {json.dumps(entry, ensure_ascii=False)}")
    except Exception as error:
        raise RuntimeError(f"print_mode failed: {error}") from error


def main(argv=None):
    """Run the requested modes; return 0 if every check passed (new equal to old / oracle, no wrong).

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        began = time.time()
        old_set = lib4.resolve_fontset(arguments.old)
        new_set = lib4.resolve_fontset(arguments.new)

        def log(message):
            """Print a timestamped line."""
            try:
                print(lib4.log_line(message), flush=True)
            except Exception as inner_error:
                raise RuntimeError(f"log failed: {inner_error}") from inner_error

        tasks = build_tasks(arguments, old_set, new_set)
        log(f"{len(tasks)} tasks, {min(arguments.jobs, MAX_JOBS)} workers, styles {arguments.styles}, "
            f"old {arguments.old}, new {arguments.new}, doctor {arguments.doctor}, fake {arguments.fake}")
        per_mode, cpu_seconds = run_pool(tasks, arguments.jobs, log)
        wall = time.time() - began
        failed = False
        report = {"args": vars(arguments), "wall_seconds": wall, "cpu_seconds": cpu_seconds, "modes": {}}
        for mode in MODES:
            if mode not in per_mode:
                continue
            merged, by_row = summarise_mode(mode, per_mode[mode])
            print_mode(mode, merged, by_row, wall, print)
            report["modes"][mode] = {"merged": merged, "rows": by_row}
            if mode == "div-long" and arguments.expect_none:
                bad = merged["lines"] - merged["v34_like"] + merged["old_wrong"]
            elif mode == "div-long":
                bad = merged["wrong"] + merged["none"] + merged["old_wrong"] + merged["outline_bad"]
            elif mode == "regression":
                bad = merged["differ"]
            else:
                bad = merged["differ"] + merged["wrong"]
            failed = failed or bool(bad)
        alts = report["modes"].get("div-long", {}).get("merged", {}).get("differ", 0)
        note = f" ({alts} div-long lines follow a judgement-call variant, see alt examples)" if alts and not failed else ""
        print(f"wall {wall:.1f} s, summed worker time {cpu_seconds:.1f} s (MEASURED); verdict "
              f"{'FAIL (something differs, is wrong or shows nothing)' if failed else 'PASS'}{note}")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1, ensure_ascii=False, default=str)
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"check4 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
