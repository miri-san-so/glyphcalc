"""Instrument hb-sanitize.hh: report sanitizer budget use per table; optional unlimited budget."""
import re, sys
path = sys.argv[1]
has_sub = sys.argv[2] == '1'
src = open(path).read()
sub_expr = 'this->max_subtables' if has_sub else '-1'
inst = ('int hbrt_init_ops = this->max_ops;\n'
        '    if (getenv ("HB_SAN_UNLIMITED")) { this->max_ops = 0x3FFFFFFF; hbrt_init_ops = this->max_ops; }\n'
        '    sane = t->sanitize (this);\n'
        '    if (getenv ("HB_SAN_REPORT")) fprintf (stderr, "SAN %s bytes=%u budget=%d used=%d subtables=%d sane=%d\\n", '
        '__PRETTY_FUNCTION__, (unsigned) (this->end - this->start), hbrt_init_ops, hbrt_init_ops - this->max_ops, (int) ' + sub_expr + ', (int) sane);\n')
src = src.replace('sane = t->sanitize (this);', inst, 1)
src = src.replace('#include "hb.hh"', '#include "hb.hh"\n#include <stdio.h>\n#include <stdlib.h>', 1)
open(path, 'w').write(src)
