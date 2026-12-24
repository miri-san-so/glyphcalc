#!/usr/bin/env python3
"""RT8 focus 2: per-op budget cuts and output-cap (max_len) stops on the real HarfBuzz engines (rt4probe-<version>)
for the v3.1 K = 3 candidate (or, with --release v30, the released v3.0 fonts), judged per line (WRONG) and per '='
(`=?` states: MISLEADING, FALSE_MARK) by test_abort_engines.Judge (display map and outline decoder). Adapted from
RT7's sweep_rt7.py.

Corpus groups (both styles; Strict lines carry the '=' start marker):
  div3      three-digit divisors: A of every length around the trimmed grid's boundaries (1..4, 8..10, 18..21),
            leading zeros in A and B, B = 000 / 007 / 100 / 999, quotient 0, remainder 0, exact, barred, cut (…)
            and near-limit (pre-period + period 7..9) decimals, B longer than A, four-digit B (nothing)
  div3pack  several three-digit divisions per line and divisions next to + / - / × expressions and written answers
  falsemark, tier, packed   RT7's groups (guards, long tier, packed sums), for the compaction check

Dense lookups (every op, capped at --cap per lookup and line): PAD_OPERANDS (it calls the nested KDIV_UNPAD_A),
PAD, every KDIV_* lookup, SEAL, REVEAL, REVEAL_EQ; --samples budgets in every other lookup.

Usage: python3 research/artifacts/rt8/sweep_rt8.py [--versions 2.6.4,3.4.0,14.2.1,15.2.0] [--styles Regular,Strict]
          [--features ,ss02] [--groups div3,div3pack] [--jobs 2] [--maxlen] [--release k3|v30] [--out NAME]
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time

import rt8lib
from rt8lib import testlib, constants, test_abort_engines, test_abort_safety, test_harfbuzz

MINUS = "\u2212"
TIMES, DIVIDE = "\u00d7", "\u00f7"
NBSP = "\u00a0"
DEFAULT_DENSE = ("PAD_OPERANDS", "PAD", "KDIV_COPY", "KDIV_EXPAND", "KDIV_FILL_B", "KDIV_CASCADE", "KDIV_QREAD",
                 "KDIV_RREAD", "KDIV_EQ0", "KDIV_EQ1", "KDIV_EQ2", "KDIV_EQ3", "KDIV_EQ4", "KDIV_EQ5", "KDIV_EQ6",
                 "KDIV_EQ7", "KDIV_EQ8", "KDIV_DECIDE", "KDIV_STATUS", "KDIV_FREAD", constants.LOOKUP_SEAL,
                 constants.LOOKUP_REVEAL, constants.LOOKUP_REVEAL_EQ)
EXAMPLES = 12
PROBE_BATCH = 4000


def falsemark_lines(prefix):
    """Return lines that hold guarded '=' (must never be `=?`) next to one valid expression.

    Args:
        prefix: the style's start marker ('' or '=').
    """
    try:
        signed = prefix or " "
        long161 = "1" * 161
        long21 = "3" * 21
        guarded = ["2+2=5", "2+2= 5", "2+2=\u00a05", "2+2=   5", "2+2= 5+5", "2+2= 1 000+1=", "2+2=\u00a01\u00a0000+1=",
                   "7-9=(-2)", "5-8=[-3]", "2+2=$-3+5=", "7-9=\u2013.5", "2+2=.5", "2+2=$4", "2+2= \u20134",
                   "1 = 2+3=", "2 = 3+4=", "x=12+3=", "a1+1=", "l29+871=", "0x10+1=", "1e5+1=", "4:30+1=",
                   "1'000+1=", "2024-12-23=", "555-123-4567=", "10-2-3=", "1+2+3+4+5=", "1.2.3+1=", ".5+1=",
                   "1.+1=", "1,5+2=", "1.123456789+1=", "(2+3) -3+5=", "a -3+5=", "5 -3+5=", "x! -1+2=",
                   "2+2\u22605", "1+1==2", "if (a+1==b)", "=A1+B2", "=SUM(1+2)", "?a=1+2&b=3+4=", "v1.2+3=",
                   "1\ufe0f\u20e3+1=", "#\ufe0f\u20e3" + "1+1=", "1\u20e3000/7=", "1\ufe0f000/7=", "12\u20e322+1=",
                   "1+1=2", "k=1+1=2", "|1+1=|2|", "2+2==4", "1+1=\u20131", "x" + long161 + "+1=",
                   "." + long161 + "+1=", "a" + long161 + "+1=", long161 + "+1=5", long161 + "+1= 5",
                   long161 + "-2-3=", "5" + TIMES + long21 + "=7", "x5" + TIMES + long21 + "=",
                   "1 " + long161 + "+1=", "2+2=" + long161 + "+1=", long161 + ".123456789+1=",
                   long161 + "+1+1+1+1=", "8" * 21 + TIMES + "5=", "7" * 21 + "/7=", "100/25="]
        lines = []
        for index, text in enumerate(guarded):
            valid = prefix + ("129+871=" if index % 3 == 0 else "1" + "0" * 20 + "+1=" if index % 3 == 1 else "12" + TIMES + "9=")
            lines.append(f"{text} {valid}")
            lines.append(f"{valid} {text}")
        lines.append(" ".join(prefix + text for text in ("2+2= 5", "1+1= 2+2=", "7-9=(-2)", "x=12+3=", "10-2-3=")))
        lines.append(f"{signed}-3+5= 2+2= 5 {prefix}{long161}+1= x{long161}+1= {prefix}5{TIMES}{long21}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"falsemark_lines failed: {error}") from error


def tier_lines(prefix):
    """Return lines whose operands, carries or borrows sit on the tier boundary (W1 = 20) or the limit (160).

    Args:
        prefix: the style's start marker.
    """
    try:
        signed = prefix or " "
        nines = {length: "9" * length for length in (19, 20, 21, 22, 159, 160, 161)}
        power = {length: "1" + "0" * (length - 1) for length in (20, 21, 22, 160, 161)}
        bodies = [f"{nines[20]}+1=", f"{nines[19]}+1=", f"{nines[21]}+1=", f"{power[21]}-1=", f"1-{power[21]}=",
                  f"0.00000001+{nines[20]}=", f"{nines[20]}.99999999+0.00000001=", f"{nines[160]}+1=",
                  f"{nines[159]}+1=", f"{nines[161]}+1=", f"{power[161]}-1=", f"1-{power[161]}=",
                  f"{nines[20]}+{nines[20]}+{nines[20]}+{nines[20]}=", f"1+{nines[20]}{MINUS}{nines[20]}+1=",
                  f"{'0' * 141}{nines[20]}+1=", f"{'0' * 140}{nines[20]}+1=", f"{'0' * 20}1+{nines[20]}=",
                  f"{'0' * 161}+1=", f"{power[22]}-{nines[21]}=", f"12{MINUS}{power[21]}.5=",
                  f"{nines[160]}+{nines[160]}+{nines[160]}+{nines[160]}=", f"{power[160]}-{nines[159]}.99999999=",
                  f"123+{nines[22]}-{power[21]}{MINUS}7="]
        lines = [prefix + body for body in bodies]
        lines += [f"{signed}-{nines[20]}-1=", f"{signed}{MINUS}{nines[160]}-1=", f"{signed}-{power[21]}+1=",
                  f"{signed}-0.00000001-{nines[20]}="]
        lines += [f"{prefix}{nines[160]}+1= {prefix}22/7= {prefix}{nines[20]}{DIVIDE}7=",
                  f"{prefix}10/3= {prefix}{power[21]}-1= {prefix}17/5="]
        return lines
    except Exception as error:
        raise RuntimeError(f"tier_lines failed: {error}") from error


def packed_lines(prefix):
    """Return lines that pack several short and long-tier expressions.

    Args:
        prefix: the style's start marker.
    """
    try:
        long_sum = f"{prefix}{'9' * 160}+1="
        mid_sum = f"{prefix}{'9' * 21}+1="
        short_sum = f"{prefix}1+1="
        over = f"{prefix}{'1' * 161}+1="
        return [" ".join([mid_sum] * 6), " ".join([long_sum, short_sum, mid_sum, over, short_sum]),
                " ".join([short_sum] * 12 + [long_sum]), " ".join([over, mid_sum, over, short_sum])]
    except Exception as error:
        raise RuntimeError(f"packed_lines failed: {error}") from error


def div3_lines(prefix):
    """Return single three-digit-divisor lines at the trimmed grid's edges.

    Args:
        prefix: the style's start marker ('' or '=').
    """
    try:
        lefts = ["1", "12", "123", "1234", "12345678", "123456789", "1234567890", "1" * 18, "9" * 19,
                 "12345678901234567890", "9" * 21, "007", "0" * 20, "0" * 19 + "5", "0"]
        lines = [f"{prefix}{left}/373=" for left in lefts]
        lines += [f"{prefix}{left}/{right}=" for left, right in (
            ("5", "007"), ("5", "000"), ("5", "0007"), ("1", "998"), ("1", "256"), ("100", "999"), ("999", "999"),
            ("1", "100"), ("99999999999999999999", "999"), ("1", "17"), ("1", "119"), ("1", "101"), ("7", "128"),
            ("12", "365"), ("3", "125"), ("1", "1234"), ("12", "100"), ("1", "1"), ("17", "5"))]
        lines += [f"{prefix}1000\u00f7373=", f"{prefix}1000/373=5", f"{prefix}1000/373= 5", f"x1000/373=",
                  f"{prefix}1/7777="]
        return lines
    except Exception as error:
        raise RuntimeError(f"div3_lines failed: {error}") from error


def div3pack_lines(prefix):
    """Return lines with several three-digit divisions or divisions beside other expressions.

    Args:
        prefix: the style's start marker.
    """
    try:
        wide = f"{prefix}12345678901234567890/373="
        return [" ".join([f"{prefix}1000/373="] * 4), f"{prefix}1/998= {prefix}5/007= {prefix}5/000=",
                f"{wide} {prefix}1+1= {prefix}3\u00d7{'9' * 20}=", f"{prefix}{'9' * 160}+1= {wide}",
                f"{prefix}1/7= {prefix}1/77= {prefix}1/777= {prefix}1/7777=",
                f"{prefix}12/365= {prefix}2+2=5 {prefix}{'1' * 161}+1= {prefix}1/256="]
    except Exception as error:
        raise RuntimeError(f"div3pack_lines failed: {error}") from error


def corpus(style, groups):
    """Return [(group, line)] of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        groups: names of the groups to include.
    """
    try:
        prefix = rt8lib.style_prefix(style)
        builders = {"falsemark": falsemark_lines, "tier": tier_lines, "packed": packed_lines,
                    "div3": div3_lines, "div3pack": div3pack_lines}
        return [(group, text) for group in groups for text in builders[group](prefix)]
    except Exception as error:
        raise RuntimeError(f"corpus failed: {error}") from error


def plan_budgets(costs, lookup_names, dense, samples, cap):
    """Return [(budget, lookup name)]: every op (at most `cap`) in dense lookups, `samples` in the others.

    Args:
        costs: ops used with the first k lookups, k = 0..n.
        lookup_names: rlig lookup names.
        dense: set of dense lookup names.
        samples: budgets per other lookup.
        cap: maximum budgets per dense lookup and line.
    """
    try:
        plan = []
        intervals = [(test_abort_engines.LOOKUP_BEFORE_PIPELINE, 0, costs[0])]
        intervals += [(lookup_names[index], costs[index], costs[index + 1]) for index in range(len(lookup_names))]
        for name, start, stop in intervals:
            if stop <= start:
                continue
            count = cap if name in dense else samples
            if stop - start <= count:
                budgets = range(start, stop)
            else:
                step = (stop - 1 - start) / (count - 1)
                budgets = sorted({start + round(step * index) for index in range(count)})
            plan.extend((budget, name) for budget in budgets)
        return plan
    except Exception as error:
        raise RuntimeError(f"plan_budgets failed: {error}") from error


def judge_one(judge, names, clusters, text):
    """Return (outcome, states or None, marked text, decoders agree) of one shaping.

    Args:
        judge: test_abort_engines.Judge.
        names: glyph names from the probe.
        clusters: clusters.
        text: input line.
    """
    try:
        outcome, _seen, agree = judge.judge(names, clusters, text)
        states, marked, marked_agree = judge.judge_qmark(names, clusters, text, outcome)
        return outcome, states, marked, agree and marked_agree
    except Exception as error:
        raise RuntimeError(f"judge_one failed: {error}") from error


def new_summary(task):
    """Return an empty summary for one task.

    Args:
        task: task dict.
    """
    try:
        return {"version": task["version"], "style": task["style"], "features": task["features"],
                "mode": task["mode"], "shapes": 0, "outcomes": dict.fromkeys(test_abort_safety.OUTCOMES, 0),
                "states": dict.fromkeys(test_abort_safety.QMARK_STATES, 0), "by_lookup": {}, "gaps_by_lookup": {},
                "decoder_disagree": 0, "clean_problems": [], "failures": [], "pending_examples": [],
                "marked_result_examples": [], "lines": 0, "by_input": {}}
    except Exception as error:
        raise RuntimeError(f"new_summary failed: {error}") from error


def record(summary, lookup, budget, text, outcome, states, marked, agree):
    """Add one judged shaping to a summary.

    Args:
        summary: summary dict.
        lookup: lookup at the cut (or "maxlen").
        budget: budget or max_len.
        text: input line.
        outcome: line outcome.
        states: `=?` states or None (WRONG).
        marked: rendering with `=?` marked.
        agree: decoders agree.
    """
    try:
        summary["shapes"] += 1
        summary["outcomes"][outcome] += 1
        summary["decoder_disagree"] += int(not agree)
        hits = summary["by_lookup"].setdefault(lookup, {"shapes": 0})
        hits["shapes"] += 1
        shown = rt8lib.short(marked.replace(constants.QMARK_SENTINEL, rt8lib.MARK_TEXT), 220)
        example = {"lookup": lookup, "budget": budget, "input": rt8lib.short(text, 160), "seen": shown}
        if outcome == test_abort_safety.OUTCOME_WRONG or not agree:
            tally = summary["by_input"].setdefault(example["input"], {})
            key = f"WRONG {lookup}" if outcome == test_abort_safety.OUTCOME_WRONG else f"disagree {lookup}"
            tally[key] = tally.get(key, 0) + 1
            if len(summary["failures"]) < EXAMPLES * 4:
                summary["failures"].append(dict(example, why="WRONG" if outcome == test_abort_safety.OUTCOME_WRONG
                                                else "decoders disagree"))
            return
        for state, count in states.items():
            if count:
                summary["states"][state] += count
                hits[state] = hits.get(state, 0) + count
        failures = sum(states[state] for state in test_abort_safety.QMARK_FAILURES)
        if failures:
            tally = summary["by_input"].setdefault(example["input"], {})
            for state in test_abort_safety.QMARK_FAILURES:
                if states[state]:
                    tally[f"{state} {lookup}"] = tally.get(f"{state} {lookup}", 0) + states[state]
        if failures and len(summary["failures"]) < EXAMPLES * 4:
            summary["failures"].append(dict(example, why={state: states[state] for state in test_abort_safety.QMARK_FAILURES}))
        gaps = sum(states[state] for state in test_abort_safety.QMARK_GAPS)
        if gaps:
            summary["gaps_by_lookup"][lookup] = summary["gaps_by_lookup"].get(lookup, 0) + gaps
        if outcome == test_abort_safety.OUTCOME_PENDING and len(summary["pending_examples"]) < EXAMPLES:
            summary["pending_examples"].append(example)
        if states[test_abort_safety.QMARK_RESULT_MARKED] and len(summary["marked_result_examples"]) < EXAMPLES:
            summary["marked_result_examples"].append(example)
    except Exception as error:
        raise RuntimeError(f"record failed: {error}") from error


def sweep_task(task):
    """Worker: sweep one (version, style, features) over the corpus; return the summary.

    Args:
        task: dict with version, style, features, mode ("ops" or "maxlen"), lines, prefix_fonts, dense, samples,
            cap, stride.
    """
    try:
        paths = rt8lib.font_paths(task["release"], task["style"])
        boundary = test_harfbuzz.STYLE_BOUNDARY[task["style"]]
        judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], boundary,
                                         remainder_form=bool(task["features"]))
        probe = rt8lib.probe_path(task["version"])
        # rt9: v3.1 fonts share post names; probe a nameless copy (probes print gid<N>) as test_abort_engines does.
        probe_ttf = testlib.nameless_font_copy(paths["ttf"], os.path.join(
            rt8lib.SCRATCH, "nameless", f"{task['release']}-{task['style']}-{os.getpid()}.ttf"))[0]
        summary = new_summary(task)
        lines = [text for _group, text in task["lines"]]
        summary["lines"] = len(lines)
        clean = rt8lib.probe_cases(task["version"], probe_ttf, [(text, None, None) for text in lines],
                                   task["features"])
        for text, (ok, names, clusters) in zip(lines, clean):
            outcome, states, marked, agree = judge_one(judge, names, clusters, text)
            expected = judge.oracle.render(text, mark_qmark=True)
            if not ok or outcome != test_abort_safety.OUTCOME_CORRECT or marked != expected or not agree:
                summary["clean_problems"].append({"input": rt8lib.short(text, 160), "ok": ok, "outcome": outcome,
                                                  "seen": rt8lib.short(marked.replace(constants.QMARK_SENTINEL,
                                                                                      rt8lib.MARK_TEXT), 220)})
        if task["mode"] == "maxlen":
            for text, (_ok, names, _clusters) in zip(lines, clean):
                final = len(names)
                caps = list(range(len(text), final + 1, task["stride"]))
                for start in range(0, len(caps), PROBE_BATCH):
                    batch = caps[start:start + PROBE_BATCH]
                    shaped = rt8lib.probe_cases(task["version"], probe_ttf, [(text, None, cap) for cap in batch],
                                                task["features"])
                    for cap, (_shape_ok, cut_names, cut_clusters) in zip(batch, shaped):
                        outcome, states, marked, agree = judge_one(judge, cut_names, cut_clusters, text)
                        record(summary, "maxlen", cap, text, outcome, states, marked, agree)
            return summary
        lookup_names = test_abort_engines.rlig_lookup_names(False, paths["display_map"])
        per_prefix = [test_abort_engines.run_probe(probe, path, [(text, test_abort_engines.UNLIMITED) for text in lines],
                                                   task["features"]) for path in task["prefix_fonts"]]
        for line_index, text in enumerate(lines):
            costs = [per_prefix[count][line_index][1] for count in range(len(task["prefix_fonts"]))]
            plan = plan_budgets(costs, lookup_names, set(task["dense"]), task["samples"], task["cap"])
            for start in range(0, len(plan), PROBE_BATCH):
                batch = plan[start:start + PROBE_BATCH]
                shaped = test_abort_engines.run_probe(probe, probe_ttf, [(text, budget) for budget, _name in batch],
                                                      task["features"])
                for (budget, name), (_ok, _used, names, clusters) in zip(batch, shaped):
                    outcome, states, marked, agree = judge_one(judge, names, clusters, text)
                    record(summary, name, budget, text, outcome, states, marked, agree)
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_task({task['version']}, {task['style']}, {task['features']!r}) failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default=",".join(rt8lib.SWEEP_VERSIONS))
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--features", default=",ss02", help="comma-separated: '' (plain) and/or ss02")
        parser.add_argument("--groups", default="div3,div3pack")
        parser.add_argument("--release", default=rt8lib.RELEASE_K3)
        parser.add_argument("--dense", default=",".join(DEFAULT_DENSE))
        parser.add_argument("--samples", type=int, default=12)
        parser.add_argument("--cap", type=int, default=160)
        parser.add_argument("--maxlen", action="store_true")
        parser.add_argument("--stride", type=int, default=1)
        parser.add_argument("--jobs", type=int, default=2)
        parser.add_argument("--split", type=int, default=4, help="lines per task chunk count (parallelism)")
        parser.add_argument("--out", default="sweep")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def merge(total, part):
    """Merge one chunk summary into the total of its (version, style, features).

    Args:
        total: summary dict (updated).
        part: chunk summary.
    """
    try:
        for key in ("shapes", "decoder_disagree", "lines"):
            total[key] += part[key]
        for key in ("outcomes", "states"):
            for name, count in part[key].items():
                total[key][name] += count
        for lookup, hits in part["by_lookup"].items():
            target = total["by_lookup"].setdefault(lookup, {})
            for name, count in hits.items():
                target[name] = target.get(name, 0) + count
        for text, tally in part["by_input"].items():
            target = total["by_input"].setdefault(text, {})
            for name, count in tally.items():
                target[name] = target.get(name, 0) + count
        for lookup, count in part["gaps_by_lookup"].items():
            total["gaps_by_lookup"][lookup] = total["gaps_by_lookup"].get(lookup, 0) + count
        for key, cap in (("clean_problems", 40), ("failures", EXAMPLES * 4), ("pending_examples", EXAMPLES),
                         ("marked_result_examples", EXAMPLES)):
            total[key] += part[key][:max(cap - len(total[key]), 0)]
    except Exception as error:
        raise RuntimeError(f"merge failed: {error}") from error


def main(argv=None):
    """Run the sweep tasks and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        started = time.time()
        styles = arguments.styles.split(",")
        prefix_fonts = {}
        if not arguments.maxlen:
            for style in styles:
                paths = rt8lib.font_paths(arguments.release, style)
                prefix_fonts[style] = test_abort_engines.truncated_fonts(paths["ttf"], f"rt8-{arguments.release}-{style}", False,
                                                                         paths["display_map"])
        tasks = []
        for version in arguments.versions.split(","):
            for style in styles:
                lines = corpus(style, arguments.groups.split(","))
                for features in arguments.features.split(","):
                    for part in range(arguments.split):
                        tasks.append({"release": arguments.release, "version": version, "style": style, "features": features,
                                      "mode": "maxlen" if arguments.maxlen else "ops",
                                      "lines": lines[part::arguments.split], "prefix_fonts": prefix_fonts.get(style),
                                      "dense": arguments.dense.split(","), "samples": arguments.samples,
                                      "cap": arguments.cap, "stride": arguments.stride})
        totals = {}
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            for part in pool.map(sweep_task, tasks):
                key = f"{part['version']} {part['style']} {part['features'] or 'plain'}"
                if key not in totals:
                    totals[key] = new_summary(part)
                merge(totals[key], part)
                print(time.strftime("%H:%M:%S"), key, "chunk", part["shapes"], "shapes", flush=True)
        report = {"arguments": vars(arguments), "seconds": round(time.time() - started, 1), "sweeps": totals}
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        for key, summary in totals.items():
            failures = {state: summary["states"][state] for state in test_abort_safety.QMARK_FAILURES}
            print(f"{key}: shapes {summary['shapes']} WRONG {summary['outcomes'][test_abort_safety.OUTCOME_WRONG]} "
                  f"pending {summary['outcomes'][test_abort_safety.OUTCOME_PENDING]} {failures} "
                  f"gaps {sum(summary['gaps_by_lookup'].values())} decoder_disagree {summary['decoder_disagree']} "
                  f"clean_problems {len(summary['clean_problems'])}")
        print("seconds", report["seconds"])
        return 0
    except Exception as error:
        print(f"sweep_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
