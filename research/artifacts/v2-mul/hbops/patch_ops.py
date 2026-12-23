#!/usr/bin/env python3
"""Patch an extracted HarfBuzz tree so it records max_ops consumption.

Usage: python3 -I patch_ops.py <harfbuzz-tree-root>

Globals (plain C++ globals, defined in hb-buffer.cc, extern in the driver):
  hbops_initial        budget assigned at the start of shaping (0x3FFFFFFF when HBOPS_UNLIMITED is set)
  hbops_left           max_ops just before it is reset at the end of shaping
  hbops_normal_budget  the budget the normal formula gives
  hbops_final_len      buffer length just before the end-of-shaping reset
HBOPS_UNLIMITED (env, read once) lifts max_ops and max_len.

Patch points:
  >= 3.x : hb_buffer_t::enter() / leave() in src/hb-buffer.cc
  2.6.x  : hb_ot_shape_internal() in src/hb-ot-shape.cc (init block and trailing reset)
"""
import re
import sys

DEFS = r'''
/* HBOPS instrumentation */
int hbops_initial = 0, hbops_left = 0, hbops_normal_budget = 0, hbops_final_len = 0;
static int hbops_unlimited_flag = -1, hbops_armed = 0;
static inline bool hbops_unlimited (void)
{
  if (hbops_unlimited_flag < 0) hbops_unlimited_flag = getenv ("HBOPS_UNLIMITED") ? 1 : 0;
  return hbops_unlimited_flag == 1;
}
'''
EXTERNS = r'''
extern int hbops_initial, hbops_left, hbops_normal_budget, hbops_final_len;
'''
INCLUDE_PATTERN = r'^#include .*$'
STDLIB_INCLUDE = '\n#include <stdlib.h>\n'
SOURCE_DIR = '/src/'
BUFFER_SOURCE = 'hb-buffer.cc'
SHAPE_SOURCE = 'hb-ot-shape.cc'
ENTER_SIGNATURE = 'hb_buffer_t::enter ()'


def enter_code(buffer_expression):
    """Return the C++ lines that record the budget at the start of shaping.

    Args:
        buffer_expression: C++ expression of the hb_buffer_t pointer.
    """
    try:
        return ('  hbops_armed = 1; hbops_normal_budget = %s->max_ops; hbops_initial = %s->max_ops;\n'
                '  if (hbops_unlimited ()) { %s->max_ops = 0x3FFFFFFF; %s->max_len = 0x3FFFFFFF; hbops_initial = %s->max_ops; }\n'
                % ((buffer_expression,) * 5))
    except Exception as error:
        raise RuntimeError(f"enter_code failed: {error}") from error


def leave_code(buffer_expression):
    """Return the C++ line that records the remaining budget before the end-of-shaping reset.

    leave() can run twice per shape call (8.x/11.x call it in hb_ot_shape_internal and in
    hb_shape_plan_execute): only the first call after enter() records.

    Args:
        buffer_expression: C++ expression of the hb_buffer_t pointer.
    """
    try:
        return ('  if (hbops_armed) { hbops_armed = 0; hbops_left = %s->max_ops; hbops_final_len = (int) %s->len; }\n'
                % (buffer_expression, buffer_expression))
    except Exception as error:
        raise RuntimeError(f"leave_code failed: {error}") from error


def insert_definitions(text):
    """Return ``text`` with <stdlib.h> and the instrumentation globals after its last #include.

    Args:
        text: C++ source text.
    """
    try:
        includes = list(re.finditer(INCLUDE_PATTERN, text, re.M))
        position = includes[-1].end()
        return text[:position] + STDLIB_INCLUDE + DEFS + text[position:]
    except Exception as error:
        raise RuntimeError(f"insert_definitions failed: {error}") from error


def patch_buffer_cc(path):
    """Patch hb_buffer_t::enter() / leave() (HarfBuzz >= 3.x).

    Args:
        path: path of src/hb-buffer.cc.
    """
    try:
        with open(path, encoding="utf-8") as source_file:
            text = insert_definitions(source_file.read())
        enter_match = re.search(r'void\s*\nhb_buffer_t::enter \(\)\s*\n\{', text)
        close = text.index('\n}\n', enter_match.end())
        text = text[:close + 1] + enter_code('this').replace('this->', '') + text[close + 1:]
        leave_match = re.search(r'void\s*\nhb_buffer_t::leave \(\)\s*\n\{\n', text)
        leave_lines = leave_code('this').replace('this->len', 'len').replace('this->max_ops', 'max_ops')
        text = text[:leave_match.end()] + leave_lines + text[leave_match.end():]
        with open(path, 'w', encoding="utf-8") as source_file:
            source_file.write(text)
    except Exception as error:
        raise RuntimeError(f"patch_buffer_cc({path}) failed: {error}") from error


def patch_shape_cc_old(path):
    """Patch hb_ot_shape_internal() (HarfBuzz 2.6.x).

    Args:
        path: path of src/hb-ot-shape.cc.
    """
    try:
        with open(path, encoding="utf-8") as source_file:
            text = insert_definitions(source_file.read())
        marker = '  /* Save the original direction, we use it later. */\n'
        if text.count(marker) != 1:
            raise ValueError("direction marker not found exactly once")
        text = text.replace(marker, enter_code('c->buffer') + '\n' + marker)
        reset = '  c->buffer->max_len = HB_BUFFER_MAX_LEN_DEFAULT;\n  c->buffer->max_ops = HB_BUFFER_MAX_OPS_DEFAULT;\n'
        if text.count(reset) != 1:
            raise ValueError("budget reset not found exactly once")
        text = text.replace(reset, leave_code('c->buffer') + reset)
        with open(path, 'w', encoding="utf-8") as source_file:
            source_file.write(text)
    except Exception as error:
        raise RuntimeError(f"patch_shape_cc_old({path}) failed: {error}") from error


def main():
    """Command-line entry point: patch the tree given as the first argument."""
    try:
        root = sys.argv[1]
        source_dir = root + SOURCE_DIR
        with open(source_dir + BUFFER_SOURCE, encoding="utf-8") as buffer_file:
            buffer_text = buffer_file.read()
        if ENTER_SIGNATURE in buffer_text:
            patch_buffer_cc(source_dir + BUFFER_SOURCE)
        else:
            patch_shape_cc_old(source_dir + SHAPE_SOURCE)
        print('patched', root)
    except Exception as error:
        raise RuntimeError(f"patch_ops main failed: {error}") from error


if __name__ == "__main__":
    main()
