#!/usr/bin/env python3
"""Independent checker for GlyphCalc v3.4's multiplication (row-ripple MUL_CSA / MUL_CARRY): is the output a reader
sees IDENTICAL to the baseline (v3.3)?

Stages (--stages, default all, in this order):
    setup      extract the baseline from git (`git show TAG:...`, read-only) and stage the candidate
    negative   negative controls: a font with two result digits' outlines swapped and a display map with two digits'
               texts swapped must be caught; the v3.2 tag on division lines is reported
    visible    visible-signature comparison candidate vs baseline (exhaustive A x B, random, special groups) and
               the exact-product / Oracle check of the candidate
    abort      forced budget cuts on HarfBuzz 2.6.4 / 3.4.0 / 11.0.0 / 14.2.1 / 15.2.0 (test_abort_engines.py's sweep
               with a multiplication corpus), candidate and baseline
    ops        worst op share of multiplication lines on 14.2.1 and 2.6.4
    speed      median of interleaved in-process runs
    report     write report.md from the stage results

Usage:
    check_mul.py --selftest --baseline v3.3                       (candidate = the baseline itself)
    check_mul.py --candidate-dir DIR --baseline v3.3              (DIR holds GlyphCalc-<style>.ttf, maybe under
                                                                   fonts/ or build/)
    check_mul.py --candidate-file candidate.txt --wait            (poll every 2 minutes, up to 100 minutes)

Labels in the report: MEASURED = run on this machine, ESTIMATE = argued.
"""

import argparse
import concurrent.futures
import json
import os
import shutil
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import check_lib  # noqa: E402
import check_abort  # noqa: E402
import uharfbuzz  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

import testlib  # noqa: E402

STAGES = ("setup", "negative", "visible", "abort", "ops", "speed", "report")
DEFAULT_CANDIDATE_FILE = "candidate.txt"  # a file listing the candidate TTF paths, one per line
POLL_SECONDS = 120
POLL_LIMIT_SECONDS = 100 * 60
JOBS_MAX = 4
SHARD_COUNT = 10
RANDOM_CHUNK = 2500
SPEED_REPEAT = 301
SPEED_SHAPES = ((1, 1), (4, 4), (9, 9), (20, 20), (20, 1), (1, 20))
DIGIT_CYCLE = "7391846205" * 3
SWAP_DIGITS = ("3", "8")
NEGATIVE_LINES = 3000


