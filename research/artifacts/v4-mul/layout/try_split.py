"""Try sub-categories inside M; evaluate walkers and per-glyph false passes offline (scratch, emulated)."""
import pickle
import re
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/audit")
sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/src")
import glyph_blocks
import split_eval

args = pickle.load(open("layout-args.pkl", "rb"))
source, events, covers, layout = pickle.load(open("split-input.pkl", "rb"))
names = args["names"]
assert names == source


def family(name):
    match = re.match(r"[A-Za-z]+", name)
    return match.group(0) if match else name


def run(label, retag):
    categories = dict(args["categories"])
    for name, category in list(categories.items()):
        new = retag(name, category)
        if new != category:
            categories[name] = new
    plan = glyph_blocks.plan_layout(names, categories, args["protected"], args["junctions"])
    result = split_eval.evaluate(plan.order, events, covers)
    print(f"{label:28} IDs {len(plan.order)} fillers {plan.fillers:4} laps {plan.laps} {plan.counts}")
    print("   ", {line[:14]: value for line, value in result.items()})


natural = split_eval.evaluate(names, events, covers)
print("natural", {line[:14]: value for line, value in natural.items()})
run("blocks (M one category)", lambda name, category: category)
run("M/P = mP mL", lambda name, category: "M/P" if category == "M" and family(name) in ("mP", "mL") else category)
run("M/P = mP mL, M/C = mC", lambda name, category: ("M/P" if family(name) in ("mP", "mL") else "M/C" if family(name) == "mC" else category) if category == "M" else category)
