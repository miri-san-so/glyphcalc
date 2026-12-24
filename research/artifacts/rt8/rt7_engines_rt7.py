#!/usr/bin/env python3
"""RT7: the keycap fix (U+20E3 and VS16 are covered, inert glyphs since v3.0) on every real HarfBuzz engine.

Each base line gets one inserted piece (VS16, U+20E3, VS16 + U+20E3, VS15, ZWJ, CGJ) at every position. Every
line is shaped at the engine's default budgets with the RC font and the v2.1 font on rt4probe 2.6.4 .. 15.2.0 and
judged against the Oracle (test_abort_engines.Judge, with the `=?` states). A line the Oracle calls WRONG is read
again: if what is drawn equals the Oracle's rendering of the same line with the invisible pieces (VS15, VS16,
ZWJ, CGJ) removed, a reader sees a correct line (COSMETIC: the engine skipped an invisible character); otherwise
it is kept as WRONG.

Usage: python3 research/artifacts/rt7/engines_rt7.py [--versions 2.6.4,...] [--out NAME]
"""

import argparse
import json
import os
import sys

import rt7lib
from rt7lib import constants, test_abort_engines, test_abort_safety, test_harfbuzz

PIECES = {"VS16": "\ufe0f", "KEYCAP": "\u20e3", "VS16+KEYCAP": "\ufe0f\u20e3", "VS15": "\ufe0e", "ZWJ": "\u200d",
          "CGJ": "\u034f"}
HIDDEN_PIECES = {"TAG_SPACE": "\U000e0020", "TAG_DIGIT_ONE": "\U000e0031", "TAG_SMALL_A": "\U000e0061",
                 "CANCEL_TAG": "\U000e007f", "LANGUAGE_TAG": "\U000e0001", "FVS1": "\u180b", "FVS3": "\u180d",
                 "FVS4": "\u180f", "HANGUL_FILLER": "\u3164", "HALFWIDTH_HANGUL_FILLER": "\uffa0"}
PIECE_SETS = {"keycap": PIECES, "hidden": HIDDEN_PIECES}
INVISIBLE = ("\ufe0f", "\ufe0e", "\u200d", "\u034f")
BASES = ("1234+1=", "2+2=5", "2+2= 5", "1+1= 1000/7=", "12\u00d734=", "100/7=", "1" * 21 + "+1=", "1" * 161 + "+1=",
         " -3+5=", "1.5+2=", "9" * 20 + "+1=", "2+2= 3+4=", "5\u00d7" + "3" * 21 + "=",
         "12345678901234567890\u00d79=", "1234\u00d75678=", "98765432109876543210/7=", "22/7=", "17\u00f75=",
         "99999999999999999999\u00d799999999999999999999=", "1.25-0.75=", "1+2+3+4=")
EXAMPLES = 40


def lines_for(style, pieces=None):
    """Return [(piece name, line)] of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        pieces: {name: inserted text}; PIECES (the keycap set) when None.
    """
    try:
        prefix = rt7lib.style_prefix(style)
        out = []
        for base in BASES:
            body = prefix + base if not base.startswith(" ") else (prefix or " ") + base.lstrip()
            for name, piece in (pieces or PIECES).items():
                positions = range(len(prefix), len(body) + 1)
                if len(body) > 40:
                    positions = sorted(set(list(range(len(prefix), len(prefix) + 3)) + [len(body) // 2, len(body) - 4,
                                                                                         len(body) - 3, len(body) - 2,
                                                                                         len(body) - 1, len(body)]))
                for position in positions:
                    out.append((name, body[:position] + piece + body[position:]))
        return out
    except Exception as error:
        raise RuntimeError(f"lines_for failed: {error}") from error


def main(argv=None):
    """Shape every line on every engine with both releases; judge; print and save.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--versions", default=",".join(rt7lib.PROBE_VERSIONS))
        parser.add_argument("--out", default="engines")
        parser.add_argument("--pieces", default="keycap", choices=sorted(PIECE_SETS))
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt7lib.STYLES:
            lines = lines_for(style, PIECE_SETS[arguments.pieces])
            boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            judges = {release: test_abort_engines.Judge(rt7lib.font_paths(release, style)["ttf"],
                                                        rt7lib.font_paths(release, style)["display_map"], boundary)
                      for release in rt7lib.RELEASES}
            oracle = judges[rt7lib.RELEASE_RC].oracle
            for version in arguments.versions.split(","):
                entry = {"lines": len(lines), "outcomes": {}, "states": dict.fromkeys(test_abort_safety.QMARK_STATES, 0),
                         "wrong": [], "cosmetic": [], "false_mark": [], "differs_v21": 0,
                         "wrong_count": 0, "cosmetic_count": 0}
                shaped = {release: rt7lib.probe_cases(version, rt7lib.font_paths(release, style)["ttf"],
                                                      [(text, None, None) for _name, text in lines])
                          for release in rt7lib.RELEASES}
                for index, (name, text) in enumerate(lines):
                    results = {}
                    for release in rt7lib.RELEASES:
                        _ok, names, clusters = shaped[release][index]
                        outcome, seen, _agree = judges[release].judge(names, clusters, text)
                        results[release] = (outcome, seen, names, clusters)
                    outcome, seen, names, clusters = results[rt7lib.RELEASE_RC]
                    entry["outcomes"][outcome] = entry["outcomes"].get(outcome, 0) + 1
                    entry["differs_v21"] += int(seen != results[rt7lib.RELEASE_V21][1])
                    record = {"piece": name, "input": rt7lib.short(text, 120), "rc": rt7lib.short(seen, 160),
                              "v21": rt7lib.short(results[rt7lib.RELEASE_V21][1], 160),
                              "v21_outcome": results[rt7lib.RELEASE_V21][0]}
                    if outcome == test_abort_safety.OUTCOME_WRONG:
                        stripped = "".join(character for character in text if character not in INVISIBLE)
                        visible_seen = "".join(character for character in seen if character not in INVISIBLE)
                        kind = "cosmetic" if visible_seen == oracle.render(stripped) else "wrong"
                        entry[f"{kind}_count"] += 1
                        target = entry[kind]
                        if len(target) < EXAMPLES:
                            target.append(record)
                        continue
                    states, marked, _marked_agree = judges[rt7lib.RELEASE_RC].judge_qmark(names, clusters, text, outcome)
                    for state, count in states.items():
                        entry["states"][state] += count
                    if states[test_abort_safety.QMARK_FALSE_MARK] and len(entry["false_mark"]) < EXAMPLES:
                        entry["false_mark"].append(dict(record, marked=rt7lib.short(
                            marked.replace(constants.QMARK_SENTINEL, rt7lib.MARK_TEXT), 160)))
                report[f"{style} {version}"] = entry
                print(f"[{style[:3]} {version}] {entry['outcomes']} WRONG-looking {entry['wrong_count']} "
                      f"cosmetic {entry['cosmetic_count']} FALSE_MARK {entry['states'][test_abort_safety.QMARK_FALSE_MARK]} "
                      f"MISLEADING {entry['states'][test_abort_safety.QMARK_MISLEADING]} differs_v21 {entry['differs_v21']}")
                for record in entry["wrong"][:6]:
                    print("    WRONG", record)
                for record in entry["cosmetic"][:3]:
                    print("    COSMETIC", record)
                for record in entry["false_mark"][:4]:
                    print("    FALSE_MARK", record)
        with open(os.path.join(rt7lib.ensure_dir(rt7lib.RESULTS), f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"engines_rt7 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
