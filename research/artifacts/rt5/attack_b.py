#!/usr/bin/env python3
"""RT5-B (engines and apps, final red team round 2): reproduce every finding of research/RT5-B-engines-apps.md.

Prerequisites
    glyphcalc/tests/hb_versions/build_abort_probes.sh (the budget-override probes rt4probe-<version>);
    set GLYPHCALC_ABORT_PROBES_DIR if they are not in this checkout (the main checkout has them).
    uharfbuzz, fontTools. Browser legs: Playwright (set RT5_PYTHON to a Python that has it).

Usage
    python3 attack_b.py list
    python3 attack_b.py <check> [<check> ...]

Checks
    sweep      per-op abort sweep of v2-syntax lines (decimals, signs, chains, mixed with x / grids) on the real
               engines; extra "reads-like-a-number" audit of every pending outcome (--versions, --full)
    success    fuzz: a pending block (hs*) or a hidden-but-advancing glyph in a SUCCESSFUL shaping
    caps       display features (smcp, pcap, c2sc, c2pc, ss01, vert) with the v2 syntax
    lencap     HarfBuzz 2.x output cap (max_len) sweep on chain lines: fail-closed?
    dos        uharfbuzz time of packed chain lines (FETCH_t walks the 169-rod frame)
    browsers   Chrome / Firefox / WebKit cell counts: WebKit '-' split, Firefox NBSP and 32,760 cuts inside
               decimals, SHY / WJ inside decimals, small caps, vertical (vertical rows: height / 0.6 em,
               so 1 em per cell reads as cells / 0.6)
    nbsp       Firefox NBSP split + signed first operand (Regular WRONG-looking), with screenshots
    pdf        print-to-PDF text layer with extra v2 lines (tests/test_pdf_text.py, patched line list)
"""

import argparse
import concurrent.futures
import json
import os
import random
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GLYPHCALC = os.path.join(REPO, "glyphcalc")
TESTS = os.path.join(GLYPHCALC, "tests")
sys.path.insert(0, TESTS)

import test_abort_engines  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

MAIN_PROBES = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests/hb_versions/build/abort/bin"
SCRATCH = os.environ.get("RT5_SCRATCH", os.path.join(HERE, "work"))
RESULTS = os.path.join(HERE, "results")
BLOCK = constants.DISPLAY_PENDING
POINT = constants.CHAR_PERIOD
MINUS = constants.CHAR_HYPHEN
TIMES = "\u00d7"
DIVIDE = "\u00f7"
MINUS_SIGN = "\u2212"
NBSP = "\u00a0"
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
SEALED_PREFIX = "hs"
DIGITS = "0123456789"

# v2-syntax abort corpus (bodies; the Strict sentinel prefix is added per style).
SWEEP_BODIES = (
    "-0.5+0.25=", "9.99+0.01=", "1.05-1.5=", "-1+1=", "1.5-2.25+3-4.125=", "-9.9" + MINUS_SIGN + "0.1" + MINUS_SIGN + "0.1" + MINUS_SIGN + "0.1=",
    "0.00000001+0.00000001=", "99999999.5+0.5=", "-12345678.87654321+12345678.87654321=",
    "1.5+2= 12" + TIMES + "9= -3+5= 17/5= 1-2+3-4=",
    "99" + TIMES + "99= 0.1+0.2+0.3= 7" + DIVIDE + "0= -1.5" + MINUS_SIGN + "2.5=",
    "-7.25+3= x -0.75-0.25= y 1000-0.001=",
)


def ensure_dir(path):
    """Create a directory if needed and return it.

    Args:
        path: directory path.
    """
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except Exception as error:
        raise RuntimeError(f"ensure_dir({path}) failed: {error}") from error


def probes_dir():
    """Return the directory of the budget-override probes (env override, this checkout, main checkout)."""
    try:
        candidates = [os.environ.get(test_abort_engines.PROBE_DIR_ENV, "")] + list(test_abort_engines.PROBE_DIRS) \
            + [MAIN_PROBES]
        for candidate in candidates:
            if candidate and os.path.isdir(candidate):
                return candidate
        raise RuntimeError("no abort probes found (run glyphcalc/tests/hb_versions/build_abort_probes.sh)")
    except Exception as error:
        raise RuntimeError(f"probes_dir failed: {error}") from error


