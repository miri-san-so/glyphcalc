#!/usr/bin/env python3
"""RT8 focus 4: slash text with a three-digit second part (times, ratios, scores, page ranges, paths, URLs,
fractions in prose, dates with and without a year). Each line is shaped with uharfbuzz on the K = 3 candidate and
on v3.0, in Regular and Strict (Strict as typed, and after a leading space and after a leading '= '), and the
script lists what computes. A line "computes" when the seen text holds a bracketed result.

Classes: "date-no-year" (computes by user decision D61), "date-year" (must not compute), "new" (computes with
K = 3, not with v3.0), "same" (computes with both). The report reads the "new" list by hand.

Usage: python3 research/artifacts/rt8/misread_rt8.py [--out misread]
"""

import argparse
import json
import os
import sys

import rt8lib
from rt8lib import testlib

DATE_NO_YEAR = ("12/25=", "31/12=", "12/31=", "1/31=", "due 03/15=", "On 12/25= we eat", "12/025=", "001/365=")
DATE_YEAR = ("12/25/2024=", "25/12/2024=", "2024/12/25=", "12/25/24=", "25/12/24=", "1/1/25=", "24/12/024=",
             "12/2024=", "12/024=", "Dec 25/2024=", "2024/365=", "25.12/2024=", "12-25/2024=", "12/25-2024=",
             "12/25 2024=", "2024 12/25=", "FY2024 12/365=", "1/12/100=", "12/24/100=", "9/11/2001=",
             "24/7/365=", "20/12/100=", "12/25/=", "/12/25=")
OTHER = ("3/125=", "12/100=", "p. 12/365=", "page 12/365=", "pp. 12/365=", "p.12/365=", "1/128= inch", "3/128=in",
         "1/128\u2033=", "12/365=", "day 12/365=", "score 101/120=", "score: 87/100=", "87/100=good", "87/100= good",
         "/usr/lib/128=", "a/b/123=", "http://x.com/12/345=", "example.com/api/v1/123=", "?id=12/345=",
         "C:\\dir\\12/345=", "~/files/12/345=", "./12/345=", "../12/345=", "/12/345=", "12/345/=",
         "version 1/100=", "16/100=", "12:30/100=", "1/125 s=", "f/125=", "1/125=s", "ISO 100/125=",
         "100/125/160=", "1/100th=", "50/50=", "100/200=", "#12/345=", "\u211612/345=", "$12/345=", "12/345%=",
         "12%/345=", "\u20ac12/345=", "12/345=?", "1/365=0.27%", "12/365=0.03", "12/365= 0.03", "12/365=\u2014",
         "12/365=-", "12/365=.", "(12/365=)", "[12/365=]", "\"12/365=\"", "'12/365='", "12/365=,", "x=12/365=",
         "y=1/128=", "bit 128/256=", "1/1000=", "1/0100=", "12/365 =", "12 /365=", "12/ 365=", "12 / 365 =",
         "km 123/456=", "Room 12/345=", "Apt 4/123=", "ext 12/345=", "12-345/678=", "1-800/555=", "555/123=4567",
         "12/345=6", "12/345=6/7", "12/345==", "12/345=>", "12/345=<", "12/345=]", "12/345=a", "x/123=",
         "0/123=", "00/000=", "1.0/125=", "1,000/125=", "1 000/125=", "1'000/125=", "1_000/125=", "3 1/128=",
         "1 1/128= in", "1/128=\u00a0in", "Q3/100=", "3/100=Q", "48/128=37.5%", "640/480=", "1920/1080=",
         "1080/720=", "4/3=", "16/9=", "24/365=", "7/365=", "52/365=", "365/7=", "100/365=", "200/400= 50%",
         "rate 120/180=", "BP 120/80=", "BP 120/180=", "120/80=", "1/100s=", "1/250=", "1/500=", "f/1.8=",
         "1/60=", "33/100=", "x 33/100=", "2/3 of 999/1000=", "\u00bd/128=", "12\u2044345=", "12\u2215345=",
         "12\uff0f345=", "12\u00f7345=", "12 \u00f7 345 =", "12\u00f7345 =", "\u2212 12/345=", "-12/345=",
         "12/345=\u200b5", "12/345=\u00a05", "12/345= \u20135", "12/345=\u20265", "12/345=\u2026",
         "12/345\u2026=", "\u202612/345=")
SS02 = {"ss02": True}


def computes(seen):
    """Return True when a rendering shows a result.

    Args:
        seen: rendering from rt8lib.Font.shape (results bracketed).
    """
    try:
        return testlib.RESULT_OPEN in seen
    except Exception as error:
        raise RuntimeError(f"computes failed: {error}") from error


def variants(style, text):
    """Return the typed forms of one line in a style: as typed, and for Strict also after a space and after '= '.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        text: the line.
    """
    try:
        if style == rt8lib.constants.STYLE_STRICT:
            return [text, " " + text, "= " + text, "=" + text]
        return [text, "x " + text]
    except Exception as error:
        raise RuntimeError(f"variants failed: {error}") from error


def main(argv=None):
    """Shape the corpus and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--out", default="misread")
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt8lib.STYLES:
            fonts = {release: rt8lib.Font(release, style) for release in rt8lib.RELEASES}
            rows = []
            for kind, lines in (("date-no-year", DATE_NO_YEAR), ("date-year", DATE_YEAR), ("other", OTHER)):
                for base in lines:
                    for text in variants(style, base):
                        k3, _aborted = fonts[rt8lib.RELEASE_K3].shape(text)
                        v30, _aborted = fonts[rt8lib.RELEASE_V30].shape(text)
                        k3_ss02, _aborted = fonts[rt8lib.RELEASE_K3].shape(text, SS02)
                        oracle = fonts[rt8lib.RELEASE_K3].expected(text)
                        rows.append({"kind": kind, "input": text, "k3": k3, "k3_ss02": k3_ss02, "v30": v30,
                                     "k3_computes": computes(k3), "v30_computes": computes(v30),
                                     "k3_matches_oracle": k3 == oracle})
            report[style] = rows
            computing = [row for row in rows if row["k3_computes"]]
            print(f"== {style}: {len(rows)} lines, K3 computes {len(computing)}, "
                  f"of which new vs v3.0 {sum(1 for row in computing if not row['v30_computes'])}, "
                  f"oracle mismatches {sum(1 for row in rows if not row['k3_matches_oracle'])}")
            for row in computing:
                flag = "NEW " if not row["v30_computes"] else "same"
                print(f"  {flag} {row['kind']:12} {row['input']!r:28} -> {row['k3']}   ss02 {row['k3_ss02']}")
            for row in rows:
                if not row["k3_matches_oracle"]:
                    print("  ORACLE MISMATCH", row)
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"misread_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
