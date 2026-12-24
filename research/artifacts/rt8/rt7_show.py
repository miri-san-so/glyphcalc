#!/usr/bin/env python3
"""RT7: print what the v3.0 RC and v2.1 fonts draw for each line (uharfbuzz), next to the marked Oracle.

Usage: python3 research/artifacts/rt7/show.py [--styles Regular,Strict] [--ss02] LINE [LINE ...]
       (a LINE may use Python escapes such as \\u00a0; '@S' is replaced by the style's start marker)
"""

import argparse
import sys

import rt7lib


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("lines", nargs="+")
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--ss02", action="store_true")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Print the renderings.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        features = {"ss02": True} if arguments.ss02 else None
        for style in arguments.styles.split(","):
            current = rt7lib.Font(rt7lib.RELEASE_RC, style)
            previous = rt7lib.Font(rt7lib.RELEASE_V21, style)
            for raw in arguments.lines:
                text = raw.encode("ascii").decode("unicode_escape") if raw.isascii() else raw
                text = text.replace("@S", rt7lib.style_prefix(style))
                seen, aborted = current.shape(text, features)
                old, _old_aborted = previous.shape(text, features)
                want = current.expected(text, ss02=arguments.ss02)
                flag = "OK " if seen == want else "DIF"
                print(f"[{style[:3]}] {flag} in : {rt7lib.short(text, 400)}")
                print(f"           rc : {rt7lib.short(seen, 400)}{' (ABORT)' if aborted else ''}")
                if rt7lib.strip_marks(old) != rt7lib.strip_marks(seen):
                    print(f"          v21 : {rt7lib.short(old, 400)}")
                if seen != want:
                    print(f"       oracle : {rt7lib.short(want, 400)}")
        return 0
    except Exception as error:
        print(f"show failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
