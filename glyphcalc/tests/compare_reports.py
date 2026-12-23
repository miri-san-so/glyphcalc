#!/usr/bin/env python3
"""Compare two sets of test reports (tests/reports/*.json), ignoring timing fields and path prefixes.

Usage:
    python3 tests/compare_reports.py REPORTS_A REPORTS_B [--logs LOG_A LOG_B] [--ignore-key KEY ...]
        [--max-differences K]

Used to prove that ``run_all.sh --parallel`` (and ``--jobs N`` on a single test) produces the same
reports as the sequential run: every *.json file present in either directory is loaded and compared
value by value, after
    * dropping the timing keys (TIMING_KEYS, plus any --ignore-key) at every depth, and
    * replacing absolute paths (whole values, dict keys, and paths inside messages) by their part from
      the last "glyphcalc/" on, or by their file name, so two checkouts or scratch folders compare equal.
Everything else (counts, failure lists and their order, verdicts, examples) must be identical.

Report specifics handled: hb-versions.json keys "worst_budget" by absolute font path and lists the
font paths under "fonts" and per entry (normalized); every entry and the whole run have "seconds"
(dropped); entries keep the sequential font x version order in both modes, so they compare by index.
abort-engines(-control).json holds no timing or path field (its "font" is a label); its sweeps come
from its own process pool in task order. Test input lines that contain "/" (17/5=) are not paths:
only strings under PATH_ROOTS are rewritten.
Prints IDENTICAL or the first differences per file; exit status 1 if any file differs or is missing.

--logs LOG_A LOG_B (the run_all.sh output of each run): refuse to compare (exit status 2) unless both
runs printed ALL GREEN, since a failed or stopped run leaves stale reports that can compare equal.
With --logs, a report older than its run's log (not rewritten by that run, e.g. a step that was
skipped) is listed as STALE; copy the reports with their times kept (cp -Rp).
"""

import argparse
import glob
import json
import os
import re
import sys

TIMING_KEYS = ("seconds", "seconds_in_process", "median_shaping_microseconds", "runtime_seconds")
PROJECT_MARKER = "glyphcalc/"
PATH_ROOTS = ("/Users/", "/private/", "/var/", "/tmp/", "/Volumes/", "/home/")
EMBEDDED_PATH_PATTERN = re.compile("(?:" + "|".join(re.escape(root) for root in PATH_ROOTS) + r")[^\s'\"]*")
REPORT_PATTERN = "*.json"
DEFAULT_MAX_DIFFERENCES = 10
STATUS_IDENTICAL = "IDENTICAL"
STATUS_DIFFERENT = "DIFFERENT"
STATUS_MISSING = "MISSING"
STATUS_STALE = "STALE"
GREEN_MARKER = "ALL GREEN"
NOT_GREEN_STATUS = 2


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("first", help="first reports directory")
        parser.add_argument("second", help="second reports directory")
        parser.add_argument("--ignore-key", action="append", default=[], help="another key to ignore (repeatable)")
        parser.add_argument("--max-differences", type=int, default=DEFAULT_MAX_DIFFERENCES)
        parser.add_argument("--logs", nargs=2, metavar=("LOG_A", "LOG_B"),
                            help="run_all.sh output of each run: both must end ALL GREEN")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def normalize_path(text):
    """Return text with every absolute path under PATH_ROOTS shortened to its part from the last 'glyphcalc/'
    (or to its file name); other text is unchanged.

    Args:
        text: a string value or dict key.
    """
    try:
        return EMBEDDED_PATH_PATTERN.sub(lambda match: shorten_path(match.group(0)), text)
    except Exception as error:
        raise RuntimeError(f"normalize_path failed: {error}") from error


def shorten_path(path):
    """Return one absolute path from the last 'glyphcalc/' on, or its file name.

    Args:
        path: absolute path.
    """
    try:
        marker_index = path.rfind(PROJECT_MARKER)
        if marker_index >= 0:
            return path[marker_index:]
        return os.path.basename(path)
    except Exception as error:
        raise RuntimeError(f"shorten_path failed: {error}") from error


def normalize(value, ignored_keys):
    """Return a copy of a JSON value without the ignored keys and with normalized paths.

    Args:
        value: parsed JSON value.
        ignored_keys: set of dict keys to drop at every depth.
    """
    try:
        if isinstance(value, dict):
            return {normalize_path(key): normalize(item, ignored_keys) for key, item in value.items()
                    if key not in ignored_keys}
        if isinstance(value, list):
            return [normalize(item, ignored_keys) for item in value]
        if isinstance(value, str):
            return normalize_path(value)
        return value
    except Exception as error:
        raise RuntimeError(f"normalize failed: {error}") from error


