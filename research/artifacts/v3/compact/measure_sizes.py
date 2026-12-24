#!/usr/bin/env python3
"""Size table of the v3-compact techniques (research/v3-compact.md): GSUB, TTF, WOFF2, subtables, glyphs.

Usage:
    python3 research/artifacts/v3/compact/measure_sizes.py --reference SHIPPED.ttf LABEL=FONT.ttf [...]
                                                           [--report PATH]

Every font gets the reference font's name table before it is measured (variant builds carry another family
name, which would move the WOFF2 size by a few bytes), then is saved as TTF and WOFF2 in memory. With
SOURCE_DATE_EPOCH set, the reference itself measures exactly as shipped. Extra rows:
    LABEL=unwrap:FONT.ttf   the font with every Extension (Type 7) wrapper removed and fontTools' packer left
                            to promote what overflows (an experiment, not a build option).
"""

import argparse
import io
import json
import sys

from fontTools.ttLib import TTFont

UNWRAP_PREFIX = "unwrap:"
EXTENSION_TYPE = 7
FLAVOR_WOFF2 = "woff2"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--reference", required=True)
        parser.add_argument("--report", default=None)
        parser.add_argument("fonts", nargs="+")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def unwrap_extensions(font):
    """Replace every Extension lookup by its inner lookup type, in place.

    Args:
        font: TTFont with a GSUB.
    """
    try:
        for lookup in font["GSUB"].table.LookupList.Lookup:
            if lookup.LookupType == EXTENSION_TYPE:
                inner_type = lookup.SubTable[0].ExtensionLookupType
                lookup.SubTable = [subtable.ExtSubTable for subtable in lookup.SubTable]
                lookup.LookupType = inner_type
    except Exception as error:
        raise RuntimeError(f"unwrap_extensions failed: {error}") from error


def measure(path, reference_name_table, unwrap):
    """Return the size row of one font.

    Args:
        path: TTF path.
        reference_name_table: the reference font's name table object.
        unwrap: remove the Extension wrappers first.
    """
    try:
        font = TTFont(path)
        font["name"] = reference_name_table
        if unwrap:
            unwrap_extensions(font)
        ttf_stream = io.BytesIO()
        font.save(ttf_stream)
        ttf_bytes = ttf_stream.getvalue()
        saved = TTFont(io.BytesIO(ttf_bytes))
        lookups = saved["GSUB"].table.LookupList.Lookup
        woff2_font = TTFont(io.BytesIO(ttf_bytes))
        woff2_font.flavor = FLAVOR_WOFF2
        woff2_stream = io.BytesIO()
        woff2_font.save(woff2_stream)
        return {"glyphs": len(saved.getGlyphOrder()), "lookups": len(lookups),
                "extension_lookups": sum(1 for lookup in lookups if lookup.LookupType == EXTENSION_TYPE),
                "subtables": sum(lookup.SubTableCount for lookup in lookups),
                "gsub_bytes": len(saved.reader["GSUB"]), "ttf_bytes": len(ttf_bytes),
                "woff2_bytes": len(woff2_stream.getvalue())}
    except Exception as error:
        raise RuntimeError(f"measure({path}) failed: {error}") from error


def main(argv=None):
    """Measure every font and print the table; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        reference_name_table = TTFont(arguments.reference)["name"]
        rows = {"reference": measure(arguments.reference, reference_name_table, False)}
        for item in arguments.fonts:
            label, path = item.split("=", 1)
            unwrap = path.startswith(UNWRAP_PREFIX)
            rows[label] = measure(path[len(UNWRAP_PREFIX):] if unwrap else path, reference_name_table, unwrap)
        for label, row in rows.items():
            print(f"{label:28s} " + " ".join(f"{key}={value}" for key, value in row.items()))
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(rows, report_file, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"measure_sizes main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
