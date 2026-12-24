#!/usr/bin/env python3
"""RT8: marks, joiners, keycaps and HarfBuzz-hidden ignorables (RT6-B's 22 inserts, RT7's keycap and hidden sets)
at every position of three-digit-divisor lines, on uharfbuzz and the rt4probe engines, K = 3 candidate.

Each line is judged by test_abort_engines.Judge (WRONG / pending / correct against the K-aware Oracle, which skips
default-ignorables) and by the `=?` states. Control: the same insertion into the line with a two-digit divisor
(`1000/37=` for `1000/373=`) on the K = 3 font and on v3.0, so a computing class can be told apart from one that
3-digit divisors add.

Usage: python3 research/artifacts/rt8/marks_rt8.py [--versions 2.6.4,15.2.0] [--out marks]
"""

import argparse
import json
import os
import sys

import rt8lib
from rt8lib import test_abort_engines, test_abort_safety, test_harfbuzz

INSERTS = {
    "acute": "\u0301", "diaeresis": "\u0308", "keycap": "\u20e3", "macron": "\u0304", "zwj": "\u200d",
    "zwnj": "\u200c", "wj": "\u2060", "shy": "\u00ad", "cgj": "\u034f", "vs15": "\ufe0e", "vs16": "\ufe0f",
    "lrm": "\u200e", "rlm": "\u200f", "zwsp": "\u200b", "nbsp": "\u00a0", "nnbsp": "\u202f", "thin": "\u2009",
    "bom": "\ufeff", "alm": "\u061c", "overline": "\u0305", "dot_above": "\u0307", "comb_low_line": "\u0332",
    "vs16_keycap": "\ufe0f\u20e3", "tag_space": "\U000e0020", "tag_one": "\U000e0031", "tag_a": "\U000e0061",
    "cancel_tag": "\U000e007f", "language_tag": "\U000e0001", "fvs1": "\u180b", "fvs2": "\u180c", "fvs3": "\u180d",
    "fvs4": "\u180f", "hangul_filler": "\u3164", "mvs": "\u180e", "ellipsis": "\u2026", "invisible_times": "\u2062",
    "function_application": "\u2061",
}
BASES = (("1000/373=", "1000/37="), ("5/007=", "5/07="), ("12345678901234567890/123=", "12345678901234567890/12="),
         ("1/998=", "1/98="), ("100/999=", "100/99="), ("2+2= 1000/373=5", "2+2= 1000/37=5"))


def lines_for(style):
    """Return [(insert name, base index, line with a 3-digit B, control line with a 2-digit B)].

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = rt8lib.style_prefix(style)
        out = []
        for base_index, (base, control) in enumerate(BASES):
            body, control_body = prefix + base, prefix + control
            for name, piece in INSERTS.items():
                for position in range(len(prefix), len(body) + 1):
                    line = body[:position] + piece + body[position:]
                    # the control gets the piece at the same place relative to the operator
                    shift = 0 if position <= body.index("/") + 1 else len(body) - len(control_body)
                    control_position = max(len(prefix), min(position - shift, len(control_body)))
                    control_line = control_body[:control_position] + piece + control_body[control_position:]
                    out.append((name, base_index, line, control_line))
        return out
    except Exception as error:
        raise RuntimeError(f"lines_for failed: {error}") from error


def main(argv=None):
    """Shape and judge; write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default="2.6.4,15.2.0")
        parser.add_argument("--out", default="marks")
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt8lib.STYLES:
            rows = lines_for(style)
            judges = {release: test_abort_engines.Judge(rt8lib.font_paths(release, style)["ttf"],
                                                        rt8lib.font_paths(release, style)["display_map"],
                                                        test_harfbuzz.STYLE_BOUNDARY[style])
                      for release in rt8lib.RELEASES}
            fonts = {release: rt8lib.Font(release, style) for release in rt8lib.RELEASES}
            for engine in ["uharfbuzz"] + arguments.versions.split(","):
                tally = {"lines": len(rows), "outcomes": {}, "qmark_failures": 0, "computes_k3": 0,
                         "computes_control_k3": 0, "computes_control_v30": 0, "bad": [], "class_new": []}
                shaped = {}
                for release, column in ((rt8lib.RELEASE_K3, 2), (rt8lib.RELEASE_K3 + "c", 3),
                                        (rt8lib.RELEASE_V30 + "c", 3)):
                    font_release = release.rstrip("c")
                    texts = [row[column] for row in rows]
                    if engine == "uharfbuzz":
                        shaped[release] = [fonts[font_release].shaper.shape_full(text)[:2] for text in texts]
                    else:
                        shaped[release] = [(names, clusters) for _ok, names, clusters in rt8lib.probe_cases(
                            engine, fonts[font_release].paths["ttf"], [(text, None, None) for text in texts])]
                for index, (name, base_index, line, control_line) in enumerate(rows):
                    names, clusters = shaped[rt8lib.RELEASE_K3][index]
                    outcome, seen, _agree = judges[rt8lib.RELEASE_K3].judge(names, clusters, line)
                    states, marked, _agree = judges[rt8lib.RELEASE_K3].judge_qmark(names, clusters, line, outcome)
                    tally["outcomes"][outcome] = tally["outcomes"].get(outcome, 0) + 1
                    failures = 0 if states is None else sum(states[key] for key in test_abort_safety.QMARK_FAILURES)
                    tally["qmark_failures"] += failures
                    k3_computes = rt8lib.testlib.RESULT_OPEN in fonts[rt8lib.RELEASE_K3].decode(names, clusters, line)
                    control_k3 = rt8lib.testlib.RESULT_OPEN in fonts[rt8lib.RELEASE_K3].decode(
                        *shaped[rt8lib.RELEASE_K3 + "c"][index], control_line)
                    control_v30 = rt8lib.testlib.RESULT_OPEN in fonts[rt8lib.RELEASE_V30].decode(
                        *shaped[rt8lib.RELEASE_V30 + "c"][index], control_line)
                    tally["computes_k3"] += int(k3_computes)
                    tally["computes_control_k3"] += int(control_k3)
                    tally["computes_control_v30"] += int(control_v30)
                    shown = fonts[rt8lib.RELEASE_K3].decode(names, clusters, line)
                    if outcome == test_abort_safety.OUTCOME_WRONG or failures:
                        if len(tally["bad"]) < 60:
                            tally["bad"].append({"insert": name, "input": rt8lib.short(line, 120), "outcome": outcome,
                                                 "qmark_failures": failures, "seen": rt8lib.short(shown, 160),
                                                 "control_v30_computes": control_v30})
                    if k3_computes != control_v30 and len(tally["class_new"]) < 60:
                        tally["class_new"].append({"insert": name, "input": rt8lib.short(line, 120),
                                                   "seen": rt8lib.short(shown, 160), "control": control_line,
                                                   "control_v30_computes": control_v30})
                key = f"{style} {engine}"
                report[key] = tally
                print(key, {item: tally[item] for item in ("lines", "outcomes", "qmark_failures", "computes_k3",
                                                            "computes_control_k3", "computes_control_v30")},
                      "bad", len(tally["bad"]), "class_new", len(tally["class_new"]), flush=True)
                for example in tally["bad"][:10]:
                    print("   BAD", example)
                for example in tally["class_new"][:6]:
                    print("   NEWCLASS", example)
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"marks_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