def log(message):
    """Print a timestamped progress line.

    Args:
        message: text.
    """
    try:
        print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)
    except Exception as error:
        raise RuntimeError(f"log failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--candidate-dir", default=None)
        parser.add_argument("--candidate-file", default=None, help="text file listing candidate TTF paths")
        parser.add_argument("--selftest", action="store_true", help="candidate = baseline")
        parser.add_argument("--baseline", default="v3.3")
        parser.add_argument("--stages", default=",".join(STAGES))
        parser.add_argument("--run", default=None, help="results subdirectory (default selftest / candidate)")
        parser.add_argument("--jobs", type=int, default=JOBS_MAX)
        parser.add_argument("--exhaustive-step", type=int, default=1, help="use every N-th A (1 = all 1,000)")
        parser.add_argument("--random-lines", type=int, default=50000)
        parser.add_argument("--samples", type=int, default=24)
        parser.add_argument("--versions", default=",".join(check_abort.VERSIONS))
        parser.add_argument("--speed-repeat", type=int, default=SPEED_REPEAT)
        parser.add_argument("--wait", action="store_true", help="poll for --candidate-file")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def read_candidate_file(path):
    """Return {style: ttf path} from a candidate.txt (one TTF path per line, or a directory line).

    Args:
        path: the text file.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            entries = [line.strip() for line in handle if line.strip() and not line.strip().startswith("#")]
        found = {}
        for entry in entries:
            if os.path.isdir(entry):
                found.update(find_ttfs_in(entry))
            else:
                for style in check_lib.STYLES:
                    if f"GlyphCalc-{style}." in os.path.basename(entry) and entry.endswith(".ttf"):
                        found[style] = entry
        return found
    except Exception as error:
        raise RuntimeError(f"read_candidate_file({path}) failed: {error}") from error


def find_ttfs_in(directory):
    """Return {style: ttf path} for a candidate directory (the TTFs may sit in fonts/ or build/ below it).

    Args:
        directory: candidate directory.
    """
    try:
        found = {}
        for style in check_lib.STYLES:
            name = check_lib.FONT_PATTERN.format(style=style)
            for sub in ("", "fonts", "build", "glyphcalc/fonts"):
                path = os.path.join(directory, sub, name)
                if os.path.exists(path):
                    found[style] = path
                    break
        return found
    except Exception as error:
        raise RuntimeError(f"find_ttfs_in({directory}) failed: {error}") from error


def wait_for_candidate(path):
    """Poll for the candidate file every 2 minutes for up to 100 minutes; return its TTF map.

    Args:
        path: candidate.txt path.
    """
    try:
        started = time.time()
        while True:
            if os.path.exists(path):
                found = read_candidate_file(path)
                if found and all(os.path.exists(ttf) for ttf in found.values()):
                    return found
            if time.time() - started > POLL_LIMIT_SECONDS:
                raise RuntimeError(f"no candidate in {path} after {POLL_LIMIT_SECONDS // 60} minutes")
            log(f"waiting for {path} ...")
            time.sleep(POLL_SECONDS)
    except Exception as error:
        raise RuntimeError(f"wait_for_candidate failed: {error}") from error


def save_json(path, data):
    """Write a JSON result file.

    Args:
        path: destination.
        data: JSON-able value.
    """
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1, ensure_ascii=False, default=str)
    except Exception as error:
        raise RuntimeError(f"save_json({path}) failed: {error}") from error


def load_json(path):
    """Read a JSON result file (None when missing).

    Args:
        path: source.
    """
    try:
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as error:
        raise RuntimeError(f"load_json({path}) failed: {error}") from error


def make_visible_tasks(candidate, baseline, step, random_lines, only_features=None):
    """Return the visible-signature tasks.

    Args:
        candidate: candidate font set.
        baseline: baseline font set.
        step: use every step-th A in the exhaustive grid.
        random_lines: size of the random set.
        only_features: restrict the feature sets (None: all).
    """
    try:
        tasks = []
        styles = [style for style in check_lib.STYLES if style in candidate and style in baseline]
        features = [name for name in check_lib.FEATURE_SETS if only_features is None or name in only_features]

        def base(style, kind, feature):
            """Return the common task fields."""
            try:
                return {"kind": kind, "style": style, "feature": feature, "candidate": candidate[style],
                        "baseline": baseline[style]}
            except Exception as error:
                raise RuntimeError(f"base failed: {error}") from error

        for style in styles:
            if style in check_lib.EXHAUSTIVE_STYLES:
                for feature in ("plain", "ss02"):
                    if feature not in features:
                        continue
                    for operator in check_lib.MUL_OPERATORS:
                        for shard in range(SHARD_COUNT):
                            task = base(style, "exhaustive", feature)
                            task.update({"operator": operator, "a_start": shard * 1000 // SHARD_COUNT,
                                         "a_stop": (shard + 1) * 1000 // SHARD_COUNT, "a_step": step,
                                         "group": f"exhaustive {operator}"})
                            tasks.append(task)
            for feature in features:
                chunks = max(1, random_lines // RANDOM_CHUNK)
                for chunk in range(chunks):
                    task = base(style, "random", feature)
                    task.update({"chunk": chunk, "chunk_size": min(RANDOM_CHUNK, random_lines), "group": "random"})
                    tasks.append(task)
                task = base(style, "special", feature)
                task["group"] = "special"
                tasks.append(task)
        return tasks
    except Exception as error:
        raise RuntimeError(f"make_visible_tasks failed: {error}") from error


def run_pool(tasks, jobs, label):
    """Run visible tasks on a process pool; return the list of (task, summary).

    Args:
        tasks: task dicts.
        jobs: workers (capped at 4).
        label: progress label.
    """
    try:
        results = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(jobs, JOBS_MAX)) as pool:
            futures = {pool.submit(check_lib.run_visible_task, task): task for task in tasks}
            for count, future in enumerate(concurrent.futures.as_completed(futures), 1):
                task = futures[future]
                summary = future.result()
                results.append((task, summary))
                if count % 10 == 0 or count == len(tasks):
                    log(f"  {label}: {count}/{len(tasks)} tasks, differences so far "
                        f"{sum(item[1]['differences'] for item in results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"run_pool failed: {error}") from error


def aggregate(results):
    """Group (task, summary) pairs by (group, style, feature) and merge each group.

    Args:
        results: list of (task, summary).
    """
    try:
        grouped = {}
        for task, summary in results:
            key = (task["group"], task["style"], task["feature"])
            grouped.setdefault(key, []).append(summary)
        rows = []
        for key in sorted(grouped):
            merged = check_lib.merge_summaries(grouped[key])
            merged.update({"group": key[0], "style": key[1], "feature": key[2]})
            rows.append(merged)
        # the special groups are merged across their sub-groups by compare_lines' own labels in examples
        return rows
    except Exception as error:
        raise RuntimeError(f"aggregate failed: {error}") from error


def stage_visible(candidate, baseline, arguments, out_path, only_features=None):
    """Run the visible-signature stage and save its rows.

    Args:
        candidate: candidate font set.
        baseline: baseline font set.
        arguments: parsed arguments.
        out_path: JSON destination.
        only_features: restrict the feature sets.
    """
    try:
        tasks = make_visible_tasks(candidate, baseline, arguments.exhaustive_step, arguments.random_lines,
                                   only_features)
        log(f"visible: {len(tasks)} tasks")
        started = time.time()
        rows = aggregate(run_pool(tasks, arguments.jobs, "visible"))
        data = {"rows": rows, "seconds": round(time.time() - started, 1), "exhaustive_step": arguments.exhaustive_step,
                "random_lines": arguments.random_lines}
        save_json(out_path, data)
        total = sum(row["differences"] for row in rows)
        log(f"visible: {sum(row['lines'] for row in rows)} lines, {total} visible differences, "
            f"{sum(row['product_wrong'] for row in rows)} wrong products")
        return data
    except Exception as error:
        raise RuntimeError(f"stage_visible failed: {error}") from error


def result_glyph_for_digit(display_path, digit_text):
    """Return the name of a result glyph that the display map decodes to a digit.

    Args:
        display_path: display map path.
        digit_text: "3" or "8".
    """
    try:
        with open(display_path, encoding="utf-8") as handle:
            payload = json.load(handle)
        results = set(payload.get("result_glyphs", ()))
        for name in sorted(results, key=lambda glyph: (not glyph.startswith("res"), glyph)):
            if payload["display"].get(name) == digit_text:
                return name
        raise RuntimeError(f"no result glyph shows {digit_text!r}")
    except Exception as error:
        raise RuntimeError(f"result_glyph_for_digit failed: {error}") from error


def make_mutants(baseline, target_dir):
    """Write the negative-control font sets: swapped outlines, and swapped display texts.

    Args:
        baseline: the baseline font set.
        target_dir: directory for the mutants.
    """
    try:
        outline_dir = os.path.join(target_dir, "outline-swap")
        display_dir = os.path.join(target_dir, "display-swap")
        for directory in (outline_dir, display_dir):
            if os.path.isdir(directory):
                shutil.rmtree(directory)
            os.makedirs(directory)
        for style in ("Regular", "Strict"):
            paths = baseline[style]
            name_a = result_glyph_for_digit(paths["display"], SWAP_DIGITS[0])
            name_b = result_glyph_for_digit(paths["display"], SWAP_DIGITS[1])
            id_names = check_lib.constants.load_glyph_id_names(paths["ttf"])
            font = TTFont(paths["ttf"])
            order = font.getGlyphOrder()
            glyph_a, glyph_b = order[id_names.index(name_a)], order[id_names.index(name_b)]
            glyf = font["glyf"]
            glyf.glyphs[glyph_a], glyf.glyphs[glyph_b] = glyf.glyphs[glyph_b], glyf.glyphs[glyph_a]
            font.save(os.path.join(outline_dir, check_lib.FONT_PATTERN.format(style=style)))
            for pattern in (check_lib.GLYPH_IDS_PATTERN, check_lib.DISPLAY_PATTERN):
                shutil.copy(os.path.join(os.path.dirname(paths["ttf"]), pattern.format(style=style)), outline_dir)
            shutil.copy(paths["ttf"], os.path.join(display_dir, check_lib.FONT_PATTERN.format(style=style)))
            shutil.copy(paths["glyph_ids"], display_dir)
            with open(paths["display"], encoding="utf-8") as handle:
                payload = json.load(handle)
            texts = payload["display"]
            texts[name_a], texts[name_b] = texts[name_b], texts[name_a]
            with open(os.path.join(display_dir, check_lib.DISPLAY_PATTERN.format(style=style)), "w",
                      encoding="utf-8") as handle:
                json.dump(payload, handle)
        return check_lib.fontset_in(outline_dir), check_lib.fontset_in(display_dir)
    except Exception as error:
        raise RuntimeError(f"make_mutants failed: {error}") from error


def negative_lines(count):
    """Return multiplication lines for the negative control (many contain the swapped digits).

    Args:
        count: number of lines.
    """
    try:
        source = check_lib.random.Random(77)
        lines = []
        for _index in range(count):
            left = check_lib.random_digits(source, source.randint(1, 6))
            right = check_lib.random_digits(source, source.randint(1, 6))
            lines.append(f"{left}{source.choice(check_lib.MUL_OPERATORS)}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"negative_lines failed: {error}") from error


def division_lines(count):
    """Return division lines (A/B and A÷B with 1..20 digit dividends, 1..3 digit divisors).

    Args:
        count: number of lines.
    """
    try:
        source = check_lib.random.Random(78)
        lines = []
        for _index in range(count):
            left = check_lib.random_digits(source, source.randint(1, 20))
            right = check_lib.random_digits(source, source.randint(1, 3))
            lines.append(f"{left}{source.choice(('/', check_lib.DIVIDE))}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"division_lines failed: {error}") from error


def run_lines_control(candidate, baseline, lines, features, label, arguments):
    """Compare a font set against the baseline on explicit lines (Regular and Strict).

    Args:
        candidate: font set under test.
        baseline: baseline font set.
        lines: lines (the strict prefix is added per style).
        features: feature names.
        label: report label.
        arguments: parsed arguments.
    """
    try:
        tasks = []
        for style in ("Regular", "Strict"):
            if style not in candidate or style not in baseline:
                continue
            prefix = check_lib.test_harfbuzz.sentinel_prefix(check_lib.test_harfbuzz.STYLE_BOUNDARY[style])
            for feature in features:
                tasks.append({"kind": "lines", "style": style, "feature": feature, "candidate": candidate[style],
                              "baseline": baseline[style], "lines": [prefix + line for line in lines],
                              "group": label})
        merged = check_lib.merge_summaries([summary for _task, summary in run_pool(tasks, arguments.jobs, label)])
        merged["label"] = label
        return merged
    except Exception as error:
        raise RuntimeError(f"run_lines_control({label}) failed: {error}") from error


def stage_negative(baseline, arguments, run_dir, work_dir):
    """Negative controls: mutated outlines, mutated display texts, and the v3.2 tag on division lines.

    Args:
        baseline: baseline font set.
        arguments: parsed arguments.
        run_dir: results directory.
        work_dir: scratch directory.
    """
    try:
        outline_set, display_set = make_mutants(baseline, os.path.join(work_dir, "mutants"))
        mul_lines = negative_lines(NEGATIVE_LINES)
        controls = {}
        controls["outline-swap"] = run_lines_control(outline_set, baseline, mul_lines, ("plain", "ss02"),
                                                     "outline-swap", arguments)
        controls["display-swap"] = run_lines_control(display_set, baseline, mul_lines, ("plain", "ss02"),
                                                     "display-swap", arguments)
        previous = check_lib.extract_baseline("v3.2", os.path.join(work_dir, "v3.2"))
        previous_set = check_lib.fontset_in(previous)
        controls["v3.2-division"] = run_lines_control(previous_set, baseline, division_lines(NEGATIVE_LINES),
                                                      ("plain", "ss02"), "v3.2-division", arguments)
        controls["v3.2-mul"] = run_lines_control(previous_set, baseline, mul_lines, ("plain",), "v3.2-mul", arguments)
        verdict = {
            "outline-swap caught by signature": controls["outline-swap"]["differences"] > 0,
            "display-swap caught by Oracle": any(key.startswith("candidate/") and not key.endswith("/correct")
                                                 for key in controls["display-swap"]["oracle"]),
            "display-swap signature equal (as expected)": controls["display-swap"]["differences"] == 0,
        }
        data = {"controls": controls, "verdict": verdict}
        save_json(os.path.join(run_dir, "negative.json"), data)
        for name, control in controls.items():
            log(f"negative {name}: {control['lines']} shapings, {control['differences']} signature differences, "
                f"oracle {control['oracle']}")
        log(f"negative verdict: {verdict}")
        return data
    except Exception as error:
        raise RuntimeError(f"stage_negative failed: {error}") from error


def speed_line(left_digits, right_digits):
    """Return a multiplication line with mixed digits.

    Args:
        left_digits: digits of A.
        right_digits: digits of B.
    """
    try:
        return DIGIT_CYCLE[:left_digits] + check_lib.TIMES + DIGIT_CYCLE[::-1][:right_digits] + "="
    except Exception as error:
        raise RuntimeError(f"speed_line failed: {error}") from error


def time_shape(font, text):
    """Shape once on a fresh buffer; return (microseconds, glyph IDs).

    Args:
        font: uharfbuzz Font.
        text: line.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = time.perf_counter()
        uharfbuzz.shape(font, buffer, {})
        elapsed = time.perf_counter() - started
        return elapsed * 1e6, tuple(info.codepoint for info in buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"time_shape failed: {error}") from error


