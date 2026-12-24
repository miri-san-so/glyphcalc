#!/usr/bin/env python3
"""RT8 focus 2: what sits to the LEFT of a trimmed grid division. With --div-trim, A is not padded, so a slot whose
A position does not exist reads, at its constant distance, whatever precedes A (another expression, a written
answer, text); KDIV_COPY's last-resort rule must make it a null slot. This fuzz puts short-A grid divisions (2- and
3-digit B, |A| = 1..6) after random left contexts (sums, products incl. their converted operand digits, divisions,
over-limit operands, decimals, chains, written answers, prose, no separator / space / NBSP / '=' chains) and judges
every line with test_abort_engines.Judge (WRONG, pending, `=?` states) against the K-aware Oracle.

Usage: python3 research/artifacts/rt8/context_rt8.py [--count 6000] [--versions 2.6.4,14.2.1,15.2.0] [--out context]
"""

import argparse
import json
import os
import random
import sys

import rt8lib
from rt8lib import test_abort_engines, test_abort_safety, test_harfbuzz

TIMES, DIVIDE, MINUS = "\u00d7", "\u00f7", "\u2212"
SEPARATORS = (" ", " ", "  ", "\u00a0", "", "= ", "\t", ", ", "; ", " = ", "x", "a ")
EXAMPLES = 40


def number(random_source, low, high):
    """Return a random digit string of a random length in [low, high].

    Args:
        random_source: random.Random.
        low: shortest length.
        high: longest length.
    """
    try:
        length = random_source.randint(low, high)
        return "".join(random_source.choice("0123456789") for _index in range(length))
    except Exception as error:
        raise RuntimeError(f"number failed: {error}") from error


def left_context(random_source, prefix):
    """Return one random left context.

    Args:
        random_source: random.Random.
        prefix: the style's start marker.
    """
    try:
        kind = random_source.choice(("sum", "product", "div1", "div2", "div3", "over", "decimal", "chain", "answer",
                                     "prose", "digits", "product_long", "div_long"))
        if kind == "sum":
            return f"{prefix}{number(random_source, 1, 22)}+{number(random_source, 1, 22)}="
        if kind == "product":
            return f"{prefix}{number(random_source, 1, 20)}{TIMES}{number(random_source, 1, 20)}="
        if kind == "product_long":
            return f"{prefix}{number(random_source, 19, 21)}{TIMES}{number(random_source, 1, 3)}="
        if kind == "div1":
            return f"{prefix}{number(random_source, 1, 21)}/{number(random_source, 1, 1)}="
        if kind == "div2":
            return f"{prefix}{number(random_source, 1, 21)}/{number(random_source, 2, 2)}="
        if kind == "div3":
            return f"{prefix}{number(random_source, 1, 21)}{random_source.choice('/' + DIVIDE)}{number(random_source, 3, 4)}="
        if kind == "div_long":
            return f"{prefix}{number(random_source, 19, 22)}/{number(random_source, 1, 3)}="
        if kind == "over":
            return f"{prefix}{'1' * random_source.choice((161, 162))}+1="
        if kind == "decimal":
            return f"{prefix}{number(random_source, 1, 3)}.{number(random_source, 1, 9)}-{number(random_source, 1, 3)}="
        if kind == "chain":
            return f"{prefix}{number(random_source, 1, 4)}+{number(random_source, 1, 4)}{MINUS}{number(random_source, 1, 4)}="
        if kind == "answer":
            return f"{prefix}{number(random_source, 1, 3)}+{number(random_source, 1, 3)}={number(random_source, 1, 3)}"
        if kind == "digits":
            return number(random_source, 1, 25)
        return random_source.choice(("Total:", "page", "x", "(", "[", "id", "A1", "#", "Q3", "v1.2", "2024-12-23"))
    except Exception as error:
        raise RuntimeError(f"left_context failed: {error}") from error


def corpus(style, count, seed):
    """Return the fuzz lines of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        count: number of lines.
        seed: random seed.
    """
    try:
        random_source = random.Random(f"{seed}-{style}")
        prefix = rt8lib.style_prefix(style)
        lines = set()
        while len(lines) < count:
            pieces = [left_context(random_source, prefix) for _index in range(random_source.randint(1, 3))]
            right_digits = random_source.choice((2, 3, 3, 3))
            division = (f"{prefix}{number(random_source, 1, 6)}{random_source.choice('/' + DIVIDE)}"
                        f"{number(random_source, right_digits, right_digits)}=")
            text = ""
            for piece in pieces:
                text += piece + random_source.choice(SEPARATORS)
            text += division
            if random_source.random() < 0.3:
                text += random_source.choice(SEPARATORS) + left_context(random_source, prefix)
            lines.add(text)
        return sorted(lines)
    except Exception as error:
        raise RuntimeError(f"corpus failed: {error}") from error


def main(argv=None):
    """Shape, judge and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--count", type=int, default=6000)
        parser.add_argument("--seed", type=int, default=88)
        parser.add_argument("--versions", default="2.6.4,14.2.1,15.2.0")
        parser.add_argument("--out", default="context")
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt8lib.STYLES:
            lines = corpus(style, arguments.count, arguments.seed)
            paths = rt8lib.font_paths(rt8lib.RELEASE_K3, style)
            font = rt8lib.Font(rt8lib.RELEASE_K3, style)
            for features in ("", "ss02"):
                judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"],
                                                 test_harfbuzz.STYLE_BOUNDARY[style], remainder_form=bool(features))
                for engine in ["uharfbuzz"] + arguments.versions.split(","):
                    if engine == "uharfbuzz":
                        shaped = [font.shaper.shape_full(text, {"ss02": True} if features else None)[:2]
                                  for text in lines]
                    else:
                        shaped = [(names, clusters) for _ok, names, clusters in
                                  rt8lib.probe_cases(engine, paths["ttf"], [(text, None, None) for text in lines],
                                                     features)]
                    tally = {"lines": len(lines), "outcomes": {}, "qmark_failures": 0, "bad": []}
                    for text, (names, clusters) in zip(lines, shaped):
                        outcome, _seen, _agree = judge.judge(names, clusters, text)
                        states, marked, _agree = judge.judge_qmark(names, clusters, text, outcome)
                        failures = 0 if states is None else sum(states[key] for key in test_abort_safety.QMARK_FAILURES)
                        tally["outcomes"][outcome] = tally["outcomes"].get(outcome, 0) + 1
                        tally["qmark_failures"] += failures
                        if (outcome == test_abort_safety.OUTCOME_WRONG or failures) and len(tally["bad"]) < EXAMPLES:
                            tally["bad"].append({"input": rt8lib.short(text, 200), "outcome": outcome,
                                                 "qmark_failures": failures,
                                                 "seen": rt8lib.short(marked, 260),
                                                 "expected": rt8lib.short(judge.oracle.render(text, mark_qmark=True),
                                                                          260)})
                    key = f"{style} {features or 'plain'} {engine}"
                    report[key] = tally
                    print(key, tally["lines"], tally["outcomes"], "qmark failures", tally["qmark_failures"], flush=True)
                    for example in tally["bad"][:5]:
                        print("   ", example, flush=True)
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"context_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
