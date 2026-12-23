"""Instrument HarfBuzz hb-sanitize.hh so that every sanitized table reports its budget use.

Usage: python3 -I patch_sanitizer.py PATH_TO_hb-sanitize.hh HAS_SUBTABLE_COUNTER(0|1)

Derived from RT2's patch (research/artifacts/redteam-robustness/hb/patch.py). With
HB_SAN_REPORT=1 in the environment, one line per table goes to stderr:
    SAN <pretty function> bytes=B budget=N used=U subtables=S sane=0|1
With HB_SAN_UNLIMITED=1 the budget is raised first so that a failing table still reports its real cost.
"""

import sys

SANITIZE_CALL = "sane = t->sanitize (this);"
INCLUDE_LINE = '#include "hb.hh"'
EXTRA_INCLUDES = "#include <stdio.h>\n#include <stdlib.h>"
REPORT_TEMPLATE = (
    "int hbrt_init_ops = this->max_ops;\n"
    '    if (getenv ("HB_SAN_UNLIMITED")) { this->max_ops = 0x3FFFFFFF; hbrt_init_ops = this->max_ops; }\n'
    "    sane = t->sanitize (this);\n"
    '    if (getenv ("HB_SAN_REPORT")) fprintf (stderr, "SAN %s bytes=%u budget=%d used=%d subtables=%d sane=%d\\n", '
    "__PRETTY_FUNCTION__, (unsigned) (this->end - this->start), hbrt_init_ops, hbrt_init_ops - this->max_ops, "
    "(int) {subtables}, (int) sane);\n"
)


def patch_file(path, has_subtable_counter):
    """Patch one hb-sanitize.hh in place; raise if the expected anchors are missing.

    Args:
        path: path of hb-sanitize.hh.
        has_subtable_counter: True if the sanitizer context has a max_subtables member.
    """
    try:
        with open(path, encoding="utf-8") as source_file:
            source = source_file.read()
        if SANITIZE_CALL not in source or INCLUDE_LINE not in source:
            raise RuntimeError(f"anchors not found in {path}")
        subtables = "this->max_subtables" if has_subtable_counter else "-1"
        source = source.replace(SANITIZE_CALL, REPORT_TEMPLATE.replace("{subtables}", subtables), 1)
        source = source.replace(INCLUDE_LINE, INCLUDE_LINE + "\n" + EXTRA_INCLUDES, 1)
        with open(path, "w", encoding="utf-8") as target_file:
            target_file.write(source)
    except Exception as error:
        raise RuntimeError(f"patch_file({path}) failed: {error}") from error


def main(argv):
    """Command-line entry point.

    Args:
        argv: [path, has_subtable_counter flag].
    """
    try:
        if len(argv) != 2:
            raise RuntimeError("usage: patch_sanitizer.py PATH HAS_SUBTABLES(0|1)")
        patch_file(argv[0], argv[1] == "1")
        return 0
    except Exception as error:
        print(f"patch_sanitizer failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
