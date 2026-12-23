#!/usr/bin/env python3
"""Patch a HarfBuzz source tree so that every shaping can run under an arbitrary budget (RT4-B).

Usage: python3 rt4_patch_budget.py HARFBUZZ_SOURCE_DIR

The patch is applied right after HarfBuzz computes its own budget for a shaping (hb_buffer_t::enter
in 3.x and later, hb_ot_shape_internal in 2.6.4):
    RT4_MAX_OPS=<n>  replaces max_ops, RT4_MAX_LEN=<n> replaces max_len;
and it records three globals the probe prints: the ops budget, the ops left when shaping ends and
the max_len in force. Nothing else in the engine changes, so the abort lands where the engine's own
accounting puts it: this replaces the burner lookups of tests/test_abort_safety.py with an exact,
per-op abort point on each of the six engine versions.
"""

import os
import sys

GLOBALS = (
    "int rt4_ops_initial = 0;\nint rt4_ops_left = 0;\nunsigned rt4_len_cap = 0;\n"
    "static void rt4_budget_override (int *ops, unsigned int *len_cap)\n{\n"
    "  const char *text = getenv (\"RT4_MAX_OPS\");\n  if (text) *ops = atoi (text);\n"
    "  text = getenv (\"RT4_MAX_LEN\");\n  if (text) *len_cap = (unsigned) atoi (text);\n"
    "  rt4_ops_initial = *ops;\n  rt4_len_cap = *len_cap;\n}\n"
)
MODERN_FILE = "hb-buffer.cc"
MODERN_ENTER = "void\nhb_buffer_t::enter ()"
MODERN_LEAVE = "}\nvoid\nhb_buffer_t::leave ()\n{\n"
MODERN_LEAVE_PATCHED = ("  rt4_budget_override (&max_ops, &max_len);\n}\nvoid\nhb_buffer_t::leave ()\n{\n"
                        "  if (max_ops != HB_BUFFER_MAX_OPS_DEFAULT) rt4_ops_left = max_ops;  /* 8.x-11.x call leave() twice */\n")
OLD_FILE = "hb-ot-shape.cc"
OLD_FUNCTION = "static void\nhb_ot_shape_internal (hb_ot_shape_context_t *c)"
OLD_AFTER_BUDGET = "  /* Save the original direction, we use it later. */"
OLD_AFTER_BUDGET_PATCHED = ("  rt4_budget_override (&c->buffer->max_ops, &c->buffer->max_len);\n"
                            "  /* Save the original direction, we use it later. */")
OLD_RESET = "  c->buffer->max_len = HB_BUFFER_MAX_LEN_DEFAULT;"
OLD_RESET_PATCHED = "  rt4_ops_left = c->buffer->max_ops;\n  c->buffer->max_len = HB_BUFFER_MAX_LEN_DEFAULT;"
MARKER = "rt4_budget_override"


def replace_once(source, old_text, new_text, label):
    """Return ``source`` with ``old_text`` replaced exactly once.

    Args:
        source: file text.
        old_text: text that must occur exactly once.
        new_text: replacement.
        label: name used in the error message.
    """
    try:
        count = source.count(old_text)
        if count != 1:
            raise ValueError(f"{label}: expected 1 occurrence, found {count}")
        return source.replace(old_text, new_text, 1)
    except Exception as error:
        raise RuntimeError(f"replace_once({label}) failed: {error}") from error


def patch_tree(source_dir):
    """Patch one extracted HarfBuzz tree in place (idempotent).

    Args:
        source_dir: the harfbuzz-<version> directory.
    """
    try:
        modern_path = os.path.join(source_dir, "src", MODERN_FILE)
        with open(modern_path, encoding="utf-8") as handle:
            modern_source = handle.read()
        if MARKER in modern_source:
            return "already patched"
        if MODERN_LEAVE in modern_source and MODERN_ENTER in modern_source:
            modern_source = replace_once(modern_source, MODERN_ENTER, GLOBALS + MODERN_ENTER, "enter")
            modern_source = replace_once(modern_source, MODERN_LEAVE, MODERN_LEAVE_PATCHED, "leave")
            with open(modern_path, "w", encoding="utf-8") as handle:
                handle.write(modern_source)
            return "patched hb-buffer.cc"
        old_path = os.path.join(source_dir, "src", OLD_FILE)
        with open(old_path, encoding="utf-8") as handle:
            old_source = handle.read()
        if MARKER in old_source:
            return "already patched"
        old_source = replace_once(old_source, OLD_FUNCTION, GLOBALS + OLD_FUNCTION, "function")
        old_source = replace_once(old_source, OLD_AFTER_BUDGET, OLD_AFTER_BUDGET_PATCHED, "budget")
        old_source = replace_once(old_source, OLD_RESET, OLD_RESET_PATCHED, "reset")
        with open(old_path, "w", encoding="utf-8") as handle:
            handle.write(old_source)
        return "patched hb-ot-shape.cc"
    except Exception as error:
        raise RuntimeError(f"patch_tree({source_dir}) failed: {error}") from error


def main(argv):
    """Entry point.

    Args:
        argv: command-line arguments (one source directory).
    """
    try:
        if len(argv) != 1:
            print(__doc__)
            return 2
        print(patch_tree(argv[0]))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