def style_font(style):
    """Return (ttf path, display map path, boundary mode, sentinel prefix) of a shipped style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        paths = constants.font_paths(style)
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        return paths["ttf"], paths["display_map"], boundary, test_harfbuzz.sentinel_prefix(boundary)
    except Exception as error:
        raise RuntimeError(f"style_font({style}) failed: {error}") from error


def sweep_lines(prefix):
    """Return the v2 sweep lines for one style, padded so that a burner-free cut is possible anywhere.

    Args:
        prefix: the Strict sentinel or nothing.
    """
    try:
        lines = []
        for body in SWEEP_BODIES:
            parts = body.split(" ")
            lines.append(" ".join(part if not part.endswith("=") else prefix + part for part in parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"sweep_lines failed: {error}") from error


def reads_like_number(decoded, text):
    """Return a list of suspicious spots in a pending outcome: a block whose visible neighbours make it read as
    part of a number (a visible point or minus next to a block, a block between digits, a block at the start of
    a visible digit tail that starts with a point).

    Args:
        decoded: visible text of the shaping.
        text: the input line.
    """
    try:
        spots = []
        for match in re.finditer(re.escape(BLOCK) + "+", decoded):
            before = decoded[max(0, match.start() - 1):match.start()]
            after = decoded[match.end():match.end() + 1]
            tail = re.match(r"[0-9.\-]*", decoded[match.end():]).group(0)
            if after in (POINT, MINUS) or (before in DIGITS and before) or tail.startswith(POINT):
                spots.append(decoded[max(0, match.start() - 4):match.end() + len(tail)])
        return spots
    except Exception as error:
        raise RuntimeError(f"reads_like_number failed: {error}") from error


def sweep_task(task):
    """Worker: sweep one (version, style) with the RT5 corpus; return the summary plus pending audits.

    Args:
        task: dict for test_abort_engines.sweep_font plus "lines".
    """
    try:
        lines = task["lines"]
        test_abort_engines.WORK_DIR = task["work"]
        test_abort_engines.corpus = lambda _max_digits, _boundary: list(lines)
        summary = test_abort_engines.sweep_font(task)
        # Audit: re-shape every pending budget and look at its neighbourhood (sweep_font keeps only 4 examples).
        judge = test_abort_engines.Judge(task["font"], task["display"], task["boundary"])
        lookup_names = test_abort_engines.rlig_lookup_names(False)
        audits, forms = [], {}
        for line_record, text in zip(summary["lines"], lines):
            if not line_record["counts"].get(test_abort_safety.OUTCOME_PENDING):
                continue
            plan = test_abort_engines.plan_budgets(line_record["prefix_costs"], lookup_names, task["samples"],
                                                   task["full"])
            shaped = test_abort_engines.run_probe(task["probe"], task["font"], [(text, budget) for budget, _ in plan])
            for (budget, name), (_ok, _used, names, clusters) in zip(plan, shaped):
                outcome, seen, _agree = judge.judge(names, clusters, text)
                if outcome != test_abort_safety.OUTCOME_PENDING:
                    continue
                for spot in reads_like_number(seen, text):
                    forms[spot] = forms.get(spot, 0) + 1
                    if len(audits) < 40:
                        audits.append({"text": text, "budget": budget, "lookup": name, "spot": spot, "seen": seen})
        summary["number_like_pending"] = audits
        summary["number_like_forms"] = forms
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_task({task.get('version')}, {task.get('label')}) failed: {error}") from error


def check_sweep(arguments):
    """Per-op (or sampled) abort sweep of the RT5 corpus on the real engines.

    Args:
        arguments: parsed arguments (versions, styles, full, samples, jobs).
    """
    try:
        os.environ[test_abort_engines.PROBE_DIR_ENV] = probes_dir()
        work = ensure_dir(os.path.join(SCRATCH, "abort"))
        test_abort_engines.WORK_DIR = work
        tasks = []
        for style in arguments.styles.split(","):
            font_path, display_path, boundary, prefix = style_font(style)
            prefix_fonts = test_abort_engines.truncated_fonts(font_path, style)
            for version in arguments.versions.split(","):
                probe = test_abort_engines.find_probe(version)
                if probe is None:
                    raise RuntimeError(f"no probe for {version}")
                tasks.append({"version": version, "probe": probe, "label": style, "font": font_path,
                              "display": display_path, "boundary": boundary, "samples": arguments.samples,
                              "full": arguments.full, "prefix_fonts": prefix_fonts, "control": False,
                              "lines": sweep_lines(prefix), "work": work})
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(sweep_task, tasks))
        for summary in summaries:
            totals = summary["totals"]
            print(f"[{summary['version']:>6} {summary['font']:>7}] " + " ".join(f"{key} {value}" for key, value in totals.items())
                  + f"  number-like pending forms {len(summary['number_like_forms'])}")
            for problem in summary["problems"][:8]:
                print("    PROBLEM", problem)
            for spot, count in sorted(summary["number_like_forms"].items(), key=lambda item: -item[1])[:8]:
                print(f"    pending spot {spot!r} x{count}")
        out = os.path.join(ensure_dir(RESULTS), f"sweep-{'full' if arguments.full else 'sampled'}.json")
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(summaries, handle, indent=1, ensure_ascii=False)
        print("report ->", out)
        return summaries
    except Exception as error:
        raise RuntimeError(f"check_sweep failed: {error}") from error


def main(argv=None):
    """Parse arguments and run the requested checks.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("checks", nargs="+")
        parser.add_argument("--versions", default="14.2.1,15.2.0")
        parser.add_argument("--styles", default=",".join(STYLES))
        parser.add_argument("--full", action="store_true")
        parser.add_argument("--samples", type=int, default=48)
        parser.add_argument("--jobs", type=int, default=2)
        parser.add_argument("--count", type=int, default=3000)
        arguments = parser.parse_args(argv)
        checks = {"sweep": check_sweep}
        checks.update(EXTRA_CHECKS)
        if arguments.checks == ["list"]:
            print(__doc__)
            return 0
        for name in arguments.checks:
            print(f"===== {name} =====")
            checks[name](arguments)
        return 0
    except Exception as error:
        raise RuntimeError(f"attack_b main failed: {error}") from error


