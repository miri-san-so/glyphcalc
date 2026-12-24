"""RT8-N: build post-table variants of the v3.1 shared-names font, to find what Apple's FontValidator rejects
and what a unique-but-short naming costs.

Every variant is the default font with only its post table replaced (same writer as build_font.shared_post_table):

  onedup      default unique names, except ONE glyph renamed to the name of another (minimal duplicate)
  dec         shared names made unique with a decimal suffix on repeats: uni0020, uni0020.1, uni0020.2, ...
  b36         same with a base-36 suffix: uni0020, uni0020.1 ... uni0020.z, uni0020.10 ...
  b62         same with a base-62 suffix (0-9 a-z A-Z)
  gid         every repeat gets its glyph ID as suffix: uni0020.g1234 (stable across builds of the same order)
  agldec      every hidden glyph named <AGL name>.<n> (space.1, one.7, period.3; uniXXXX.<n> when the AGL has none)
  udec        every hidden glyph named uXXXX.<n> (u0020.1, u0031.7)

Usage: python3 make_post_variants.py PURE_SHARED_DIR DEFAULT_DIR OUT_DIR
"""

import os
import re
import string
import sys

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.DefaultTable import DefaultTable

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_font  # noqa: E402
from name_census import raw_post_names  # noqa: E402

DIGITS_36 = string.digits + string.ascii_lowercase
DIGITS_62 = string.digits + string.ascii_lowercase + string.ascii_uppercase


def encode(number, alphabet):
    """Return number written in the given alphabet's base.

    Args:
        number: non-negative integer.
        alphabet: digit characters.
    """
    try:
        if number == 0:
            return alphabet[0]
        digits = []
        base = len(alphabet)
        while number:
            number, remainder = divmod(number, base)
            digits.append(alphabet[remainder])
        return "".join(reversed(digits))
    except Exception as error:
        raise RuntimeError(f"encode({number}) failed: {error}") from error


def suffixed(names, alphabet):
    """Return names with every repeat after the first given a counter suffix in the alphabet.

    Args:
        names: post names by glyph ID (may repeat).
        alphabet: suffix digits, or None for glyph-ID suffixes.
    """
    try:
        seen = {}
        result = []
        for glyph_id, name in enumerate(names):
            count = seen.get(name, 0)
            seen[name] = count + 1
            if count == 0 or name == ".notdef":
                result.append(name)
            elif alphabet is None:
                result.append(f"{name}.g{glyph_id}")
            else:
                result.append(f"{name}.{encode(count, alphabet)}")
        return result
    except Exception as error:
        raise RuntimeError(f"suffixed failed: {error}") from error


def short_unique(names, cmap_names, style_of_base):
    """Return names where every glyph outside the cmap gets a short AGL-parsable base and a decimal counter.

    Args:
        names: shared post names by glyph ID (uniXXXX for hidden glyphs).
        cmap_names: names of cmap glyphs and .notdef (kept as they are).
        style_of_base: function mapping a uniXXXX name to the new base (e.g. "space" or "u0020").
    """
    try:
        counters = {}
        result = []
        for name in names:
            if name in cmap_names:
                result.append(name)
                continue
            base = style_of_base(name)
            counters[base] = counters.get(base, 0) + 1
            result.append(f"{base}.{counters[base]}")
        return result
    except Exception as error:
        raise RuntimeError(f"short_unique failed: {error}") from error


def agl_base(name):
    """Return the AGL list name for a uniXXXX name when one exists, else the name.

    Args:
        name: uniXXXX glyph name.
    """
    try:
        from fontTools.agl import UV2AGL

        match = re.match(r"^uni([0-9A-F]{4})$", name)
        if match and int(match.group(1), 16) in UV2AGL:
            return UV2AGL[int(match.group(1), 16)]
        return name
    except Exception as error:
        raise RuntimeError(f"agl_base({name}) failed: {error}") from error


def u_base(name):
    """Return uXXXX for a uniXXXX name, else the name.

    Args:
        name: uniXXXX glyph name.
    """
    try:
        match = re.match(r"^uni([0-9A-F]{4})$", name)
        return f"u{match.group(1)}" if match else name
    except Exception as error:
        raise RuntimeError(f"u_base({name}) failed: {error}") from error


def write_variant(default_ttf, names, out_ttf):
    """Write the default font with a post table carrying the given names, plus its WOFF2.

    Args:
        default_ttf: default build TTF.
        names: post names by glyph ID.
        out_ttf: destination.
    """
    try:
        font = TTFont(default_ttf)
        header = font.reader["post"][:32]
        raw_post = DefaultTable("post")
        raw_post.data = build_font.shared_post_table(header, names)
        font["post"] = raw_post
        font.save(out_ttf)
        font.close()
        woff_font = TTFont(out_ttf)
        woff_font.flavor = "woff2"
        woff_font.save(out_ttf[:-4] + ".woff2")
        return os.path.getsize(out_ttf), os.path.getsize(out_ttf[:-4] + ".woff2")
    except Exception as error:
        raise RuntimeError(f"write_variant({out_ttf}) failed: {error}") from error


def main():
    """Build every variant for Regular and Strict and print sizes."""
    try:
        pure_dir, default_dir, out_dir = sys.argv[1:4]
        for style in ("Regular", "Strict"):
            shared_names = raw_post_names(os.path.join(pure_dir, f"GlyphCalc-{style}.ttf"))
            default_ttf = os.path.join(default_dir, f"GlyphCalc-{style}.ttf")
            default_names = raw_post_names(default_ttf)
            one_dup = list(default_names)
            one_dup[-1] = one_dup[-2]
            variants = {
                "onedup": one_dup,
                "dec": suffixed(shared_names, string.digits),
                "b36": suffixed(shared_names, DIGITS_36),
                "b62": suffixed(shared_names, DIGITS_62),
                "gid": suffixed(shared_names, None),
                "sharedrewrite": shared_names,
            }
            cmap_names = set(TTFont(default_ttf).getBestCmap().values()) | {".notdef"}
            variants["agldec"] = short_unique(shared_names, cmap_names, agl_base)
            variants["udec"] = short_unique(shared_names, cmap_names, u_base)
            for variant, names in variants.items():
                variant_dir = os.path.join(out_dir, variant)
                os.makedirs(variant_dir, exist_ok=True)
                if variant != "onedup":
                    assert len(set(names)) == len(names) or variant == "sharedrewrite", variant
                sizes = write_variant(default_ttf, names, os.path.join(variant_dir, f"GlyphCalc-{style}.ttf"))
                print(style, variant, "distinct", len(set(names)), "of", len(names), "ttf", sizes[0], "woff2", sizes[1])
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
