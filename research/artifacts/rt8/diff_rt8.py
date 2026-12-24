#!/usr/bin/env python3
"""RT8 focus 3: does the K = 3 candidate (compacted GSUB, class-based format 2 subtables, grid trims) draw anything
different from the released v3.0 fonts on + - × lines and on every context that is not a 3-digit division?

For every corpus line and style, both fonts are shaped (uharfbuzz in process, and with --engines the rt4probe
builds) and the reader's view is compared (decoded text with results bracketed and `=?` marked). A difference is
EXPECTED when the K = 3 Oracle and the v3.0 Oracle render the line differently (a 3-digit divisor), and the
candidate then matches its Oracle; any other difference is UNEXPLAINED.

Corpora: RT7's fuzz groups (tier, prose, template, emoji, guard, carry; rt7_fuzz_mark.py), RT7's keycap and
hidden-ignorable insertions (rt7_engines_rt7.py: TAG characters, FVS1..4, CGJ, VS15/16, ZWJ, keycap at every
position of 21 bases), test_abort_engines' corpus, and RT8's mixed lines (a division next to + - × and inside
chains, which the new PAD_OPERANDS subtable could touch).

Usage: python3 research/artifacts/rt8/diff_rt8.py [--count 600] [--engines uharfbuzz,2.6.4,...] [--jobs 1] [--out diff]
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time

import rt8lib
from rt8lib import test_abort_engines, test_harfbuzz

sys.modules.setdefault("rt7lib", rt8lib)
import rt7_engines_rt7  # noqa: E402
import rt7_fuzz_mark  # noqa: E402

EXAMPLES = 40
SS02 = "ss02"
FUZZ_GROUPS = ("tier", "prose", "template", "emoji", "guard", "carry")
MIXED_BASES = ("1+12/345=", "12/345+6=", "12/345/678=", "12/345\u00d72=", "2\u00d712/345=", "12/34/567=",
               "1.5/125=", "-12/125=", "12/125.5=", "12/-125=", "12/1 25=", "12/125=+1=", "1+1=12/125=",
               "1+2+3+4=", "12345678901234567890+1=", "99\u00d799=", "1234\u00d75678=", "100-1=", "0.5+0.25=",
               "12/125= 3+4= 5\u00d76=", "1-12/125=", "12/125-1=", "+12/125=", "12/125=7", "12/125= 7",
               "1/2/3=", "1+1/125=", "125/1+1=", "12\u00f7125+1=", "1+12\u00f7125=", "12/125\u00d7125=",
               "12345678901234567890/123+1=", "1+12345678901234567890/123=", "1" * 161 + "+12/125=",
               "12/125+" + "1" * 161 + "=", "12/7+1=", "1+12/7=", "12/37+1=", "1+12/37=", "1.25/125=",
               "12/125.=", "12./125=", "0.5/100=", "12/0.5=")


def mixed_lines(style):
    """Return [("mixed", line)] of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = rt8lib.style_prefix(style)
        return [("mixed", prefix + base) for base in MIXED_BASES]
    except Exception as error:
        raise RuntimeError(f"mixed_lines failed: {error}") from error


def corpus(style, count, seed):
    """Return [(group, line)] of one style, without duplicates.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        count: lines per fuzz group.
        seed: random seed.
    """
    try:
        lines = rt7_fuzz_mark.corpus(style, count, seed, FUZZ_GROUPS)
        lines += [("keycap:" + name, text) for name, text in rt7_engines_rt7.lines_for(style)]
        lines += [("hidden:" + name, text)
                  for name, text in rt7_engines_rt7.lines_for(style, rt7_engines_rt7.HIDDEN_PIECES)]
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        lines += [("abort", text) for text in test_abort_engines.corpus(20, boundary, 20, True)]
        lines += mixed_lines(style)
        seen, unique = set(), []
        for group, text in lines:
            if text not in seen:
                seen.add(text)
                unique.append((group, text))
        return unique
    except Exception as error:
        raise RuntimeError(f"corpus({style}) failed: {error}") from error


