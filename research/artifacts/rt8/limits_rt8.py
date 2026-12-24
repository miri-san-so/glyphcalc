#!/usr/bin/env python3
"""RT8 focus 5: limits of the K = 3 candidate.

  packed   n copies (1..--max-copies) of a division per line on the six rt4probe engines (fresh buffer, default
           op budget and max_len), plain and ss02, judged by test_abort_engines.Judge: the first n that is not all
           correct and the classes of every failing n (WRONG must be 0: a blank line is fail-closed). Also mixed
           lines: short sums first, then long divisions, so a cap that hits mid-line would show a partial line.
  growth   glyphs out / characters in (uharfbuzz) over 1- and 2-digit A by every B of 1..3 digits (with leading
           zeros), and 20-digit A by every B of 3 digits: the worst ratio found (the claim is 63.2x, `1/10=`).
  coretext n copies of the worst-growth division per line on CoreText (ctbatch), against uharfbuzz.

Usage: python3 research/artifacts/rt8/limits_rt8.py packed|growth|coretext [--release k3|v30]
"""

import argparse
import json
import os
import sys

import rt8lib
from rt8lib import test_abort_engines, test_abort_safety, test_harfbuzz

sys.modules.setdefault("rt7lib", rt8lib)
import rt7_ct_rt7  # noqa: E402

rt7_ct_rt7.CTBATCH = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/build/ctbatch"
PACKED_BODIES = ("12345678901234567890/373=", "12345678901234567890/77=", "1/373=", "1000/373=", "1/100=",
                 "1/10=", "99999999999999999999/999=", "1/998=")
MIXED_LINES = (("1+1= " * 30) + "12345678901234567890/373= " * 12, "12345678901234567890/373= " * 9 + "2+2=",
               "1/100= " * 40 + "2+3=", "2+3= " + "12345678901234567890/999= " * 11 + "4+5=")


def judge_line(judge, names, clusters, text):
    """Return the outcome class of one shaping plus the `=?` failure count.

    Args:
        judge: test_abort_engines.Judge.
        names: glyph names.
        clusters: clusters.
        text: input line.
    """
    try:
        outcome, _seen, _agree = judge.judge(names, clusters, text)
        states, _marked, _agree = judge.judge_qmark(names, clusters, text, outcome)
        failures = 0 if states is None else sum(states[state] for state in test_abort_safety.QMARK_FAILURES)
        return outcome, failures
    except Exception as error:
        raise RuntimeError(f"judge_line failed: {error}") from error


def packed(release, max_copies, versions):
    """Run the packed-line check; return the report.

    Args:
        release: RELEASE_K3 or RELEASE_V30.
        max_copies: largest n.
        versions: rt4probe versions.
    """
    try:
        report = {}
        for style in rt8lib.STYLES:
            paths = rt8lib.font_paths(release, style)
            prefix = rt8lib.style_prefix(style)
            for features in ("", "ss02"):
                judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"],
                                                 test_harfbuzz.STYLE_BOUNDARY[style], remainder_form=bool(features))
                lines = []
                for body in PACKED_BODIES:
                    lines += [(body, copies, " ".join([prefix + body] * copies)) for copies in range(1, max_copies + 1)]
                lines += [("mixed", index, line if not prefix else " ".join(prefix + piece for piece in line.split()))
                          for index, line in enumerate(MIXED_LINES)]
                for version in versions:
                    shaped = rt8lib.probe_cases(version, paths["ttf"], [(text, None, None) for _b, _c, text in lines],
                                                features)
                    summary = {}
                    for (body, copies, text), (_ok, names, clusters) in zip(lines, shaped):
                        outcome, failures = judge_line(judge, names, clusters, text)
                        row = summary.setdefault(body, {"first_not_correct": None, "classes": {}, "qmark_failures": 0,
                                                        "glyphs_at_first": None})
                        row["classes"][outcome] = row["classes"].get(outcome, 0) + 1
                        row["qmark_failures"] += failures
                        if outcome != test_abort_safety.OUTCOME_CORRECT and row["first_not_correct"] is None:
                            row["first_not_correct"] = copies
                            row["glyphs_at_first"] = len(names)
                    key = f"{release} {style} {features or 'plain'} {version}"
                    report[key] = summary
                    print(key, {body: (row["first_not_correct"], row["classes"], row["qmark_failures"])
                                for body, row in summary.items()}, flush=True)
        return report
    except Exception as error:
        raise RuntimeError(f"packed failed: {error}") from error


