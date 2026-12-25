"""Forced-budget-cut sweep (multiplication corpus) and op-share measurement for the v3.4 checker.

The sweep reuses tests/test_abort_engines.py unchanged (sweep_font, make_tasks, Judge): only its corpus function and
its division-only filter for ss02 are replaced, in the parent and in every worker (initializer).
"""

import argparse
import concurrent.futures
import os
import random
import sys

import check_lib  # noqa: F401  (sets sys.path for the repo's tests)

import test_abort_engines as engines  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

TIMES = "\u00d7"
MINUS = "\u2212"
DIVIDE = "\u00f7"
VERSIONS = ("2.6.4", "3.4.0", "11.0.0", "14.2.1", "15.2.0")
SWEEP_STYLES = ("Regular", "Strict")
STATE_FAILURES = ("MISLEADING", "FALSE_MARK")
# (ops per glyph factor, minimum) of the engines' max_ops budget, as in the earlier op-share scripts.
BUDGET_FORMULA = {"2.6.4": (64, 1024), "3.4.0": (1024, 16384), "11.0.0": (1024, 16384),
                  "14.2.1": (4096, 65536), "15.2.0": (65536, 524288)}
SHARE_VERSIONS = ("14.2.1", "2.6.4")
_WORK_DIR = None


def mul_corpus(max_digits, boundary_mode, tier1_digits=None, qmark=False):
    """Return the multiplication-heavy abort corpus (about 40 lines), every expression behind the style's prefix.

    Args:
        max_digits: N (operand width of the font).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        tier1_digits: unused (kept for the signature of test_abort_engines.corpus).
        qmark: unused (the corpus has its own `=?` line).
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        width = int(max_digits)
        longest = "9" * width
        power = "1" + "0" * (width - 1)
        ones = "1" * width
        mixed_left = ("12345678901234567890" * 2)[:width]
        mixed_right = ("98765432109876543210" * 2)[:width]
        bodies = ["1\u00d71=", "9\u00d79=", "9*9=", "12\u00d734=", "999\u00d799999999999=", "99999999999\u00d7999=",
                  f"{longest}\u00d7{longest}=", f"{longest}*{longest}=", f"1\u00d7{longest}=", f"{longest}\u00d71=",
                  f"1\u00d7{'7' * width}=", f"{'7' * width}\u00d71=", f"{ones}\u00d7{ones}=", f"{power}\u00d7{power}=",
                  f"{mixed_left}\u00d7{mixed_right}=", f"{longest}\u00d7{power}=", "0\u00d70=", "007\u00d78=",
                  f"{'9' * (width + 1)}\u00d71=", f"1\u00d7{'9' * (width + 1)}=", f"{'9' * (width + 1)}\u00d7{'9' * (width + 1)}=",
                  "3\u00d74\u00d75=", "1.5\u00d72=", "12\u00d734=?", "9999\u00d79999=", "123456789\u00d7987654321=",
                  "50\u00d750="]
        lines = [prefix + body for body in bodies]
        lines.append(" ".join(prefix + body for body in ["9\u00d79="] * 3))
        lines.append(" ".join(prefix + body for body in ["99\u00d799=", "12+34=", "7*8=", f"6{MINUS}9=", "17/5="]))
        lines.append(" ".join(prefix + body for body in ["12\u00d734=", f"9{DIVIDE}2=", "5\u00d75=", "100\u00d7100=",
                                                         "1\u00d71=", "999\u00d7999="]))
        lines.append(f"{prefix}{longest}\u00d7{longest}= {prefix}{'9' * 11}+1= {prefix}17/5=")
        lines.append(f"{prefix}{power}\u00d7{power}= {prefix}2-3= {prefix}99*99=")
        lines.append(" ".join(prefix + "9\u00d79=" for _ in range(6)))
        lines.append(" ".join(prefix + f"{'9' * size}\u00d7{'9' * size}=" for size in (2, 4, 6, 8)))
        lines.append(f"Total: {prefix}12\u00d734= and {prefix}5*6= done.")
        lines.append(prefix + longest + "\u00d7" + longest + "=\u00a0" + prefix + "9\u00d79=")
        return lines
    except Exception as error:
        raise RuntimeError(f"mul_corpus failed: {error}") from error


def accept_every_line(text):
    """Stand-in for test_harfbuzz.is_division_line: the ss02 sweep covers every corpus line.

    Args:
        text: corpus line.
    """
    try:
        return True
    except Exception as error:
        raise RuntimeError(f"accept_every_line failed: {error}") from error


def init_worker(work_dir):
    """Worker initializer: point the sweep at the multiplication corpus and make ss02 sweep every line.

    Args:
        work_dir: directory for the probe case files.
    """
    try:
        engines.WORK_DIR = work_dir
        engines.corpus = mul_corpus
        test_harfbuzz.is_division_line = accept_every_line
    except Exception as error:
        raise RuntimeError(f"init_worker failed: {error}") from error


def run_sweep_task(task):
    """Worker: one sweep_font task.

    Args:
        task: a test_abort_engines task dict (plus the tag key, ignored by sweep_font).
    """
    try:
        return engines.sweep_font(task)
    except Exception as error:
        raise RuntimeError(f"run_sweep_task failed: {error}") from error


def build_tasks(tag, fontset, versions, samples, work_dir):
    """Return the sweep tasks of one font set (every style, plain and ss02, every version).

    Args:
        tag: "candidate" or "baseline".
        fontset: {style: {ttf, display, glyph_ids}}.
        versions: HarfBuzz versions.
        samples: budgets sampled per lookup.
        work_dir: base work directory.
    """
    try:
        tasks, skipped = [], set()
        for style in SWEEP_STYLES:
            paths = fontset[style]
            engines.WORK_DIR = os.path.join(work_dir, tag, style)
            os.makedirs(engines.WORK_DIR, exist_ok=True)
            arguments = argparse.Namespace(control=False, font=paths["ttf"], display=paths["display"],
                                           boundary=test_harfbuzz.STYLE_BOUNDARY[style], versions=",".join(versions),
                                           samples=samples, full=False, styles=style)
            made, missing = engines.make_tasks(arguments)
            skipped.update(missing)
            for task in made:
                task["label"] = f"{tag}-{style}"
                task["tag"] = tag
                task["style"] = style
                tasks.append(task)
        return tasks, sorted(skipped)
    except Exception as error:
        raise RuntimeError(f"build_tasks({tag}) failed: {error}") from error


def run_abort(candidate, baseline, versions, samples, jobs, work_dir, log):
    """Run the sweep on both font sets and return the per-sweep rows.

    Args:
        candidate: candidate font set.
        baseline: baseline font set.
        versions: HarfBuzz versions.
        samples: budgets sampled per lookup.
        jobs: worker processes.
        work_dir: base work directory.
        log: callable taking a message.
    """
    try:
        os.makedirs(work_dir, exist_ok=True)
        tasks, skipped = [], []
        for tag, fontset in (("candidate", candidate), ("baseline", baseline)):
            made, missing = build_tasks(tag, fontset, versions, samples, work_dir)
            tasks += made
            skipped += missing
        log(f"abort sweep: {len(tasks)} tasks, skipped versions {sorted(set(skipped))}")
        cases_dir = os.path.join(work_dir, "cases")
        os.makedirs(cases_dir, exist_ok=True)
        rows = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs, initializer=init_worker,
                                                    initargs=(cases_dir,)) as pool:
            futures = {pool.submit(run_sweep_task, task): task for task in tasks}
            for future in concurrent.futures.as_completed(futures):
                task = futures[future]
                summary = future.result()
                states = summary.get("qmark_states", {})
                row = {"tag": task["tag"], "version": task["version"], "style": task["style"],
                       "features": task.get("features") or "plain", "totals": summary["totals"],
                       "shapings": sum(summary["totals"].values()),
                       "misleading": states.get("MISLEADING", 0), "false_mark": states.get("FALSE_MARK", 0),
                       "qmark_states": states, "problems": summary["problems"][:12],
                       "problem_count": len(summary["problems"]),
                       "lookup_hits": summary["lookup_hits"],
                       "lines": [{"text": entry["text"], "cost": entry["cost"], "counts": entry["counts"]}
                                 for entry in summary["lines"]]}
                rows.append(row)
                log(f"  done {row['tag']} {row['version']} {row['style']} {row['features']}: "
                    f"{row['shapings']} shapings WRONG {row['totals'].get('WRONG', 0)} "
                    f"MISLEADING {row['misleading']} FALSE_MARK {row['false_mark']} problems {row['problem_count']}")
        return rows, sorted(set(skipped))
    except Exception as error:
        raise RuntimeError(f"run_abort failed: {error}") from error


def share_lines():
    """Return [(digits left, digits right, line)] for the op-share scan of multiplication lines.

    Every width pair 1..20 x 1..20 with nines, ones x nines, nines x ones, ones, and two random operands, plus the
    hand-picked worst case of the earlier measurement.
    """
    try:
        source = random.Random(5)
        lines = []
        for left in range(1, 21):
            for right in range(1, 21):
                lines.append((left, right, "9" * left + TIMES + "9" * right + "="))
                lines.append((left, right, "1" * left + TIMES + "9" * right + "="))
                lines.append((left, right, "9" * left + TIMES + "1" * right + "="))
                lines.append((left, right, "1" * left + TIMES + "1" * right + "="))
                for _index in range(2):
                    first = str(source.randint(1, 9)) + "".join(source.choice("0123456789") for _ in range(left - 1))
                    second = str(source.randint(1, 9)) + "".join(source.choice("0123456789") for _ in range(right - 1))
                    lines.append((left, right, first + TIMES + second + "="))
        lines.append((3, 11, "999" + TIMES + "99999999999="))
        lines.append((3, 11, "999*99999999999="))
        return lines
    except Exception as error:
        raise RuntimeError(f"share_lines failed: {error}") from error


def measure_share(fontset, work_dir, log):
    """Return {version: {style: {worst share %, ops, line, top 5}}} for one font set (MEASURED).

    share = ops used by an unlimited shaping / the engine's max_ops budget for that line length.

    Args:
        fontset: {style: {ttf, display, glyph_ids}}.
        work_dir: scratch directory for nameless font copies and case files.
        log: callable taking a message.
    """
    try:
        os.makedirs(work_dir, exist_ok=True)
        engines.WORK_DIR = work_dir
        lines = share_lines()
        result = {}
        for version in SHARE_VERSIONS:
            probe = engines.find_probe(version)
            factor, floor = BUDGET_FORMULA[version]
            result[version] = {}
            for style in SWEEP_STYLES:
                prefix = test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
                nameless = testlib.nameless_font_copy(fontset[style]["ttf"],
                                                      os.path.join(work_dir, f"{version}-{style}.ttf"))[0]
                texts = [prefix + text for _l, _r, text in lines]
                rows = engines.run_probe(probe, nameless, [(text, engines.UNLIMITED) for text in texts])
                ranked = sorted(((100.0 * ops / max(factor * len(text), floor), ops, text)
                                 for text, (_ok, ops, _n, _c) in zip(texts, rows)), reverse=True)
                result[version][style] = {"worst_percent": ranked[0][0], "worst_ops": ranked[0][1],
                                          "worst_line": ranked[0][2],
                                          "top5": [(round(share, 2), ops, text) for share, ops, text in ranked[:5]],
                                          "reference_line": next((round(share, 2) for share, _o, text in ranked
                                                                  if text == prefix + "999" + TIMES + "99999999999="),
                                                                 None)}
                log(f"  share {version} {style}: worst {ranked[0][0]:.2f}% {ranked[0][2]!r}")
        return result
    except Exception as error:
        raise RuntimeError(f"measure_share failed: {error}") from error