def stage_speed(candidate, baseline, arguments, run_dir):
    """Interleaved in-process timing (Regular, plain features), single process; median per line.

    Args:
        candidate: candidate font set.
        baseline: baseline font set.
        arguments: parsed arguments.
        run_dir: results directory.
    """
    try:
        fonts = {}
        for label, fontset in (("baseline", baseline), ("candidate", candidate)):
            with open(fontset["Regular"]["ttf"], "rb") as handle:
                fonts[label] = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
        rows = []
        for left_digits, right_digits in SPEED_SHAPES:
            text = speed_line(left_digits, right_digits)
            samples = {"baseline": [], "candidate": []}
            outputs = {}
            for _warm in range(5):
                for label in samples:
                    time_shape(fonts[label], text)
            for round_index in range(arguments.speed_repeat):
                order = ("baseline", "candidate") if round_index % 2 == 0 else ("candidate", "baseline")
                for label in order:
                    microseconds, glyphs = time_shape(fonts[label], text)
                    samples[label].append(microseconds)
                    outputs[label] = glyphs
            base_median = statistics.median(samples["baseline"])
            cand_median = statistics.median(samples["candidate"])
            rows.append({"line": text, "shape": f"{left_digits}x{right_digits}", "baseline_us": round(base_median, 1),
                         "candidate_us": round(cand_median, 1),
                         "change_percent": round(100.0 * (cand_median - base_median) / base_median, 1),
                         "glyph_counts": {label: len(glyphs) for label, glyphs in outputs.items()},
                         "runs": arguments.speed_repeat})
            log(f"speed {rows[-1]['shape']}: baseline {rows[-1]['baseline_us']} us, candidate "
                f"{rows[-1]['candidate_us']} us ({rows[-1]['change_percent']:+.1f}%)")
        data = {"rows": rows, "load_note": "machine shared with other agents; fonts interleaved run by run"}
        save_json(os.path.join(run_dir, "speed.json"), data)
        return data
    except Exception as error:
        raise RuntimeError(f"stage_speed failed: {error}") from error


