#!/usr/bin/env python3
"""RT9 attack 5: an independent re-measurement of B0's speed claim (grid divisions 25-38% faster than v3.1).

uharfbuzz (in process): per line, --repeat rounds; each round shapes the line once on every font (a fresh buffer,
default features), the order of the fonts alternating round by round; only hb.shape is timed (perf_counter).
Reports the median and 10th percentile microseconds and B0's change against v3.1.

HarfBuzz probes (hbshape-<version>, one process per batch): a cases file holds the line --batch times; one run
costs load + batch shapes, so the per-shape time is (median T(batch) - median T(1)) / (batch - 1) over --runs
interleaved runs per font. The probes' output of both fonts is compared too (it must be identical).

Usage: python3 research/artifacts/rt9/speed_rt9.py --font v31=A.ttf --font b0=B.ttf [--repeat 301]
          [--probes 2.6.4,14.2.1] [--batch 400] [--runs 9] [--report PATH]
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

import uharfbuzz

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PROBE_DIR = os.path.join(REPO, "glyphcalc", "tests", "hb_versions", "build", "bin")
DEFAULT_LINES = ("1000/37=", "1/97=", "17/50=", "1000/123=", "1/128=", "999/999=",
                 "12345678901234567890/999=", "1/7=", "129+871=", "512*512=")
PERCENTILE_INDEX = 10
LABEL_SEPARATOR = "="


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", action="append", required=True, help="LABEL=TTF; the first is the baseline")
        parser.add_argument("--line", action="append", default=None)
        parser.add_argument("--repeat", type=int, default=301)
        parser.add_argument("--probes", default="2.6.4,14.2.1")
        parser.add_argument("--batch", type=int, default=400)
        parser.add_argument("--runs", type=int, default=9)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def shape_microseconds(font, text):
    """Shape one line on a fresh buffer; return (microseconds, glyph IDs).

    Args:
        font: uharfbuzz Font.
        text: the line.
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
        raise RuntimeError(f"shape_microseconds failed: {error}") from error


def percentile_low(values):
    """Return the 10th percentile of a list (the lower decile cut).

    Args:
        values: numbers.
    """
    try:
        return statistics.quantiles(values, n=PERCENTILE_INDEX)[0]
    except Exception as error:
        raise RuntimeError(f"percentile_low failed: {error}") from error


def measure_uharfbuzz(labelled_fonts, lines, repeat):
    """Return {line: {label: {median, p10, glyphs}}} on uharfbuzz, fonts interleaved.

    Args:
        labelled_fonts: [(label, uharfbuzz Font)].
        lines: the lines.
        repeat: rounds per line.
    """
    try:
        results = {}
        for line in lines:
            samples = {label: [] for label, _ in labelled_fonts}
            outputs = {}
            for _ in range(5):
                for label, font in labelled_fonts:
                    shape_microseconds(font, line)
            for round_index in range(repeat):
                order = labelled_fonts if round_index % 2 == 0 else list(reversed(labelled_fonts))
                for label, font in order:
                    microseconds, glyphs = shape_microseconds(font, line)
                    samples[label].append(microseconds)
                    outputs[label] = glyphs
            results[line] = {label: {"median_us": round(statistics.median(values), 1),
                                     "p10_us": round(percentile_low(values), 1), "glyphs": len(outputs[label])}
                             for label, values in samples.items()}
            results[line]["same_output"] = len(set(outputs.values())) == 1
        return results
    except Exception as error:
        raise RuntimeError(f"measure_uharfbuzz failed: {error}") from error


def cases_file(directory, line, copies):
    """Write a hbshape cases file holding the line `copies` times; return its path.

    Args:
        directory: work directory.
        line: the text.
        copies: how many cases.
    """
    try:
        path = os.path.join(directory, f"cases-{copies}.txt")
        encoded = " ".join(f"{ord(character):X}" for character in line)
        with open(path, "w", encoding="ascii") as handle:
            handle.write("\n".join([encoded] * copies) + "\n")
        return path
    except Exception as error:
        raise RuntimeError(f"cases_file failed: {error}") from error


