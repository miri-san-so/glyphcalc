"""Recompile a font's GSUB from its .fea with whichever fontTools is on the path; save under a tag."""
import sys, time
import fontTools
from fontTools.ttLib import TTFont
from fontTools.feaLib.builder import addOpenTypeFeatures
src, fea, dst = sys.argv[1:4]
font = TTFont(src)
for tag in ('GSUB', 'GPOS', 'GDEF'):
    if tag in font: del font[tag]
start = time.time()
addOpenTypeFeatures(font, fea, tables=['GSUB', 'GDEF'] )
font.save(dst)
print(f"fontTools {fontTools.version}: {dst} built in {time.time()-start:.1f}s")
