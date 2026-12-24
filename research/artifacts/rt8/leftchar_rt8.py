#!/usr/bin/env python3
"""RT8 focus 2 (trims): every character of the K = 3 font's cmap (plus a few uncovered ones) right before, and one
space before, a short-A grid division. The trimmed grid does not pad A, so the slots of the missing A positions
read the glyphs left of A; KDIV_COPY's last-resort rule must turn them into null slots whatever those glyphs are.

Each line is judged by test_abort_engines.Judge on the K = 3 font (WRONG / `=?` failures against the K-aware Oracle),
and whether it computes is compared with v3.0 on the same character before a two-digit division (the control: the
left guard decides alike, the divisor length must not matter).

Usage: python3 research/artifacts/rt8/leftchar_rt8.py [--versions 2.6.4,14.2.1,15.2.0] [--out leftchar]
"""

import argparse
import json
import os
import sys

from fontTools.ttLib import TTFont

import rt8lib
from rt8lib import test_abort_engines, test_abort_safety, test_harfbuzz

TEMPLATES = (("{c}5/373=", "{c}5/37="), ("{c} 5/373=", "{c} 5/37="), ("{c}{c}12/373=", "{c}{c}12/37="),
             ("1+1={c}5/373=", "1+1={c}5/37="), ("{c}=5/373=", "{c}=5/37="))
EXTRA = ("\u20e3", "\U0001F600", "\u0600", "\u0e01", "\u4e00", "\uac00", "\U0001D7CF")
EXAMPLES = 60


def characters(font_path):
    """Return the cmap characters of a font plus a few uncovered ones, without controls.

    Args:
        font_path: TTF path.
    """
    try:
        cmap = TTFont(font_path).getBestCmap()
        chars = [chr(code) for code in sorted(cmap) if code >= 0x20 and code not in (0x7F,)]
        return chars + list(EXTRA)
    except Exception as error:
        raise RuntimeError(f"characters failed: {error}") from error


def main(argv=None):
    """Shape, judge and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default="14.2.1")
        parser.add_argument("--out", default="leftchar")
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt8lib.STYLES:
            prefix = rt8lib.style_prefix(style)
            paths = rt8lib.font_paths(rt8lib.RELEASE_K3, style)
            chars = characters(paths["ttf"])
            rows = [(prefix + template.format(c=char), prefix + control.format(c=char))
                    for char in chars for template, control in TEMPLATES]
            judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
            fonts = {release: rt8lib.Font(release, style) for release in rt8lib.RELEASES}
            for engine in ["uharfbuzz"] + arguments.versions.split(","):
                def run(release, texts):
                    """Shape texts with one release on this engine; return [(names, clusters)].

                    Args:
                        release: RELEASE_K3 or RELEASE_V30.
                        texts: lines.
                    """
                    try:
                        if engine == "uharfbuzz":
                            return [fonts[release].shaper.shape_full(text)[:2] for text in texts]
                        return [(names, clusters) for _ok, names, clusters in rt8lib.probe_cases(
                            engine, fonts[release].paths["ttf"], [(text, None, None) for text in texts])]
                    except Exception as error:
                        raise RuntimeError(f"run({release}) failed: {error}") from error
                k3 = run(rt8lib.RELEASE_K3, [row[0] for row in rows])
                v30 = run(rt8lib.RELEASE_V30, [row[1] for row in rows])
                tally = {"lines": len(rows), "outcomes": {}, "qmark_failures": 0, "computes": 0,
                         "computes_differs_from_v30_control": 0, "bad": [], "differs": []}
                for (text, control), (names, clusters), (control_names, control_clusters) in zip(rows, k3, v30):
                    outcome, _seen, _agree = judge.judge(names, clusters, text)
                    states, marked, _agree = judge.judge_qmark(names, clusters, text, outcome)
                    failures = 0 if states is None else sum(states[key] for key in test_abort_safety.QMARK_FAILURES)
                    tally["outcomes"][outcome] = tally["outcomes"].get(outcome, 0) + 1
                    tally["qmark_failures"] += failures
                    shown = fonts[rt8lib.RELEASE_K3].decode(names, clusters, text)
                    computes = rt8lib.testlib.RESULT_OPEN in shown
                    control_computes = rt8lib.testlib.RESULT_OPEN in fonts[rt8lib.RELEASE_V30].decode(
                        control_names, control_clusters, control)
                    tally["computes"] += int(computes)
                    if (outcome == test_abort_safety.OUTCOME_WRONG or failures) and len(tally["bad"]) < EXAMPLES:
                        tally["bad"].append({"input": rt8lib.short(text, 80), "outcome": outcome,
                                             "qmark_failures": failures, "seen": rt8lib.short(shown, 120),
                                             "control_v30_computes": control_computes})
                    if computes != control_computes:
                        tally["computes_differs_from_v30_control"] += 1
                        if len(tally["differs"]) < EXAMPLES:
                            tally["differs"].append({"input": rt8lib.short(text, 80), "seen": rt8lib.short(shown, 120),
                                                     "control": rt8lib.short(control, 80)})
                key = f"{style} {engine}"
                report[key] = tally
                print(key, {name: tally[name] for name in ("lines", "outcomes", "qmark_failures", "computes",
                                                           "computes_differs_from_v30_control")}, flush=True)
                for example in tally["bad"][:8] + tally["differs"][:8]:
                    print("   ", example, flush=True)
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"leftchar_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
