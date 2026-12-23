#!/usr/bin/env python3
"""RT7: CoreText (ctbatch) on the right-guard rows of browser_rt7 (a written answer after '=' that carries an
invisible or emoji character) and on the left-split rows, RC and v2.1, next to uharfbuzz.

Usage: python3 research/artifacts/rt7/ct_guard.py
"""

import json
import os
import sys

import browser_rt7
import ct_rt7
import rt7lib


def main():
    """Shape the guard rows on CoreText with both releases; print the lines whose CoreText rendering computes or
    marks where uharfbuzz (one run) does not; save all rows."""
    try:
        report = []
        for style in rt7lib.STYLES:
            lines = [text for _variant, text in browser_rt7.guard_rows(style)]
            fonts = {release: rt7lib.Font(release, style) for release in rt7lib.RELEASES}
            shaped = {release: ct_rt7.coretext(fonts[release].paths["ttf"], lines) for release in rt7lib.RELEASES}
            for index, text in enumerate(lines):
                entry = {"style": style, "input": text}
                for release in rt7lib.RELEASES:
                    names, clusters = shaped[release][index]
                    entry[f"ct_{release}"] = ct_rt7.render(fonts[release], text, names, clusters)
                entry["hb_rc"] = fonts[rt7lib.RELEASE_RC].shape(text)[0]
                report.append(entry)
                computes = rt7lib.testlib.RESULT_OPEN in entry["ct_rc"] or rt7lib.MARK_TEXT in entry["ct_rc"]
                single = rt7lib.testlib.RESULT_OPEN in entry["hb_rc"] or rt7lib.MARK_TEXT in entry["hb_rc"]
                if computes != single or rt7lib.testlib.RESULT_OPEN in entry["ct_v21"]:
                    print(f"[{style[:3]}] {rt7lib.short(text, 60):60} ct rc: {rt7lib.short(entry['ct_rc'], 70):70} "
                          f"ct v21: {rt7lib.short(entry['ct_v21'], 60)}")
        with open(os.path.join(rt7lib.ensure_dir(rt7lib.RESULTS), "ct_guard.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        print("rows", len(report))
        return 0
    except Exception as error:
        print(f"ct_guard failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
