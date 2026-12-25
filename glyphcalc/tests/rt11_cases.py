#!/usr/bin/env python3
"""RT11: red-team attacks on the v3.4 row-ripple multiplication grid.

Compares every line's visible signature on the candidate (v3.4) and the baseline (v3.3), classifies both against the
Oracle, and checks any digit-only result against Python's exact integer product.

Usage: rt11_cases.py ATTACK [--jobs N]   (ATTACK: long, edge, mixed, all)
Helpers come from the mulplan checker (check_lib.py), found through RT11_CHECK_DIR.
Labels: MEASURED = run on this machine.
"""

import concurrent.futures
import itertools
import json
import os
import tempfile
import random
import sys

CHECK_DIR = os.environ.get("RT11_CHECK_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                                  "research", "artifacts", "v3.4", "check"))
SCRATCH = os.environ.get("GLYPHCALC_SCRATCH", os.path.join(tempfile.gettempdir(), "glyphcalc-rt11"))
REPO = os.path.join(SCRATCH)
sys.path.insert(0, CHECK_DIR)

import check_lib  # noqa: E402

CAND_DIR = os.path.join(SCRATCH, "stage", "candidate")
BASE_DIR = os.path.join(SCRATCH, "stage", "baseline")
OPERATORS = ("*", "\u00d7")
STYLE_NAMES = ("Regular", "Strict")
FEATURES = ("plain", "ss02")
SEED = 11034
RESULT_DIR = os.path.join(SCRATCH, "results")
WRONG_KEY = "PRODUCT_WRONG"


def stage():
    """Stage candidate (worktree fonts) and baseline (v3.3 tag) font sets."""
    try:
        paths = {style: os.path.join(REPO, "glyphcalc", "fonts", f"GlyphCalc-{style}.ttf") for style in check_lib.STYLES}
        check_lib.stage_fontset(paths, CAND_DIR)
        check_lib.extract_baseline("v3.3", BASE_DIR)
    except Exception as error:
        raise RuntimeError(f"stage failed: {error}") from error


def patterns(length, source):
    """Return {name: digit string} of adversarial operands of the given length.

    Args:
        length: digit count.
        source: random.Random.
    """
    try:
        result = {"nines": "9" * length, "one0": "1" + "0" * (length - 1), "alt90": ("90" * length)[:length],
                  "alt91": ("91" * length)[:length], "alt09": "9" + ("09" * length)[:length - 1],
                  "fives": "5" * length, "one01": ("1" + "0" * (length - 2) + "1") if length > 1 else "1",
                  "eights": "8" * length, "ones": "1" * length, "ninesL": ("9" * (length - 1) + "1") if length > 1 else "9",
                  "rand": check_lib.random_digits(source, length)}
        return result
    except Exception as error:
        raise RuntimeError(f"patterns failed: {error}") from error


def long_lines(prefix, max_len, source):
    """Return lines of adversarial operand pairs for all length pairs up to max_len.

    Args:
        prefix: sentinel prefix.
        max_len: longest operand.
        source: random.Random.
    """
    try:
        pairs = [("nines", "nines"), ("nines", "one0"), ("one0", "nines"), ("alt90", "nines"), ("nines", "alt90"),
                 ("alt90", "alt90"), ("alt91", "alt09"), ("fives", "eights"), ("one01", "ninesL"), ("ones", "nines"),
                 ("rand", "rand"), ("rand", "nines"), ("nines", "rand"), ("alt09", "alt09"), ("one0", "one0")]
        lines = []
        for left_len in range(1, max_len + 1):
            for right_len in range(1, max_len + 1):
                left_set = patterns(left_len, source)
                right_set = patterns(right_len, source)
                for left_name, right_name in pairs:
                    lines.append((prefix, left_set[left_name], right_set[right_name]))
        return lines
    except Exception as error:
        raise RuntimeError(f"long_lines failed: {error}") from error


def check_product(seen, text, left, right):
    """Return True when a digit-only result differs from the exact product (a wrong visible number).

    Args:
        seen: decoded visible text of the whole line.
        text: input line.
        left: left operand text.
        right: right operand text.
    """
    try:
        if not seen.startswith(text):
            return False
        tail = seen[len(text):].strip()
        if not tail:
            return False
        if tail.isdigit():
            return tail != str(int(left) * int(right))
        return False
    except Exception as error:
        raise RuntimeError(f"check_product failed: {error}") from error


def run_task(task):
    """Worker: one batch of (prefix, left, right) triples for one style, operator and feature.

    Args:
        task: dict with style, feature, operator, triples, group.
    """
    try:
        context = check_lib.get_context(task["style"], check_lib.fontset_in(CAND_DIR)[task["style"]],
                                        check_lib.fontset_in(BASE_DIR)[task["style"]])
        features = check_lib.FEATURE_SETS[task["feature"]]
        oracle = context.oracles[task["feature"]]
        out = {"lines": 0, "diff": 0, "wrong": 0, "oracle": {}, "examples": [], "dead": 0, "numeric": 0}
        for prefix, left, right in task["triples"]:
            text = f"{prefix}{left}{task['operator']}{right}="
            out["lines"] += 1
            csig, cids, cclu = context.candidate.shape(text, features)
            bsig, bids, bclu = context.baseline.shape(text, features)
            seen = context.decode(context.candidate, context.candidate_display, cids, cclu, text)
            if csig != bsig:
                out["diff"] += 1
                if len(out["examples"]) < 20:
                    out["examples"].append({"kind": "diff", "text": text, "style": task["style"], "feature": task["feature"],
                                            "cand": seen[:200]})
            if check_product(seen, text, left, right):
                out["wrong"] += 1
                if len(out["examples"]) < 20:
                    out["examples"].append({"kind": WRONG_KEY, "text": text, "style": task["style"],
                                            "feature": task["feature"], "seen": seen[:200]})
            tail = seen[len(text):].strip() if seen.startswith(text) else None
            if tail is not None and tail.isdigit():
                out["numeric"] += 1
            else:
                out["dead"] += 1
            outcome = check_lib.test_abort_safety.classify(seen, text, oracle)
            out["oracle"][outcome] = out["oracle"].get(outcome, 0) + 1
            if outcome != check_lib.test_abort_safety.OUTCOME_CORRECT and len(out["examples"]) < 20:
                out["examples"].append({"kind": "oracle:" + outcome, "text": text, "style": task["style"],
                                        "feature": task["feature"], "seen": seen[:200]})
        return out
    except Exception as error:
        raise RuntimeError(f"run_task failed: {error}") from error


def merge(results):
    """Sum worker results.

    Args:
        results: list of dicts.
    """
    try:
        total = {"lines": 0, "diff": 0, "wrong": 0, "oracle": {}, "examples": [], "dead": 0, "numeric": 0}
        for item in results:
            for key in ("lines", "diff", "wrong", "dead", "numeric"):
                total[key] += item[key]
            for key, value in item["oracle"].items():
                total["oracle"][key] = total["oracle"].get(key, 0) + value
            total["examples"].extend(item["examples"])
        total["examples"] = total["examples"][:30]
        return total
    except Exception as error:
        raise RuntimeError(f"merge failed: {error}") from error


def build_tasks(group, triples_by_style, batch=400):
    """Split triples into worker tasks over styles, operators and features.

    Args:
        group: name.
        triples_by_style: {style: [(prefix, left, right)]}.
        batch: triples per task.
    """
    try:
        tasks = []
        for style in STYLE_NAMES:
            triples = triples_by_style[style]
            for operator, feature in itertools.product(OPERATORS, FEATURES):
                for start in range(0, len(triples), batch):
                    tasks.append({"group": group, "style": style, "operator": operator, "feature": feature,
                                  "triples": triples[start:start + batch]})
        return tasks
    except Exception as error:
        raise RuntimeError(f"build_tasks failed: {error}") from error


def run_group(group, triples_by_style, jobs):
    """Run a group and write its result JSON.

    Args:
        group: name.
        triples_by_style: triples per style.
        jobs: worker count.
    """
    try:
        tasks = build_tasks(group, triples_by_style)
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
            merged = merge(list(pool.map(run_task, tasks)))
        os.makedirs(RESULT_DIR, exist_ok=True)
        with open(os.path.join(RESULT_DIR, f"{group}.json"), "w") as handle:
            json.dump(merged, handle, indent=1)
        print(group, json.dumps({key: value for key, value in merged.items() if key != "examples"}), flush=True)
        for example in merged["examples"][:8]:
            print("  ", example, flush=True)
        return merged
    except Exception as error:
        raise RuntimeError(f"run_group({group}) failed: {error}") from error


def group_long(max_len):
    """Triples of the long-operand attack per style.

    Args:
        max_len: longest operand.
    """
    try:
        source = random.Random(SEED)
        result = {}
        for style in STYLE_NAMES:
            prefix = "=" if style == "Strict" else ""
            result[style] = long_lines(prefix, max_len, source)
        return result
    except Exception as error:
        raise RuntimeError(f"group_long failed: {error}") from error


def group_zero_lead():
    """Triples with leading zeros, zeros and lone digits."""
    try:
        source = random.Random(SEED + 1)
        result = {}
        for style in STYLE_NAMES:
            prefix = "=" if style == "Strict" else ""
            triples = []
            for zeros in range(1, 22):
                for length in (1, 2, 5, 10, 19, 20):
                    other = check_lib.random_digits(source, length)
                    triples.append((prefix, "0" * zeros + other, other))
                    triples.append((prefix, other, "0" * zeros + other))
                    triples.append((prefix, "0" * zeros, other))
                    triples.append((prefix, other, "0" * zeros))
                    triples.append((prefix, "0" * zeros + "9" * length, "0" * zeros + "9" * length))
            result[style] = triples
        return result
    except Exception as error:
        raise RuntimeError(f"group_zero_lead failed: {error}") from error


def group_random(count):
    """Random lengths 1..23, random digits, zero-heavy and nine-heavy mixes.

    Args:
        count: triples per style.
    """
    try:
        source = random.Random(SEED + 2)
        result = {}
        for style in STYLE_NAMES:
            prefix = "=" if style == "Strict" else ""
            triples = []
            for _index in range(count):
                weights = source.choice(["0123456789", "09", "9", "0019", "5", "8999", "1"])
                left = "".join(source.choice(weights) for _ in range(source.randint(1, 23)))
                right = "".join(source.choice(weights) for _ in range(source.randint(1, 23)))
                triples.append((prefix, left or "9", right or "9"))
            result[style] = triples
        return result
    except Exception as error:
        raise RuntimeError(f"group_random failed: {error}") from error


def main():
    """Entry point."""
    try:
        attack = sys.argv[1] if len(sys.argv) > 1 else "all"
        jobs = 3
        if "--jobs" in sys.argv:
            jobs = int(sys.argv[sys.argv.index("--jobs") + 1])
        if attack == "stage":
            stage()
            return
        if attack in ("long", "all"):
            run_group("long", group_long(int(os.environ.get("RT11_MAXLEN", "23"))), jobs)
        if attack in ("zero", "all"):
            run_group("zero", group_zero_lead(), jobs)
        if attack in ("random", "all"):
            run_group("random", group_random(int(os.environ.get("RT11_RANDOM", "20000"))), jobs)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
