#!/usr/bin/env python3
"""RT9 attack 2: do v3.1 and B0 produce the same glyph stream after EVERY rlig prefix, not only at the end?

For k = 0 .. n (n = the rlig lookup count, 48), both fonts are copied in memory with rlig's LookupCount patched to
k in the binary GSUB (the index list is cut, nothing moves; the other features keep their lookups, as in
test_abort_engines.truncated_fonts). Every corpus line is shaped with uharfbuzz on each prefix of both fonts and
the (glyph ID, cluster) streams are compared; the glyph orders of the two fonts are identical, so IDs compare.
Any difference at any k is a finding.

Corpus (per style, Strict lines carry the '=' start marker; features plain, ss01, ss02):
  random    A of 1..20 digits over B of 1..3 digits (--random lines per style and feature);
  zeros     B with leading zeros (07, 007, 012, 00, 000, 0) and A with leading zeros;
  limits    B of 4 digits (over the limit), A of 21 digits, division by zero;
  prose     divisions inside words and sentences, NBSP / thin spaces, a written answer;
  packed    several divisions per line, divisions beside + - x;
  rt8       RT8's corpus: sweep_rt8 div3 / div3pack / packed lines and arith_rt8's edge and near-limit pairs.

Usage: python3 research/artifacts/rt9/dynamic_streams.py --reference V31.ttf --candidate B0.ttf --style Regular
          [--random 400] [--seed 9] [--report PATH]
"""

import argparse
import json
import random
import struct
import sys
import time

import uharfbuzz

import arith_rt8
import sweep_rt8

RLIG_TAG = "rlig"
FEATURE_SETS = {"plain": {}, "ss01": {"ss01": True}, "ss02": {"ss02": True}}
STRICT_STYLE = "Strict"
STRICT_PREFIX = "="
MAX_A_DIGITS = 20
GSUB_TAG = b"GSUB"
TABLE_RECORD_SIZE = 16
FEATURE_RECORD_SIZE = 6


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--reference", required=True)
        parser.add_argument("--candidate", required=True)
        parser.add_argument("--style", default="Regular")
        parser.add_argument("--random", type=int, default=400)
        parser.add_argument("--seed", type=int, default=9)
        parser.add_argument("--rt8-sample", type=int, default=0,
                            help="keep this many of arith_rt8's edge / near-limit pairs (random sample; 0: all)")
        parser.add_argument("--min-prefix", type=int, default=0,
                            help="compare prefixes k >= this only (the prefixes before KDIV_CASCADE run byte-identical "
                                 "lookups in both fonts)")
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def rlig_count_offsets(font_bytes):
    """Return (offsets of every rlig Feature table's LookupIndexCount in the font file, the count).

    Args:
        font_bytes: the TTF file.
    """
    try:
        table_count = struct.unpack_from(">H", font_bytes, 4)[0]
        gsub_offset = None
        for record in range(table_count):
            base = 12 + record * TABLE_RECORD_SIZE
            if font_bytes[base:base + 4] == GSUB_TAG:
                gsub_offset = struct.unpack_from(">I", font_bytes, base + 8)[0]
        if gsub_offset is None:
            raise RuntimeError("no GSUB")
        feature_list = gsub_offset + struct.unpack_from(">H", font_bytes, gsub_offset + 6)[0]
        feature_count = struct.unpack_from(">H", font_bytes, feature_list)[0]
        offsets = []
        count = None
        for record in range(feature_count):
            base = feature_list + 2 + record * FEATURE_RECORD_SIZE
            if font_bytes[base:base + 4].decode("ascii") == RLIG_TAG:
                feature = feature_list + struct.unpack_from(">H", font_bytes, base + 4)[0]
                offsets.append(feature + 2)
                count = struct.unpack_from(">H", font_bytes, feature + 2)[0]
        if not offsets:
            raise RuntimeError("no rlig")
        return offsets, count
    except Exception as error:
        raise RuntimeError(f"rlig_count_offsets failed: {error}") from error


def prefix_fonts(path):
    """Return [uharfbuzz.Font for rlig cut to k lookups, k = 0..n].

    Args:
        path: TTF path.
    """
    try:
        with open(path, "rb") as font_file:
            original = font_file.read()
        offsets, count = rlig_count_offsets(original)
        fonts = []
        for lookup_count in range(count + 1):
            patched = bytearray(original)
            for offset in offsets:
                struct.pack_into(">H", patched, offset, lookup_count)
            fonts.append(uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob(bytes(patched)))))
        return fonts
    except Exception as error:
        raise RuntimeError(f"prefix_fonts({path}) failed: {error}") from error