def timed_run(binary, font_path, cases_path):
    """Run one probe batch; return (seconds, stdout).

    Args:
        binary: hbshape path.
        font_path: TTF.
        cases_path: cases file.
    """
    try:
        started = time.perf_counter()
        completed = subprocess.run([binary, font_path, cases_path], capture_output=True, text=True, check=True)
        return time.perf_counter() - started, completed.stdout
    except Exception as error:
        raise RuntimeError(f"timed_run failed: {error}") from error


def measure_probe(version, labelled_paths, lines, batch, runs):
    """Return {line: {label: per-shape microseconds}} for one probe version (batch difference method).

    Args:
        version: HarfBuzz version of hbshape-<version>.
        labelled_paths: [(label, TTF path)].
        lines: the lines.
        batch: cases per long batch.
        runs: interleaved runs per font and batch size.
    """
    try:
        binary = os.path.join(PROBE_DIR, f"hbshape-{version}")
        results = {}
        with tempfile.TemporaryDirectory() as directory:
            for line in lines:
                single = cases_file(directory, line, 1)
                many = cases_file(directory, line, batch)
                times = {label: {"one": [], "many": []} for label, _ in labelled_paths}
                outputs = {}
                for run_index in range(runs):
                    order = labelled_paths if run_index % 2 == 0 else list(reversed(labelled_paths))
                    for label, path in order:
                        seconds_one, output = timed_run(binary, path, single)
                        seconds_many, _ = timed_run(binary, path, many)
                        times[label]["one"].append(seconds_one)
                        times[label]["many"].append(seconds_many)
                        outputs[label] = output.split("\n", 1)[1]
                results[line] = {label: round((statistics.median(entry["many"]) - statistics.median(entry["one"]))
                                              / (batch - 1) * 1e6, 1) for label, entry in times.items()}
                results[line]["same_output"] = len(set(outputs.values())) == 1
        return results
    except Exception as error:
        raise RuntimeError(f"measure_probe({version}) failed: {error}") from error


def change_percent(entry, baseline, candidate, field=None):
    """Return the candidate's time change against the baseline in percent (negative: faster).

    Args:
        entry: one line's result.
        baseline: baseline label.
        candidate: candidate label.
        field: the key inside a label's dictionary, or None when the value is the number itself.
    """
    try:
        base_value = entry[baseline][field] if field else entry[baseline]
        candidate_value = entry[candidate][field] if field else entry[candidate]
        return round((candidate_value - base_value) / base_value * 100, 1) if base_value else None
    except Exception as error:
        raise RuntimeError(f"change_percent failed: {error}") from error


def main(argv=None):
    """Measure and print the table.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        labelled_paths = [tuple(spec.split(LABEL_SEPARATOR, 1)) for spec in arguments.font]
        baseline, candidate = labelled_paths[0][0], labelled_paths[1][0]
        lines = arguments.line or list(DEFAULT_LINES)
        labelled_fonts = [(label, uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(path))))
                          for label, path in labelled_paths]
        report = {"uharfbuzz_version": uharfbuzz.__version__, "repeat": arguments.repeat,
                  "uharfbuzz": measure_uharfbuzz(labelled_fonts, lines, arguments.repeat)}
        for line, entry in report["uharfbuzz"].items():
            entry["change_median_pct"] = change_percent(entry, baseline, candidate, "median_us")
            entry["change_p10_pct"] = change_percent(entry, baseline, candidate, "p10_us")
            print(f"uharfbuzz {line:28s} {baseline} {entry[baseline]['median_us']:9.1f}  {candidate} "
                  f"{entry[candidate]['median_us']:9.1f}  median {entry['change_median_pct']:+6.1f}%  "
                  f"p10 {entry['change_p10_pct']:+6.1f}%  same {entry['same_output']}")
        for version in [value for value in arguments.probes.split(",") if value]:
            probe = measure_probe(version, labelled_paths, lines, arguments.batch, arguments.runs)
            for line, entry in probe.items():
                entry["change_pct"] = change_percent(entry, baseline, candidate)
                print(f"hb {version:7s} {line:28s} {baseline} {entry[baseline]:9.1f}  {candidate} "
                      f"{entry[candidate]:9.1f}  {entry['change_pct']:+6.1f}%  same {entry['same_output']}")
            report[f"hb-{version}"] = probe
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
