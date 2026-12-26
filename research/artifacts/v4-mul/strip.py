"""Remove the register lookups (MUL_*) from rlig of the v4 font (division-cost experiment, scratch)."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/tests")
import testlib
from testlib import constants
import mul_register
from fontTools.ttLib import TTFont
paths = constants.font_paths("Regular")
top, tier = testlib.build_options(paths["display_map"])
font = TTFont(paths["ttf"])
fmap = mul_register.feature_lookup_map(font, top)
drop = {fmap[name] for name in constants.mul_register_lookups(20)}
for record in font["GSUB"].table.FeatureList.FeatureRecord:
    kept = [index for index in record.Feature.LookupListIndex if index not in drop]
    record.Feature.LookupListIndex = kept
    record.Feature.LookupCount = len(kept)
font.save(sys.argv[1])
print("dropped", len(drop))
