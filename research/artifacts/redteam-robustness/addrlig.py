"""Register every feature's lookups also under rlig and rclt (the D17 plan) in all scripts/langsys."""
import sys, copy
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
src, dst = sys.argv[1:3]
font = TTFont(src)
gsub = font['GSUB'].table
lookups = sorted({idx for rec in gsub.FeatureList.FeatureRecord for idx in rec.Feature.LookupListIndex})
existing = {rec.FeatureTag for rec in gsub.FeatureList.FeatureRecord}
for tag in ('rlig', 'rclt'):
    if tag in existing: continue
    rec = otTables.FeatureRecord(); rec.FeatureTag = tag
    rec.Feature = otTables.Feature(); rec.Feature.FeatureParams = None
    rec.Feature.LookupListIndex = list(lookups); rec.Feature.LookupCount = len(lookups)
    gsub.FeatureList.FeatureRecord.append(rec)
gsub.FeatureList.FeatureCount = len(gsub.FeatureList.FeatureRecord)
# sort by tag as required, then rebuild langsys indices
order = sorted(range(len(gsub.FeatureList.FeatureRecord)), key=lambda i: gsub.FeatureList.FeatureRecord[i].FeatureTag)
remap = {old: new for new, old in enumerate(order)}
gsub.FeatureList.FeatureRecord = [gsub.FeatureList.FeatureRecord[i] for i in order]
allidx = list(range(len(order)))
for srec in gsub.ScriptList.ScriptRecord:
    systems = [srec.Script.DefaultLangSys] + [l.LangSys for l in srec.Script.LangSysRecord]
    for ls in systems:
        if ls is None: continue
        ls.FeatureIndex = allidx[:]; ls.FeatureCount = len(allidx)
print('features now', [r.FeatureTag for r in gsub.FeatureList.FeatureRecord], 'lookups', len(lookups))
font.save(dst)