def growth(release):
    """Return the worst growth ratios found with uharfbuzz.

    Args:
        release: RELEASE_K3 or RELEASE_V30.
    """
    try:
        report = {}
        for style in rt8lib.STYLES + (rt8lib.STYLE_LCD,):
            font = rt8lib.Font(release, style)
            prefix = rt8lib.style_prefix(style)
            lefts = [str(value) for value in range(10)] + ["10", "99", "00", "12345678901234567890", "9" * 20, "0" * 20]
            rights = [str(value) for value in range(1, 1000)] + [str(value).zfill(3) for value in range(1, 100)]
            rights += [str(value).zfill(2) for value in range(1, 10)]
            ranked = []
            for left in lefts:
                for right in rights:
                    for features in (None, {"ss02": True}):
                        text = f"{prefix}{left}/{right}="
                        names, _clusters, _ok = font.shaper.shape_full(text, features)
                        ranked.append((len(names) / len(text), len(names), text, bool(features)))
            ranked.sort(reverse=True)
            report[style] = [{"ratio": round(ratio, 2), "glyphs": glyphs, "input": text, "ss02": ss02}
                             for ratio, glyphs, text, ss02 in ranked[:12]]
            print(release, style, report[style][:4], flush=True)
        return report
    except Exception as error:
        raise RuntimeError(f"growth failed: {error}") from error


def coretext(release):
    """Return CoreText against uharfbuzz on packed lines of the worst divisions.

    Args:
        release: RELEASE_K3 or RELEASE_V30.
    """
    try:
        report = {}
        for style in rt8lib.STYLES:
            font = rt8lib.Font(release, style)
            prefix = rt8lib.style_prefix(style)
            lines = []
            for body in ("1/10=", "1/100=", "1/998=", "12345678901234567890/373=", "5/007="):
                for copies in (1, 2, 5, 10, 20, 40, 80, 160):
                    lines.append(" ".join([prefix + body] * copies))
            lines += [" " * 10000 + prefix + "1/100=", " " * 10235 + prefix + "1/100=", "x" * 9990 + " " + prefix + "1/998="]
            shaped = rt7_ct_rt7.coretext(font.paths["ttf"], lines)
            rows = []
            for text, (names, clusters) in zip(lines, shaped):
                seen_ct = rt7_ct_rt7.render(font, text, names, clusters)
                seen_hb = font.shape(text)[0]
                expected = font.expected(text)
                rows.append({"input": rt8lib.short(text, 80), "utf16": len(text), "ct_glyphs": len(names),
                             "ratio": round(len(names) / len(text), 2), "ct_equals_hb": seen_ct == seen_hb,
                             "ct_equals_oracle": seen_ct == expected, "ct": rt8lib.short(seen_ct, 160)})
            report[style] = rows
            for row in rows:
                if not row["ct_equals_oracle"]:
                    print(release, style, "MISMATCH", row, flush=True)
            print(release, style, "rows", len(rows), "ct == oracle", sum(row["ct_equals_oracle"] for row in rows),
                  "max ratio", max(row["ratio"] for row in rows), flush=True)
        return report
    except Exception as error:
        raise RuntimeError(f"coretext failed: {error}") from error


def main(argv=None):
    """Run one check and write results/limits-<check>-<release>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("check", choices=("packed", "growth", "coretext"))
        parser.add_argument("--release", default=rt8lib.RELEASE_K3)
        parser.add_argument("--max-copies", type=int, default=80)
        parser.add_argument("--versions", default=",".join(rt8lib.PROBE_VERSIONS))
        arguments = parser.parse_args(argv)
        if arguments.check == "packed":
            report = packed(arguments.release, arguments.max_copies, arguments.versions.split(","))
        elif arguments.check == "growth":
            report = growth(arguments.release)
        else:
            report = coretext(arguments.release)
        rt8lib.ensure_dir(rt8lib.RESULTS)
        path = os.path.join(rt8lib.RESULTS, f"limits-{arguments.check}-{arguments.release}.json")
        if arguments.check == "packed" and arguments.versions != ",".join(rt8lib.PROBE_VERSIONS):
            path = path.replace(".json", f"-{arguments.versions.replace(',', '_')}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"limits_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