EXTRA_CHECKS = {}


LENCAP_BODIES = (
    "1.5-2.25+3-4.125=", "1+2+3+4=", "-1.5" + MINUS_SIGN + "2.5=",
    "1.5+2= 12" + TIMES + "9= -3+5= 17/5= 1-2+3-4=",
    "-" + "9" * 169 + ".99999999+" + "1" * 169 + ".5" + MINUS_SIGN + "9" * 169 + "+" + "1" * 169 + ".00000001=",
)
ALL_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
CAPS_FEATURE_SETS = ("smcp", "pcap", "c2sc,smcp", "c2pc,pcap", "ss01", "smcp,ss01", "vert", "vrt2", "-liga",
                     "-rlig", "-calt,-clig")
CAPS_BODIES = ("1.5e3+1=", "0x1.5+1=", "a1.5+1=", "E-1+2=", "e1.5-2=", "1.5E+3+1=", "x-1.5+2=", "total -1.5+2.25= ok",
               "1.5+2-3+4= ok", "Ab-1+1=")


def probe_cases(probe, font_path, cases, features="", fresh=False):
    """Run a probe on raw case lines ("!ops ~len hex ..."); return [(ok, ops initial, ops left, names, clusters)].

    Args:
        probe: probe binary path.
        font_path: TTF path.
        cases: list of (text, max_ops or None, max_len or None).
        features: comma-separated feature list for the probe.
        fresh: give every case a new buffer (max_len is enforced only when the buffer grows).
    """
    try:
        work = ensure_dir(os.path.join(SCRATCH, "cases"))
        path = os.path.join(work, f"cases-{os.getpid()}-{time.time_ns()}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            for text, max_ops, max_len in cases:
                prefix = (f"!{max_ops} " if max_ops is not None else "") + (f"~{max_len} " if max_len is not None else "")
                handle.write(prefix + " ".join(f"{ord(character):x}" for character in text) + "\n")
        environment = dict(os.environ, **({"RT4_FRESH": "1"} if fresh else {}))
        command = [probe, font_path, path] + ([features] if features else [])
        completed = subprocess.run(command, capture_output=True, text=True, check=True, env=environment)
        os.unlink(path)
        results = []
        for line in completed.stdout.splitlines():
            if line.startswith(test_abort_engines.VERSION_LINE_PREFIX):
                continue
            fields = line.split("\t", 4)
            names, clusters = [], []
            if len(fields) > 4 and fields[4]:
                for item in fields[4].split("|"):
                    name, cluster = item.rsplit("=", 1)
                    names.append(name)
                    clusters.append(int(cluster))
            results.append((fields[0] == "1", int(fields[1]), int(fields[2]), names, clusters))
        if len(results) != len(cases):
            raise RuntimeError(f"expected {len(cases)} results, got {len(results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"probe_cases({os.path.basename(probe)}) failed: {error}") from error


def check_lencap(arguments):
    """Sweep the output growth cap (max_len) over v2 chain lines on every engine version: fail-closed?

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        directory = probes_dir()
        report = {}
        for style in arguments.styles.split(","):
            font_path, display_path, boundary, prefix = style_font(style)
            judge = test_abort_engines.Judge(font_path, display_path, boundary)
            lines = [" ".join(part if not part.endswith("=") else prefix + part for part in body.split(" "))
                     for body in LENCAP_BODIES]
            for version in ALL_VERSIONS:
                probe = os.path.join(directory, test_abort_engines.PROBE_PREFIX + version)
                counts = {}
                examples = []
                for text in lines:
                    full = probe_cases(probe, font_path, [(text, None, 1 << 30)], fresh=True)[0]
                    needed = len(full[3])
                    caps = sorted(set(range(len(text), needed + 2, max(1, (needed - len(text)) // 300))))
                    shaped = probe_cases(probe, font_path, [(text, None, cap) for cap in caps], fresh=True)
                    for cap, (ok, _initial, _left, names, clusters) in zip(caps, shaped):
                        outcome, seen, _agree = judge.judge(names, clusters, text)
                        counts[outcome] = counts.get(outcome, 0) + 1
                        if outcome in (test_abort_safety.OUTCOME_WRONG, test_abort_safety.OUTCOME_PENDING) \
                                and len(examples) < 6:
                            examples.append({"text": text[:60], "max_len": cap, "needed": needed, "ok": ok,
                                             "outcome": outcome, "seen": seen[:120]})
                print(f"[{version:>6} {style:>7}] max_len sweep: {counts}")
                for example in examples:
                    print("    ", example)
                report[f"{version}/{style}"] = {"counts": counts, "examples": examples}
        out = os.path.join(ensure_dir(RESULTS), "lencap.json")
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"check_lencap failed: {error}") from error


def caps_outcome(judge, names, clusters, text, features):
    """Classify one shaping under display features: lower-case letters draw as capitals under smcp / pcap,
    so the expected rendering is the oracle's (which computes on the typed text) with letters upper-cased.

    Args:
        judge: test_abort_engines.Judge.
        names: glyph names.
        clusters: clusters.
        text: input line.
        features: the feature list string.
    """
    try:
        outcome, seen, agree = judge.judge(names, clusters, text)
        if not any(tag in features for tag in ("smcp", "pcap")) or "-" in features:
            return outcome, seen
        expected = judge.oracle.render(text)
        if seen == expected.upper():
            return test_abort_safety.OUTCOME_CORRECT, seen
        if seen == text.upper():
            return test_abort_safety.OUTCOME_NO_RESULT, seen
        upper_seen_lower = seen
        if test_abort_safety.matches_some_results(upper_seen_lower.upper(), text.upper(),
                                                  [(end, result.upper()) for end, result in judge.oracle.expressions(text)]):
            return (test_abort_safety.OUTCOME_PENDING if BLOCK in seen else test_abort_safety.OUTCOME_PARTIAL), seen
        return test_abort_safety.OUTCOME_WRONG, seen
    except Exception as error:
        raise RuntimeError(f"caps_outcome failed: {error}") from error


def check_caps(arguments):
    """Display features with the v2 syntax: unlimited on every engine, and under aborts on 15.2.0 / 14.2.1.

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        directory = probes_dir()
        report = []
        for style in arguments.styles.split(","):
            font_path, display_path, boundary, prefix = style_font(style)
            judge = test_abort_engines.Judge(font_path, display_path, boundary)
            lines = [prefix + body for body in CAPS_BODIES]
            for features in CAPS_FEATURE_SETS:
                for version in ALL_VERSIONS:
                    probe = os.path.join(directory, test_abort_engines.PROBE_PREFIX + version)
                    unlimited = probe_cases(probe, font_path, [(text, 1 << 30, None) for text in lines], features)
                    for text, (ok, initial, left, names, clusters) in zip(lines, unlimited):
                        outcome, seen = caps_outcome(judge, names, clusters, text, features)
                        if outcome != test_abort_safety.OUTCOME_CORRECT and not features.startswith("-"):
                            report.append({"style": style, "features": features, "version": version, "text": text,
                                           "outcome": outcome, "seen": seen})
                            print(f"  {style} {version} [{features}] {text!r}: {outcome} {seen!r}")
                        if version in ("14.2.1", "15.2.0") and features in ("smcp", "ss01", "vert"):
                            cost = initial - left
                            budgets = list(range(0, cost, max(1, cost // 400)))
                            cut = probe_cases(probe, font_path, [(text, budget, None) for budget in budgets], features)
                            for budget, (_ok, _initial, _left, cut_names, cut_clusters) in zip(budgets, cut):
                                cut_outcome, cut_seen = caps_outcome(judge, cut_names, cut_clusters, text, features)
                                if cut_outcome == test_abort_safety.OUTCOME_WRONG:
                                    report.append({"style": style, "features": features, "version": version,
                                                   "text": text, "budget": budget, "outcome": cut_outcome,
                                                   "seen": cut_seen})
                                    print(f"  ABORT {style} {version} [{features}] {text!r} @{budget}: {cut_seen!r}")
        print(f"caps: {len(report)} non-correct rows")
        out = os.path.join(ensure_dir(RESULTS), "caps.json")
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"check_caps failed: {error}") from error


EXTRA_CHECKS.update({"lencap": check_lencap, "caps": check_caps})


BROWSER_PYTHON = os.environ.get(
    "RT5_PYTHON",
    "/Users/miri/Desktop/apps/font-calculator/.claude/worktrees/agent-abfdcd1a90955c0a9/research/artifacts/rt4/tmp/venv/bin/python")
FIREFOX_PIECE = 32760
BROWSER_LINES = (
    # WebKit splits shaping after an ASCII '-' (README): a + - chain's tail would compute on its own.
    "10-1+1=", "100-99+1=", "100-99.5+1=", "1000-1+1=", "-10+1-1+1=", "1-2+3-4=", "1.5-0.5+0.25=",
    "7" + MINUS_SIGN + "1+1=",
    # Firefox splits at NBSP when the line has no ordinary space: a signed chain after "digit NBSP".
    "5" + NBSP + "-1.5+2=", "10" + NBSP + "-3+5=", "1" + NBSP + "000.5+1=", "x" + NBSP + "-1+2=",
    # soft hyphen / word joiner inside a decimal
    "12.\u00ad5+1=", "12\u00ad.5+1=", "1.5\u2060+1=",
)
CAPS_LINES = ("x1.5+2=", "1.5e3+1=", "total -1.5+2.25= ok", "a-1+2=")
VERTICAL_LINES = ("1-2+3-4=", "-1.5+2.25=", "1.5+2= 12" + TIMES + "9=")


def visible_cells(text):
    """Return the number of visible cells of a rendering (every visible character is one 0.6 em cell).

    Args:
        text: rendered text (internal hidden glyphs are not part of it).
    """
    try:
        return sum(1 for character in text if not testlib.is_default_ignorable(character))
    except Exception as error:
        raise RuntimeError(f"visible_cells failed: {error}") from error


def check_browsers(arguments):
    """Measure the browser rows (WebKit '-' split, Firefox NBSP and 32,760 cuts, small caps, vertical).

    Args:
        arguments: parsed arguments.
    """
    try:
        oracles = {style: testlib.build_oracle_pattern(testlib.default_widths(), style_font(style)[2])
                   for style in STYLES}
        rows = []
        for style in STYLES:
            prefix = style_font(style)[3]
            texts = [prefix + line if not line[0].isalpha() else line for line in BROWSER_LINES]
            texts += [" " * (FIREFOX_PIECE - offset) + prefix + "12.5+1=" for offset in (1, 2, 3, 4)]
            for text in texts:
                for variant in ("pre", "pre-keepall", "normal"):
                    rows.append({"font": style, "variant": variant, "text": text})
            for text in CAPS_LINES:
                rows.append({"font": style, "variant": "smallcaps", "text": text})
            for text in VERTICAL_LINES:
                rows.append({"font": style, "variant": "vertical", "text": prefix + text})
        for index, row in enumerate(rows):
            row["id"] = index
            row["expected"] = visible_cells(oracles[row["font"]].render(row["text"]))
        rows_path = os.path.join(ensure_dir(RESULTS), "browser-rows.json")
        out_path = os.path.join(RESULTS, "browser-measured.json")
        with open(rows_path, "w", encoding="utf-8") as handle:
            json.dump(rows, handle, ensure_ascii=False)
        long_path = os.path.join(RESULTS, "browser-measured-long.json")
        subprocess.run([BROWSER_PYTHON, os.path.join(HERE, "browser_b.py"), rows_path, out_path], check=True)
        subprocess.run([BROWSER_PYTHON, os.path.join(HERE, "browser_b.py"), rows_path, long_path, "--only-long",
                        "--browsers", "firefox,chromium"], check=True)
        with open(out_path, encoding="utf-8") as handle:
            measured = json.load(handle)
        with open(long_path, encoding="utf-8") as handle:
            for browser_name, sizes in json.load(handle).items():
                measured.setdefault(browser_name, {}).update(sizes)
        findings = []
        for browser_name, sizes in measured.items():
            for row in rows:
                if str(row["id"]) not in sizes:
                    continue
                cells = sizes[str(row["id"])]
                if abs(cells - row["expected"]) > 0.05:
                    shown = row["text"] if len(row["text"]) < 80 else f"<{len(row['text']) - 9} spaces>" + row["text"][-9:]
                    findings.append({"browser": browser_name, "font": row["font"], "variant": row["variant"],
                                     "text": shown, "expected_cells": row["expected"], "measured_cells": cells})
                    print(f"  {browser_name:9} {row['font']:7} {row['variant']:11} {shown!r}: expected "
                          f"{row['expected']} cells, measured {cells}")
        print(f"browsers: {len(findings)} mismatching rows of {len(rows) * len(measured)}")
        with open(os.path.join(RESULTS, "browsers.json"), "w", encoding="utf-8") as handle:
            json.dump(findings, handle, indent=1, ensure_ascii=False)
        return findings
    except Exception as error:
        raise RuntimeError(f"check_browsers failed: {error}") from error


EXTRA_CHECKS.update({"browsers": check_browsers})


PDF_EXTRA_LINES = (
    "0.5-0.5=", "9.99+0.01=", "-1.5" + MINUS_SIGN + "2.5=", "1.5+2= 12" + TIMES + "9= -3+5= 17/5= 1-2+3-4=",
    "-12345678.87654321+12345678.87654321=", "1.5-2.25+3-4.125=", "x1.5+2=", "5" + NBSP + "-1.5+2=",
    "10-2-3=", "-0.5+0.25= ok",
)


def check_pdf(arguments):
    """Print-to-PDF text layer (Chrome, WebKit, Firefox) with extra v2 lines, through tests/test_pdf_text.py.

    Args:
        arguments: parsed arguments (unused).
    """
    try:
        import test_pdf_text

        scratch = ensure_dir(os.path.join(SCRATCH, "pdf"))
        constants.PDF_TEXT_SCRATCH_DIR = scratch
        constants.PDF_TEXT_REPORT_PATH = os.path.join(ensure_dir(RESULTS), "pdf-text.json")
        for style in STYLES:
            prefix = style_font(style)[3]
            test_pdf_text.TYPED_LINES[style] = test_pdf_text.TYPED_LINES[style] + [
                line if line[0].isalpha() else prefix + line for line in PDF_EXTRA_LINES]
        status = test_pdf_text.main([])
        print(f"pdf: exit status {status}")
        return status
    except Exception as error:
        raise RuntimeError(f"check_pdf failed: {error}") from error


EXTRA_CHECKS.update({"pdf": check_pdf})


NBSP_LINES = ("5" + NBSP + "-1.5+2=", "10" + NBSP + "-3+5=", "1" + NBSP + "000.5+1=", "Total:" + NBSP + "5" + NBSP + "-1+3=",
              "1000-1+1= apples", "100-99.5+1=| next")
DOS_UNITS = {"pair": "1+1= ", "chain4": "1-2+3-4= ", "dec": "1.5+2.25= ", "signed4dec": "-1.5+2.25-3.125+4= ",
             "mul": "12" + TIMES + "9= "}


def check_nbsp(arguments):
    """Firefox NBSP split with the v2 signed first operand (Regular): screenshots of Firefox and WebKit.

    Args:
        arguments: parsed arguments (unused).
    """
    try:
        rows = [{"id": index, "font": constants.STYLE_REGULAR, "variant": "pre", "text": text}
                for index, text in enumerate(NBSP_LINES)]
        rows_path = os.path.join(ensure_dir(RESULTS), "nbsp-rows.json")
        out_path = os.path.join(RESULTS, "nbsp-measured.json")
        with open(rows_path, "w", encoding="utf-8") as handle:
            json.dump(rows, handle, ensure_ascii=False)
        subprocess.run([BROWSER_PYTHON, os.path.join(HERE, "browser_b.py"), rows_path, out_path,
                        "--browsers", "firefox,webkit"], check=True)
        oracle = testlib.build_oracle_pattern(testlib.default_widths())
        with open(out_path, encoding="utf-8") as handle:
            measured = json.load(handle)
        for row in rows:
            expected = visible_cells(oracle.render(row["text"]))
            print(f"  {row['text']!r}: oracle {expected} cells; "
                  + ", ".join(f"{name} {sizes[str(row['id'])]}" for name, sizes in measured.items()))
        print("  screenshots: results/rt5-firefox.png, results/rt5-webkit.png")
        return measured
    except Exception as error:
        raise RuntimeError(f"check_nbsp failed: {error}") from error


def check_dos(arguments):
    """uharfbuzz time per character of packed lines of each expression kind (10k and 100k characters).

    Args:
        arguments: parsed arguments (unused).
    """
    try:
        shaper = testlib.HarfBuzzShaper(constants.font_paths(constants.STYLE_REGULAR)["ttf"])
        for name, unit in DOS_UNITS.items():
            for target in (10000, 100000):
                text = unit * (target // len(unit))
                started = time.time()
                names, _clusters, succeeded = shaper.shape_full(text)
                elapsed = time.time() - started
                print(f"  {name:11} {len(text):7} chars {elapsed * 1000:8.1f} ms ok={succeeded} "
                      f"glyphs={len(names)} ({len(names) / len(text):.1f}x) {elapsed * 1e6 / len(text):.1f} us/char")
        return 0
    except Exception as error:
        raise RuntimeError(f"check_dos failed: {error}") from error


EXTRA_CHECKS.update({"nbsp": check_nbsp, "dos": check_dos})

if __name__ == "__main__":
    sys.exit(main())
