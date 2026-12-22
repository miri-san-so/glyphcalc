"""Wrap every GSUB lookup in Type 7 Extension (D8) and save."""
import sys
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
src, dst = sys.argv[1:3]
font = TTFont(src)
for lookup in font['GSUB'].table.LookupList.Lookup:
    if lookup.LookupType == 7: continue
    wrapped = []
    for sub in lookup.SubTable:
        ext = otTables.ExtensionSubst(); ext.Format = 1; ext.ExtensionLookupType = lookup.LookupType; ext.ExtSubTable = sub
        wrapped.append(ext)
    lookup.SubTable = wrapped; lookup.LookupType = 7
font.save(dst)