def table(headers, rows):
    """Return a markdown table.

    Args:
        headers: column titles.
        rows: list of row lists.
    """
    try:
        lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
        lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
        return "\n".join(lines)
    except Exception as error:
        raise RuntimeError(f"table failed: {error}") from error


def noncorrect(oracle, who):
    """Return the number of non-correct oracle outcomes of one font.

    Args:
        oracle: {"who/outcome": count}.
        who: "candidate" or "baseline".
    """
    try:
        return sum(count for key, count in oracle.items() if key.startswith(who + "/") and not key.endswith("/correct"))
    except Exception as error:
        raise RuntimeError(f"noncorrect failed: {error}") from error


def report_run(run_dir, title):
    """Return the markdown sections of one run directory.

    Args:
        run_dir: results directory.
        title: heading of the run.
    """
    try:
        out = [f"## {title}\n"]
        visible = load_json(os.path.join(run_dir, "visible.json"))
        if visible:
            out.append(f"### Visible signature and product check (MEASURED, {visible['seconds']} s, exhaustive step "
                       f"{visible['exhaustive_step']}, random lines {visible['random_lines']})\n")
            rows = []
            for row in visible["rows"]:
                rows.append([row["group"], row["style"], row["feature"], row["lines"], row["differences"],
                             f"{row['product_wrong']}/{row['product_checked']}" if row["product_checked"] else "-",
                             noncorrect(row["oracle"], "candidate"), noncorrect(row["oracle"], "baseline")])
            out.append(table(["group", "style", "features", "lines", "signature differences", "wrong products",
                              "oracle not-correct (cand)", "oracle not-correct (base)"], rows))
            examples = [example for row in visible["rows"] for example in row["difference_examples"]]
            out.append(f"\nDifferences: {sum(row['differences'] for row in visible['rows'])}. "
                       f"Wrong products: {sum(row['product_wrong'] for row in visible['rows'])}.\n")
            for example in examples[:25]:
                out.append(f"- DIFF `{example['text']!r}` features={example['features']} style={example['style']}: "
                           f"candidate `{example['candidate']}` vs baseline `{example['baseline']}`")
            special = {}
            for row in visible["rows"]:
                if row["group"] == "special":
                    for key, count in row.get("groups", {}).items():
                        special[key] = special.get(key, 0) + count
            if special:
                out.append(f"\nSpecial groups (lines shaped over all styles and feature sets): {special}\n")
            for row in visible["rows"]:
                for example in row["product_examples"][:5] + row["oracle_examples"][:5]:
                    out.append(f"- NOTE `{example}`")
        negative = load_json(os.path.join(run_dir, "negative.json"))
        if negative:
            out.append("\n### Negative controls (MEASURED)\n")
            rows = [[name, control["lines"], control["differences"], control["oracle"]]
                    for name, control in negative["controls"].items()]
            out.append(table(["control", "shapings", "signature differences", "oracle outcomes"], rows))
            out.append("\nVerdict: " + json.dumps(negative["verdict"]))
        abort = load_json(os.path.join(run_dir, "abort.json"))
        if abort:
            out.append("\n### Forced-cut sweep (MEASURED)\n")
            rows = []
            index = {(row["tag"], row["version"], row["style"], row["features"]): row for row in abort["rows"]}
            for (tag, version, style, features), row in sorted(index.items()):
                if tag != "candidate":
                    continue
                base = index.get(("baseline", version, style, features))
                counts = row["totals"]
                base_counts = base["totals"] if base else {}
                rows.append([version, style, features, row["shapings"], counts.get("WRONG", 0), row["misleading"],
                             row["false_mark"], counts.get("correct", 0), counts.get("no_result", 0),
                             counts.get("partial", 0), counts.get("pending", 0), row["problem_count"],
                             base["shapings"] if base else "-", base_counts.get("WRONG", 0), base["misleading"] if base else "-",
                             base["false_mark"] if base else "-", base_counts.get("correct", 0),
                             base_counts.get("no_result", 0), base_counts.get("partial", 0),
                             base_counts.get("pending", 0), base["problem_count"] if base else "-"])
            out.append(table(["version", "style", "features", "cand shapings", "WRONG", "MISLEADING", "FALSE_MARK",
                              "correct", "no_result", "partial", "pending", "problems", "base shapings", "base WRONG",
                              "base MISLEADING", "base FALSE_MARK", "base correct", "base no_result", "base partial",
                              "base pending", "base problems"], rows))
            totals = {name: sum(row[name] for row in abort["rows"] if row["tag"] == "candidate")
                      for name in ("misleading", "false_mark")}
            totals["wrong"] = sum(row["totals"].get("WRONG", 0) for row in abort["rows"] if row["tag"] == "candidate")
            out.append(f"\nCandidate totals: WRONG {totals['wrong']}, MISLEADING {totals['misleading']}, "
                       f"FALSE_MARK {totals['false_mark']}. Skipped versions: {abort.get('skipped')}\n")
            for row in abort["rows"]:
                if row["tag"] == "candidate" and row["problems"]:
                    out.append(f"- problems {row['version']} {row['style']} {row['features']}: {row['problems'][:3]}")
        share = load_json(os.path.join(run_dir, "ops.json"))
        if share:
            out.append("\n### Worst op share of multiplication lines (MEASURED; share = ops / engine max_ops)\n")
            rows = []
            for tag in ("baseline", "candidate"):
                for version, styles in share[tag].items():
                    for style, entry in styles.items():
                        rows.append([tag, version, style, f"{entry['worst_percent']:.2f}%", entry["worst_ops"],
                                     entry["worst_line"], entry["reference_line"]])
            out.append(table(["font", "engine", "style", "worst share", "ops", "worst line",
                              "share at 999x99999999999="], rows))
        speed = load_json(os.path.join(run_dir, "speed.json"))
        if speed:
            out.append(f"\n### Speed (MEASURED, median of {speed['rows'][0]['runs']} interleaved runs, uharfbuzz, "
                       f"Regular; {speed['load_note']})\n")
            out.append(table(["line", "baseline us", "candidate us", "change"],
                             [[row["line"], row["baseline_us"], row["candidate_us"], f"{row['change_percent']:+.1f}%"]
                              for row in speed["rows"]]))
        return "\n".join(out) + "\n"
    except Exception as error:
        raise RuntimeError(f"report_run failed: {error}") from error


