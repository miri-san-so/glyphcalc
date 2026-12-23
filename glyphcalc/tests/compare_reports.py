#!/usr/bin/env python3
"""Compare two sets of test reports (tests/reports/*.json), ignoring timing fields and path prefixes.

Usage:
    python3 tests/compare_reports.py REPORTS_A REPORTS_B [--ignore-key KEY ...] [--max-differences K]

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


def main(argv=None):
    """Compare the two report directories; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        ignored_keys = set(TIMING_KEYS) | set(arguments.ignore_key)
        return 1 if compare_directories(arguments.first, arguments.second, ignored_keys,
                                        arguments.max_differences) else 0
    except Exception as error:
        raise RuntimeError(f"compare_reports main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