def differences(first, second, location, found, limit):
    """Append (location, first value, second value) for every difference, up to ``limit`` entries.

    Args:
        first: normalized value from the first report.
        second: normalized value from the second report.
        location: JSON path of the values, e.g. $.suites.add.cases.
        found: list collecting the differences.
        limit: maximum number of differences collected.
    """
    try:
        if len(found) >= limit:
            return
        if isinstance(first, dict) and isinstance(second, dict):
            for key in sorted(set(first) | set(second), key=str):
                if key not in first or key not in second:
                    found.append((f"{location}.{key}", first.get(key, STATUS_MISSING), second.get(key, STATUS_MISSING)))
                else:
                    differences(first[key], second[key], f"{location}.{key}", found, limit)
                if len(found) >= limit:
                    return
        elif isinstance(first, list) and isinstance(second, list):
            if len(first) != len(second):
                found.append((f"{location} (length)", len(first), len(second)))
            for index, (first_item, second_item) in enumerate(zip(first, second)):
                differences(first_item, second_item, f"{location}[{index}]", found, limit)
                if len(found) >= limit:
                    return
        elif first != second:
            found.append((location, first, second))
    except Exception as error:
        raise RuntimeError(f"differences({location}) failed: {error}") from error


def compare_directories(first_dir, second_dir, ignored_keys, limit):
    """Compare every report of two directories; print the result per file and return the number of bad files.

    Args:
        first_dir: first reports directory.
        second_dir: second reports directory.
        ignored_keys: set of keys to drop.
        limit: maximum differences printed per file.
    """
    try:
        names = sorted({os.path.basename(path) for directory in (first_dir, second_dir)
                        for path in glob.glob(os.path.join(directory, REPORT_PATTERN))})
        bad_files = 0
        for name in names:
            paths = [os.path.join(directory, name) for directory in (first_dir, second_dir)]
            missing = [path for path in paths if not os.path.exists(path)]
            if missing:
                bad_files += 1
                print(f"{STATUS_MISSING:10s} {name}: not in {', '.join(missing)}")
                continue
            loaded = []
            for path in paths:
                with open(path, encoding="utf-8") as report_file:
                    loaded.append(normalize(json.load(report_file), ignored_keys))
            found = []
            differences(loaded[0], loaded[1], "$", found, limit)
            if not found:
                print(f"{STATUS_IDENTICAL:10s} {name}")
                continue
            bad_files += 1
            print(f"{STATUS_DIFFERENT:10s} {name}")
            for location, first_value, second_value in found:
                print(f"    {location}: {str(first_value)[:120]!s}  !=  {str(second_value)[:120]!s}")
        print(f"{len(names) - bad_files}/{len(names)} reports identical (ignoring {', '.join(sorted(ignored_keys))} "
              "and path prefixes)")
        return bad_files
    except Exception as error:
        raise RuntimeError(f"compare_directories failed: {error}") from error


def run_was_green(log_path):
    """Return True if a run_all.sh output file has an ALL GREEN line (the run finished and passed).

    Args:
        log_path: path of the run's output.
    """
    try:
        with open(log_path, encoding="utf-8", errors="replace") as log_file:
            return any(line.startswith(GREEN_MARKER) for line in log_file)
    except Exception as error:
        raise RuntimeError(f"run_was_green({log_path}) failed: {error}") from error


def log_started(log_path):
    """Return the creation time of a run's output file (its start), or its change time where there is none.

    Args:
        log_path: path of the run's output.
    """
    try:
        status = os.stat(log_path)
        return getattr(status, "st_birthtime", status.st_ctime)
    except Exception as error:
        raise RuntimeError(f"log_started({log_path}) failed: {error}") from error


def list_stale_reports(reports_dir, log_path):
    """Print STALE for each report in a directory last written before its run started; return their names.

    Args:
        reports_dir: reports directory of one run.
        log_path: that run's output file.
    """
    try:
        started = log_started(log_path)
        stale = sorted(os.path.basename(report_path)
                       for report_path in glob.glob(os.path.join(reports_dir, REPORT_PATTERN))
                       if os.path.getmtime(report_path) < started)
        for name in stale:
            print(f"{STATUS_STALE:10s} {name} in {reports_dir} (not rewritten by the run of {log_path})")
        return stale
    except Exception as error:
        raise RuntimeError(f"list_stale_reports({reports_dir}) failed: {error}") from error


def main(argv=None):
    """Compare the two report directories; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        ignored_keys = set(TIMING_KEYS) | set(arguments.ignore_key)
        if arguments.logs:
            failed_logs = [log_path for log_path in arguments.logs if not run_was_green(log_path)]
            if failed_logs:
                for log_path in failed_logs:
                    print(f"NOT GREEN  {log_path}: no {GREEN_MARKER} line, the run failed or was stopped")
                print("refusing to compare: the reports of a run that did not finish green may be stale")
                return NOT_GREEN_STATUS
            for reports_dir, log_path in zip((arguments.first, arguments.second), arguments.logs):
                list_stale_reports(reports_dir, log_path)
        return 1 if compare_directories(arguments.first, arguments.second, ignored_keys,
                                        arguments.max_differences) else 0
    except Exception as error:
        raise RuntimeError(f"compare_reports main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
