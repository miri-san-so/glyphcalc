"""PostScript Type 42 name check (adapted from RT8-N's ps_type42_sim.py, research/artifacts/rt8n/).

Quartz (macOS PostScript output, CUPS `cupsfilter -m application/postscript`) turns every embedded TrueType subset
into a Type 42 font whose `/CharStrings` dictionary is keyed by glyph NAME. A repeated post name is `def`ed several
times and the last one wins, so results vanish or draw as another glyph (RT8-N). This module parses each embedded
font block of a PostScript file and reports:

  - every `/CharStrings` key defined more than once;
  - every Encoding name that does not resolve to exactly one CharStrings entry.

Only the parsing and checking that guard needs is kept; RT8-N's last-def-wins drawing comparison is not.
"""

import collections
import re
import subprocess

CUPSFILTER_BINARY = "/usr/sbin/cupsfilter"
CUPSFILTER_ARGUMENTS = ("-m", "application/postscript")
CUPSFILTER_TIMEOUT_SECONDS = 180
NOTDEF_NAME = ".notdef"
EXAMPLE_LIMIT = 5
FONT_BLOCK = re.compile(rb"%!FontType1-1\.0: (\S+).*?^%APLsfntEnd$", re.S | re.M)
ENCODING_ENTRY = re.compile(rb"dup (\d+) /(\S+) put")
CHARSTRING_ENTRY = re.compile(rb"^/(\S+) (\d+) def$", re.M)
CHARSTRINGS_MARKER = b"/CharStrings"


def pdf_to_postscript(pdf_path, binary=CUPSFILTER_BINARY):
    """Convert a PDF to PostScript with cupsfilter (Quartz's cgpdftops) and return the PostScript bytes.

    Args:
        pdf_path: PDF file.
        binary: path of cupsfilter.
    """
    try:
        result = subprocess.run([binary, *CUPSFILTER_ARGUMENTS, pdf_path], check=True, capture_output=True,
                                timeout=CUPSFILTER_TIMEOUT_SECONDS)
        return result.stdout
    except Exception as error:
        raise RuntimeError(f"pdf_to_postscript({pdf_path}) failed: {error}") from error


def parse_font_blocks(data):
    """Return [(font name, [encoding glyph names], [CharStrings keys in file order])] for every embedded font.

    Args:
        data: the PostScript file bytes.
    """
    try:
        fonts = []
        for match in FONT_BLOCK.finditer(data):
            block = match.group(0)
            encoding_part, _separator, rest = block.partition(CHARSTRINGS_MARKER)
            encoding_names = [glyph.decode() for _code, glyph in ENCODING_ENTRY.findall(encoding_part)]
            keys = [glyph.decode() for glyph, _gid in CHARSTRING_ENTRY.findall(CHARSTRINGS_MARKER + rest)]
            fonts.append((match.group(1).decode(), encoding_names, keys))
        return fonts
    except Exception as error:
        raise RuntimeError(f"parse_font_blocks failed: {error}") from error


def check_postscript(data):
    """Check every embedded font: no repeated CharStrings key, every Encoding name resolves to exactly one entry.

    Args:
        data: the PostScript file bytes.

    Returns:
        dict with fonts, names (CharStrings entries), encoding_names, repeated (total repeated keys),
        repeated_examples (up to EXAMPLE_LIMIT "font: name xN"), unresolved (Encoding names without exactly one
        entry) and unresolved_examples.
    """
    try:
        result = {"fonts": 0, "names": 0, "encoding_names": 0, "repeated": 0, "repeated_examples": [],
                  "unresolved": 0, "unresolved_examples": []}
        for font_name, encoding_names, keys in parse_font_blocks(data):
            counts = collections.Counter(keys)
            result["fonts"] += 1
            result["names"] += len(keys)
            result["encoding_names"] += len(encoding_names)
            for glyph, count in counts.items():
                if count > 1:
                    result["repeated"] += 1
                    if len(result["repeated_examples"]) < EXAMPLE_LIMIT:
                        result["repeated_examples"].append(f"{font_name}: /{glyph} defined {count}x")
            for glyph in encoding_names:
                if glyph != NOTDEF_NAME and counts.get(glyph, 0) != 1:
                    result["unresolved"] += 1
                    if len(result["unresolved_examples"]) < EXAMPLE_LIMIT:
                        result["unresolved_examples"].append(f"{font_name}: /{glyph} has {counts.get(glyph, 0)} entries")
        return result
    except Exception as error:
        raise RuntimeError(f"check_postscript failed: {error}") from error
