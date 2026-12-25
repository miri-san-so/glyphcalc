#!/usr/bin/env python3
"""RT11 attack 4 and 5: forced-abort sweep and op-share hill climb for the v3.4 multiplication grid.

Usage: rt11_abort.py abort [--samples N] [--jobs N]   |   rt11_abort.py share [--rounds N]
Reuses the mulplan checker's check_abort helpers (RT11_CHECK_DIR). Labels: MEASURED = run on this machine.
"""

import argparse
import concurrent.futures
import json
import os
import tempfile
import random
import sys

CHECK_DIR = os.environ.get("RT11_CHECK_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                                  "research", "artifacts", "v3.4", "check"))
SCRATCH = os.environ.get("GLYPHCALC_SCRATCH", os.path.join(tempfile.gettempdir(), "glyphcalc-rt11"))
sys.path.insert(0, CHECK_DIR)

import check_abort  # noqa: E402
import check_lib  # noqa: E402

import test_abort_engines as engines  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402

TIMES = "\u00d7"
CAND_DIR = os.path.join(SCRATCH, "stage", "candidate")
RESULT_DIR = os.path.join(SCRATCH, "results")


def attack_corpus(max_digits, boundary_mode, tier1_digits=None, qmark=False):
    """Return the RT11 abort corpus: ripple-specific adversarial lines, chains, mixed operators and packed lines.

    Args:
        max_digits: N.
        boundary_mode: boundary mode.
        tier1_digits: unused.
        qmark: unused.
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        nines = lambda count: "9" * count
        bodies = ["99\u00d799=", "9*9=", f"{nines(20)}\u00d7{nines(20)}=", f"{nines(20)}\u00d79=", f"9\u00d7{nines(20)}=",
                  f"{'90' * 10}\u00d7{nines(20)}=", f"{'1' + '0' * 19}\u00d7{nines(20)}=", f"{nines(12)}\u00d7{nines(8)}=",
                  "999\u00d799999999999=", f"{nines(21)}\u00d73=", f"3\u00d7{nines(21)}=", "2\u00d73+4=", "2+3\u00d74=",
                  "2\u00d73\u00d74=", "6\u00f72\u00d73=", "2\u00d76\u00f73=", "0\u00d7" + nines(20) + "=",
                  "00099\u00d70099=", f"{'5' * 20}\u00d7{'8' * 20}="]
        lines = [prefix + body for body in bodies]
        lines.append(" ".join(prefix + body for body in ["99\u00d799=", "9*9=", "123\u00d7456=", "7*8="]))
        lines.append(" ".join(prefix + body for body in [f"{nines(10)}\u00d7{nines(10)}=", "12+34=", "5*5="]))
        lines.append(f"x {prefix}{nines(5)}\u00d7{nines(5)}= y {prefix}9\u00d79=")
        return lines
    except Exception as error:
        raise RuntimeError(f"attack_corpus failed: {error}") from error


def run_abort(samples, jobs, full=False):
    """Run the per-op abort sweep on the candidate (every style, plain and ss02, every probe version).

    Args:
        samples: budgets sampled per lookup.
        jobs: worker count.
        full: sweep every budget.
    """
    try:
        check_abort.mul_corpus = attack_corpus
        fontset = check_lib.fontset_in(CAND_DIR)
        work = os.path.join(SCRATCH, "work_abort")
        os.makedirs(work, exist_ok=True)
        tasks, skipped = check_abort.build_tasks("candidate", fontset, check_abort.VERSIONS, samples, work)
        for task in tasks:
            task["full"] = full
        cases = os.path.join(work, "cases")
        os.makedirs(cases, exist_ok=True)
        rows = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs, initializer=check_abort.init_worker,
                                                    initargs=(cases,)) as pool:
            futures = [pool.submit(check_abort.run_sweep_task, task) for task in tasks]
            for future in concurrent.futures.as_completed(futures):
                summary = future.result()
                rows.append(summary)
                print(summary.get("totals"), len(summary["problems"]), flush=True)
        os.makedirs(RESULT_DIR, exist_ok=True)
        grand = {}
        for row in rows:
            for key, value in row["totals"].items():
                grand[key] = grand.get(key, 0) + value
        print("TOTAL", grand, "skipped", skipped, "problems", sum(len(row["problems"]) for row in rows))
        for row in rows:
            for problem in row["problems"][:3]:
                print("PROBLEM", problem)
        with open(os.path.join(RESULT_DIR, "abort.json"), "w") as handle:
            json.dump({"grand": grand, "skipped": skipped,
                       "problems": [row["problems"][:10] for row in rows]}, handle, indent=1, default=str)
    except Exception as error:
        raise RuntimeError(f"run_abort failed: {error}") from error


def climb_share(rounds):
    """Hill-climb digit patterns to maximise the op share of multiplication lines (14.2.1 and 2.6.4), MEASURED.

    Args:
        rounds: mutation rounds per shape.
    """
    try:
        source = random.Random(1134)
        fontset = check_lib.fontset_in(CAND_DIR)
        work = os.path.join(SCRATCH, "work_share")
        os.makedirs(work, exist_ok=True)
        engines.WORK_DIR = work
        shapes = [(3, 11), (2, 12), (3, 12), (3, 10), (4, 9), (1, 20), (2, 19), (5, 5), (8, 8), (10, 10), (20, 20), (1, 12),
                  (3, 13), (3, 14), (2, 11), (4, 11)]
        report = {}
        for version in check_abort.SHARE_VERSIONS:
            probe = engines.find_probe(version)
            factor, floor = check_abort.BUDGET_FORMULA[version]
            for style in check_abort.SWEEP_STYLES:
                prefix = test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
                nameless = testlib.nameless_font_copy(fontset[style]["ttf"],
                                                      os.path.join(work, f"{version}-{style}.ttf"))[0]
                best_overall = (0.0, "")
                for left_len, right_len in shapes:
                    def make(digits_a, digits_b):
                        return prefix + digits_a + TIMES + digits_b + "="
                    pool = [("9" * left_len, "9" * right_len)]
                    for _index in range(150):
                        weights = source.choice(["0123456789", "9", "89", "09", "19", "5679"])
                        pool.append(("".join(source.choice(weights) for _ in range(left_len)),
                                     "".join(source.choice(weights) for _ in range(right_len))))
                    pool = [(first if first[0] != "0" else "1" + first[1:], second if second[0] != "0" else "1" + second[1:])
                            for first, second in pool]
                    scored = []
                    for _round in range(rounds):
                        texts = [make(*pair) for pair in pool]
                        rows = engines.run_probe(probe, nameless, [(text, engines.UNLIMITED) for text in texts])
                        scored = sorted(((100.0 * ops / max(factor * len(text), floor), pair)
                                         for pair, text, (_ok, ops, _n, _c) in zip(pool, texts, rows)), reverse=True)
                        elite = [pair for _share, pair in scored[:25]]
                        pool = list(elite)
                        while len(pool) < 150:
                            first, second = list(source.choice(elite)[0]), list(source.choice(elite)[1])
                            for _m in range(source.randint(1, 3)):
                                target = first if source.random() < 0.5 else second
                                position = source.randrange(len(target))
                                target[position] = source.choice("0123456789")
                            first[0] = first[0] if first[0] != "0" else "1"
                            second[0] = second[0] if second[0] != "0" else "1"
                            pool.append(("".join(first), "".join(second)))
                    share, pair = scored[0]
                    if share > best_overall[0]:
                        best_overall = (share, make(*pair))
                    report.setdefault(version, {}).setdefault(style, {})[f"{left_len}x{right_len}"] = [round(share, 3), pair]
                    print(version, style, left_len, right_len, round(share, 3), pair, flush=True)
                print("BEST", version, style, best_overall, flush=True)
        os.makedirs(RESULT_DIR, exist_ok=True)
        with open(os.path.join(RESULT_DIR, "share.json"), "w") as handle:
            json.dump(report, handle, indent=1)
    except Exception as error:
        raise RuntimeError(f"climb_share failed: {error}") from error


def main():
    """Entry point."""
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode")
        parser.add_argument("--samples", type=int, default=24)
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--full", action="store_true")
        parser.add_argument("--rounds", type=int, default=30)
        arguments = parser.parse_args()
        if arguments.mode == "abort":
            run_abort(arguments.samples, arguments.jobs, arguments.full)
        elif arguments.mode == "share":
            climb_share(arguments.rounds)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