def main(argv=None):
    """Run the requested stages.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        stages = [name for name in arguments.stages.split(",") if name]
        run_name = arguments.run or ("selftest" if arguments.selftest else "candidate")
        run_dir = os.path.join(HERE, "results", run_name)
        work_dir = os.path.join(HERE, "work", run_name)
        os.makedirs(run_dir, exist_ok=True)
        baseline_dir = os.path.join(HERE, "baseline", arguments.baseline)
        if "setup" in stages or not os.path.isdir(baseline_dir):
            check_lib.extract_baseline(arguments.baseline, baseline_dir)
            log(f"baseline {arguments.baseline} extracted to {baseline_dir}")
        baseline = check_lib.fontset_in(baseline_dir)
        if arguments.selftest:
            candidate = baseline
        else:
            if arguments.candidate_file:
                found = wait_for_candidate(arguments.candidate_file) if arguments.wait \
                    else read_candidate_file(arguments.candidate_file)
            elif arguments.candidate_dir:
                found = find_ttfs_in(arguments.candidate_dir)
            else:
                raise RuntimeError("give --selftest, --candidate-dir or --candidate-file")
            if not found:
                raise RuntimeError("no candidate TTFs found")
            candidate = check_lib.stage_fontset(found, os.path.join(HERE, "stage", run_name))
            log(f"candidate staged: {sorted(found.items())}")
        if "negative" in stages:
            stage_negative(baseline, arguments, run_dir, work_dir)
        if "visible" in stages:
            stage_visible(candidate, baseline, arguments, os.path.join(run_dir, "visible.json"))
        if "abort" in stages:
            rows, skipped = check_abort.run_abort(candidate, baseline, arguments.versions.split(","), arguments.samples,
                                                  min(arguments.jobs, JOBS_MAX), os.path.join(work_dir, "abort"), log)
            save_json(os.path.join(run_dir, "abort.json"), {"rows": rows, "skipped": skipped,
                                                            "samples": arguments.samples})
        if "ops" in stages:
            data = {"baseline": check_abort.measure_share(baseline, os.path.join(work_dir, "ops-base"), log),
                    "candidate": check_abort.measure_share(candidate, os.path.join(work_dir, "ops-cand"), log)}
            save_json(os.path.join(run_dir, "ops.json"), data)
        if "speed" in stages:
            stage_speed(candidate, baseline, arguments, run_dir)
        if "report" in stages:
            sections = ["# v3.4 multiplication checker report\n",
                        f"Baseline: git tag {arguments.baseline}. MEASURED = run on this machine; ESTIMATE = argued.\n"]
            for name, title in (("selftest", "Self-test (v3.3 against itself)"), ("candidate", "Candidate v3.4")):
                if os.path.isdir(os.path.join(HERE, "results", name)):
                    sections.append(report_run(os.path.join(HERE, "results", name), title))
            with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as handle:
                handle.write("\n".join(sections))
            log(f"report written to {os.path.join(HERE, 'report.md')}")
        return 0
    except Exception as error:
        raise RuntimeError(f"check_mul main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
