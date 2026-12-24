#!/usr/bin/env python3
"""RT7: macOS CoreText (glyphcalc/build/ctbatch) on keycap, emoji and long-line cases, RC and v2.1 fonts.

ctbatch prints `.notdef` for every glyph CoreText took from a fallback font; this script writes such a
glyph as `[F:<source text>]`, so a fallback split is visible. Each line is also shaped with uharfbuzz (the
whole line as one run) for comparison.

Usage: python3 research/artifacts/rt7/ct_rt7.py [--out NAME]
"""

import argparse
import json
import os
import subprocess
import sys

import rt7lib
from rt7lib import constants, testlib

CTBATCH = os.path.join(rt7lib.REPO, "glyphcalc", "build", "ctbatch")
KEYCAP, VS16, VS15, ZWJ = "\u20e3", "\ufe0f", "\ufe0e", "\u200d"
SKIN = "\U0001F3FD"
THUMB = "\U0001F44D"
FLAG = "\U0001F1FA\U0001F1F8"
FAMILY = "\U0001F468\u200d\U0001F469\u200d\U0001F467"
CORETEXT_UNIT_LIMIT = 10240


def emoji_lines(prefix):
    """Return keycap, VS, ZWJ, skin-tone and flag lines (short and long operands).

    Args:
        prefix: style start marker.
    """
    try:
        long25 = "1234567890123456789012345"
        lines = [f"{prefix}1{VS16}{KEYCAP}+1=", f"{prefix}1{VS16}{KEYCAP}2+3=", f"{prefix}12{VS16}{KEYCAP}3+1=",
                 f"1 2{VS16}{KEYCAP}34+1=", f"12{KEYCAP}22+1=", f"{prefix}2{KEYCAP}22+1=", f"#{VS16}{KEYCAP}1+1=",
                 f"*{VS16}{KEYCAP}1+1=", f"{prefix}1+1=1{VS16}{KEYCAP}", f"{prefix}1+1= 2{VS16}{KEYCAP}",
                 f"{prefix}9{VS16}{KEYCAP}+1=", f"{prefix}1{VS15}+1=", f"{prefix}1{VS16}+1=", f"{prefix}12{VS16}3+1=",
                 f"{THUMB}{SKIN}1+1=", f"1{THUMB}{SKIN}2+1=", f"{prefix}1{ZWJ}2+3=", f"{FLAG}1+1=", f"1{FLAG}2+1=",
                 f"{FAMILY}12+3=", f"12{FAMILY}3+1=", f"{prefix}1+1={FAMILY}", f"{prefix}2+2={VS16}5",
                 f"{prefix}2+2={KEYCAP}5", f"{prefix}2+2=5{VS16}{KEYCAP}", f"{prefix}1{VS16}{KEYCAP}0/7=",
                 f"{prefix}1{KEYCAP}000/7=", f"{prefix}1{VS16}000/7=", f"{prefix}7{VS16}{KEYCAP}{chr(0xd7)}3=",
                 f"{prefix}3{chr(0xd7)}7{VS16}{KEYCAP}=", f"{prefix}5{chr(0xf7)}2{VS16}{KEYCAP}0="]
        for position in (1, 5, 19, 20, 21, 24):
            for piece in (VS16 + KEYCAP, KEYCAP, VS16, ZWJ, SKIN):
                lines.append(f"{prefix}{long25[:position]}{piece}{long25[position:]}+1=")
        long161 = "1" * 161
        for position in (1, 140, 141, 160):
            for piece in (VS16 + KEYCAP, KEYCAP):
                lines.append(f"{prefix}{long161[:position]}{piece}{long161[position:]}+1=")
        return lines
    except Exception as error:
        raise RuntimeError(f"emoji_lines failed: {error}") from error


