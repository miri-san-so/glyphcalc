"""Count, with HarfBuzz's message callback, the lookups that walk each line: all, and register (MUL_*) ones (scratch, MEASURED).

Usage: walk_count.py FONT_DIR BASELINE_DIR
"""
import json
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
import digest_sim

LINES = ("129+871=", "1000/37=", "17/5=", "12345678901234567890-987654321=", "1.5+2=", "2+3+4=", "1000/123=", "7*5=",
         "3-3=", "20/3=", "3/2=", "123/45=", "98765432109876543210+12345678901234567890=", "0.5-0.25=", "1+2+3+4+5=",
         "Total 12+5= ok", "hello world", "a" * 400, "The quick brown fox jumps over the lazy dog. " * 10,
         "Total: 12 items, 3 left.", "9999\u00d799=", "12345678901234567890\u00d798765432109876543210=")


def register_indexes(ttf, ids):
    """Return the lookup indexes of the register lookups (their coverage holds a register cell or B glyph)."""
    source, covers = digest_sim.font_tables(ttf, ids)
    marks = ("mBL", "mBo", "mM", "mP", "mL", "mC", "mZ", "mF", "mK", "bxL0")
    return {index for index, cover in covers.items() if any(name.startswith(marks) for name in cover)}


def counts(font_dir):
    """Return {line: (walked, register walked)} for the Regular font of font_dir."""
    ttf = f"{font_dir}/GlyphCalc-Regular.ttf"
    ids = f"{font_dir}/GlyphCalc-Regular.glyphids.json"
    register = register_indexes(ttf, ids)
    traces = digest_sim.trace(ttf, ids, LINES)
    result = {}
    for line, events in traces.items():
        walked = [event[0] for event in events if not event[2]]
        result[line] = (len(walked), sum(1 for index in walked if index in register))
    return result


if __name__ == "__main__":
    candidate = counts(sys.argv[1])
    baseline = counts(sys.argv[2])
    for line in LINES:
        walked, register = candidate[line]
        base_walked, _ = baseline[line]
        print(f"MEASURED {line[:44]:44} walked {walked:3} (v3.4 {base_walked:3}, {walked - base_walked:+d})  register lookups walking {register}")