def stream(font, text, features):
    """Shape one line; return the tuple of (glyph ID, cluster).

    Args:
        font: uharfbuzz Font.
        text: the line.
        features: feature dictionary.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, features)
        return tuple((info.codepoint, info.cluster) for info in buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"stream failed: {error}") from error


def random_number(random_source, low_digits, high_digits):
    """Return a decimal string of low..high digits (leading digit non-zero unless one digit).

    Args:
        random_source: random.Random.
        low_digits: fewest digits.
        high_digits: most digits.
    """
    try:
        length = random_source.randint(low_digits, high_digits)
        if length == 1:
            return str(random_source.randint(0, 9))
        return str(random_source.randint(1, 9)) + "".join(str(random_source.randint(0, 9)) for _ in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"random_number failed: {error}") from error


def corpus(style, random_count, seed, rt8_sample=0):
    """Return [(group, line)] of one style (features applied later).

    Args:
        style: Regular or Strict.
        random_count: random A / B lines.
        seed: random seed.
        rt8_sample: how many of arith_rt8's edge / near-limit pairs to keep (0: all).
    """
    try:
        prefix = STRICT_PREFIX if style == STRICT_STYLE else ""
        random_source = random.Random(seed)
        lines = []
        for _ in range(random_count):
            lines.append(("random", f"{prefix}{random_number(random_source, 1, MAX_A_DIGITS)}/"
                                    f"{random_number(random_source, 1, 3)}="))
        for left in ("1", "17", "1000", "12345678901234567890", "007", "0", "999"):
            for right in ("07", "007", "012", "00", "000", "0", "0007", "099", "09", "001", "01"):
                lines.append(("zeros", f"{prefix}{left}/{right}="))
        for left in ("1", "1000", "12345678901234567890", "123456789012345678901", "9" * 21):
            for right in ("1234", "9999", "1000", "0", "373", "37", "7"):
                lines.append(("limits", f"{prefix}{left}/{right}="))
        for text in ("so {p}1000/37= is it", "x1000/37=", "a{p}1/97=b", "({p}17/50=)", "{p}1000/123=?",
                     "Price: {p}999/999= each.", "{p}1/128=\u00a0ok", "\u2009{p}1000/373=\u2009",
                     "{p}1000/37=27", "{p}1000/37= 27.027", "{p}1/7=0.142857", "{p}1000\u00f737="):
            lines.append(("prose", text.format(p=prefix)))
        for text in ("{p}1000/37= {p}1/97= {p}17/50=", " ".join(["{p}1000/123="] * 5),
                     "{p}1+1= {p}1000/37= {p}2\u00d73= {p}9-4=", " ".join(["{p}12345678901234567890/999="] * 3),
                     "{p}1/128= {p}999/999= {p}1/7= {p}5/000="):
            lines.append(("packed", text.format(p=prefix)))
        for group_lines in (sweep_rt8.div3_lines(prefix), sweep_rt8.div3pack_lines(prefix),
                            sweep_rt8.packed_lines(prefix)):
            lines += [("rt8", line) for line in group_lines]
        edge_source = random.Random(seed + 1)
        pairs = list(arith_rt8.edge_pairs(edge_source, 200)) + list(arith_rt8.near_limit_pairs())
        if rt8_sample and rt8_sample < len(pairs):
            pairs = edge_source.sample(pairs, rt8_sample)
        for pair in pairs:
            lines.append(("rt8", f"{prefix}{pair[0]}/{pair[1]}="))
        return lines
    except Exception as error:
        raise RuntimeError(f"corpus failed: {error}") from error


def main(argv=None):
    """Compare every prefix stream of the two fonts over the corpus.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        started = time.time()
        reference_fonts = prefix_fonts(arguments.reference)
        candidate_fonts = prefix_fonts(arguments.candidate)
        if len(reference_fonts) != len(candidate_fonts):
            raise RuntimeError("the rlig lookup counts differ")
        lines = corpus(arguments.style, arguments.random, arguments.seed, arguments.rt8_sample)
        counts = {}
        differences = []
        shapes = 0
        for feature_name, features in FEATURE_SETS.items():
            for group, line in lines:
                key = f"{feature_name}/{group}"
                counts.setdefault(key, {"lines": 0, "differing_lines": 0})
                counts[key]["lines"] += 1
                differing = []
                for lookup_count, (reference_font, candidate_font) in enumerate(zip(reference_fonts, candidate_fonts)):
                    if lookup_count < arguments.min_prefix:
                        continue
                    shapes += 2
                    if stream(reference_font, line, features) != stream(candidate_font, line, features):
                        differing.append(lookup_count)
                if differing:
                    counts[key]["differing_lines"] += 1
                    differences.append({"feature": feature_name, "line": line, "prefixes": differing})
        total = sum(entry["lines"] for entry in counts.values())
        summary = {"style": arguments.style, "prefixes": len(reference_fonts), "min_prefix": arguments.min_prefix, "line_configs": total,
                   "shapes": shapes, "differing": len(differences), "seconds": round(time.time() - started, 1),
                   "groups": counts, "differences": differences[:50]}
        print(json.dumps({key: value for key, value in summary.items() if key != "differences"}))
        for difference in differences[:20]:
            print("DIFF", difference)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(summary, report_file, indent=1)
        return 1 if differences else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