def long_lines(prefix):
    """Return lines around the CoreText limit of 10,240 UTF-16 units, with a short, a long-tier and an
    over-limit expression at the end.

    Args:
        prefix: style start marker.
    """
    try:
        lines = []
        for tail in (f"{prefix}1+1=", f"{prefix}{'9' * 160}+1=", f"{prefix}{'1' * 161}+1=", f"{prefix}5{chr(0xd7)}{'3' * 21}="):
            for total in (CORETEXT_UNIT_LIMIT - 1, CORETEXT_UNIT_LIMIT, CORETEXT_UNIT_LIMIT + 1, 12000):
                lines.append(" " * (total - len(tail)) + tail)
        units = f"{prefix}1+1= "
        lines.append((units * (CORETEXT_UNIT_LIMIT // len(units) + 1))[:CORETEXT_UNIT_LIMIT + 1])
        return lines
    except Exception as error:
        raise RuntimeError(f"long_lines failed: {error}") from error


def coretext(font_path, lines):
    """Shape every line with ctbatch; return [(names, clusters)] (clusters are UTF-16 indexes).

    Args:
        font_path: TTF path.
        lines: input lines.
    """
    try:
        work = rt7lib.ensure_dir(os.path.join(rt7lib.SCRATCH, "ct"))
        path = os.path.join(work, f"ct-{os.getpid()}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        completed = subprocess.run([CTBATCH, font_path, path], capture_output=True, text=True, check=True)
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _separator, cluster_text = item.rpartition("=")
                names.append(constants.internal_glyph_name(glyph_name))
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {len(lines)}")
        return results
    except Exception as error:
        raise RuntimeError(f"coretext failed: {error}") from error


def utf16_to_index(text):
    """Return a map from UTF-16 offset to Python string index.

    Args:
        text: a line.
    """
    try:
        mapping, offset = {}, 0
        for index, character in enumerate(text):
            mapping[offset] = index
            offset += 2 if ord(character) > 0xFFFF else 1
        mapping[offset] = len(text)
        return mapping
    except Exception as error:
        raise RuntimeError(f"utf16_to_index failed: {error}") from error


def render(font, text, names, clusters):
    """Return a CoreText rendering: GlyphCalc glyphs decoded with `=?`, fallback glyphs as [F:text].

    Args:
        font: rt7lib.Font.
        text: the line.
        names: glyph names (".notdef" = fallback).
        clusters: UTF-16 clusters.
    """
    try:
        mapping = utf16_to_index(text)
        indexes = [mapping.get(cluster, 0) for cluster in clusters]
        pieces, run_names, run_clusters = [], [], []

        def flush():
            """Decode the pending GlyphCalc run."""
            try:
                if run_names:
                    pieces.append(font.decode(list(run_names), list(run_clusters), text))
                    run_names.clear()
                    run_clusters.clear()
            except Exception as inner_error:
                raise RuntimeError(f"flush failed: {inner_error}") from inner_error

        fallback_seen = set()
        for position, (name, index) in enumerate(zip(names, indexes)):
            if name == ".notdef":
                flush()
                if index not in fallback_seen:
                    fallback_seen.add(index)
                    following = [other for other in indexes[position + 1:] if other > index]
                    end = following[0] if following else len(text)
                    pieces.append("[F:" + rt7lib.short(text[index:end], 40) + "]")
                continue
            run_names.append(name)
            run_clusters.append(index)
        flush()
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"render failed: {error}") from error


def main(argv=None):
    """Shape the RT7 CoreText lines with both releases and both styles; print and save.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", default="coretext")
        arguments = parser.parse_args(argv)
        report = []
        for style in rt7lib.STYLES:
            prefix = rt7lib.style_prefix(style)
            lines = emoji_lines(prefix) + long_lines(prefix)
            fonts = {release: rt7lib.Font(release, style) for release in rt7lib.RELEASES}
            shaped = {release: coretext(fonts[release].paths["ttf"], lines) for release in rt7lib.RELEASES}
            for line_index, text in enumerate(lines):
                entry = {"style": style, "input": text, "units": len(text.encode("utf-16-le")) // 2}
                for release in rt7lib.RELEASES:
                    names, clusters = shaped[release][line_index]
                    entry[f"ct_{release}"] = render(fonts[release], text, names, clusters)
                    entry[f"ct_{release}_glyphs"] = len(names)
                entry["hb_rc"], _aborted = fonts[rt7lib.RELEASE_RC].shape(text)
                entry["oracle"] = fonts[rt7lib.RELEASE_RC].expected(text) if len(text) < 2000 else None
                report.append(entry)
                print(f"[{style[:3]}] {rt7lib.short(text, 90)} (units {entry['units']})")
                print(f"     ct rc : {rt7lib.short(entry['ct_rc'], 200)}")
                if testlib.RESULT_OPEN in entry["ct_v21"] or entry["ct_v21"] != entry["ct_rc"].replace(rt7lib.MARK_TEXT, ""):
                    print(f"     ct v21: {rt7lib.short(entry['ct_v21'], 200)}")
                if entry["hb_rc"] != entry["ct_rc"]:
                    print(f"     hb rc : {rt7lib.short(entry['hb_rc'], 200)}")
        rt7lib.ensure_dir(rt7lib.RESULTS)
        with open(os.path.join(rt7lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"ct_rt7 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