def compare_task(task):
    """Worker: shape a chunk with both fonts on one engine; return the tally.

    Args:
        task: {"style", "lines", "engine" ("uharfbuzz" or a version), "features"}.
    """
    try:
        style, engine, features = task["style"], task["engine"], task["features"]
        fonts = {release: rt8lib.Font(release, style) for release in rt8lib.RELEASES}
        texts = [text for _group, text in task["lines"]]
        seen = {}
        for release, font in fonts.items():
            if engine == "uharfbuzz":
                seen[release] = [font.shape(text, {SS02: True} if features else None)[0] for text in texts]
            else:
                shaped = rt8lib.probe_cases(engine, font.paths["ttf"], [(text, None, None) for text in texts],
                                            features)
                seen[release] = [font.decode(names, clusters, text) for text, (_ok, names, clusters) in
                                 zip(texts, shaped)]
        tally = {"lines": len(texts), "same": 0, "expected": 0, "expected_bad": 0, "unexplained": 0,
                 "examples": [], "groups": {}}
        for index, (group, text) in enumerate(task["lines"]):
            group_row = tally["groups"].setdefault(group.split(":")[0], [0, 0])
            group_row[0] += 1
            if seen[rt8lib.RELEASE_K3][index] == seen[rt8lib.RELEASE_V30][index]:
                tally["same"] += 1
                continue
            group_row[1] += 1
            oracle_k3 = fonts[rt8lib.RELEASE_K3].expected(text, bool(features))
            oracle_v30 = fonts[rt8lib.RELEASE_V30].expected(text, bool(features))
            if oracle_k3 != oracle_v30:
                if seen[rt8lib.RELEASE_K3][index] == oracle_k3:
                    tally["expected"] += 1
                    continue
                tally["expected_bad"] += 1
                kind = "expected_bad"
            else:
                tally["unexplained"] += 1
                kind = "unexplained"
            if len(tally["examples"]) < EXAMPLES:
                tally["examples"].append({"kind": kind, "group": group, "input": rt8lib.short(text, 200),
                                          "k3": rt8lib.short(seen[rt8lib.RELEASE_K3][index], 240),
                                          "v30": rt8lib.short(seen[rt8lib.RELEASE_V30][index], 240),
                                          "oracle_k3": rt8lib.short(oracle_k3, 240)})
        return {"style": style, "engine": engine, "features": features, "tally": tally}
    except Exception as error:
        raise RuntimeError(f"compare_task({task['style']}, {task['engine']}) failed: {error}") from error


def main(argv=None):
    """Run the differential and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--count", type=int, default=600)
        parser.add_argument("--seed", type=int, default=8)
        parser.add_argument("--engines", default="uharfbuzz")
        parser.add_argument("--features", default=",ss02")
        parser.add_argument("--jobs", type=int, default=1)
        parser.add_argument("--split", type=int, default=4)
        parser.add_argument("--out", default="diff")
        arguments = parser.parse_args(argv)
        started = time.time()
        tasks = []
        for style in rt8lib.STYLES:
            lines = corpus(style, arguments.count, arguments.seed)
            for engine in arguments.engines.split(","):
                for features in arguments.features.split(","):
                    for part in range(arguments.split):
                        tasks.append({"style": style, "engine": engine, "features": features,
                                      "lines": lines[part::arguments.split]})
        totals = {}
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            for result in pool.map(compare_task, tasks):
                key = f"{result['engine']} {result['style']} {result['features'] or 'plain'}"
                total = totals.setdefault(key, {"lines": 0, "same": 0, "expected": 0, "expected_bad": 0,
                                                "unexplained": 0, "examples": [], "groups": {}})
                tally = result["tally"]
                for name in ("lines", "same", "expected", "expected_bad", "unexplained"):
                    total[name] += tally[name]
                total["examples"] += tally["examples"][:max(EXAMPLES - len(total["examples"]), 0)]
                for group, (count, differ) in tally["groups"].items():
                    row = total["groups"].setdefault(group, [0, 0])
                    row[0] += count
                    row[1] += differ
                print(time.strftime("%H:%M:%S"), key, tally["lines"], flush=True)
        report = {"arguments": vars(arguments), "seconds": round(time.time() - started, 1), "runs": totals}
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        for key, total in totals.items():
            print(key, {name: total[name] for name in ("lines", "same", "expected", "expected_bad", "unexplained")})
            for example in total["examples"][:6]:
                print("   ", example)
        print("seconds", report["seconds"])
        return 0
    except Exception as error:
        print(f"diff_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
