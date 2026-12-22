import subprocess, statistics, time, sys
from fontTools.ttLib import TTFont
HB="/opt/homebrew/bin/hb-shape"
def run(font, text):
    start=time.perf_counter()
    subprocess.run([HB,"--no-positions",font,text],capture_output=True,check=True)
    return time.perf_counter()-start
for n in (10,20):
    font=f"mulnn{n}.ttf"
    f=TTFont(font); g=f["GSUB"].table
    lookups=g.LookupList.Lookup
    top=len(g.FeatureList.FeatureRecord[0].Feature.LookupListIndex)
    print(n,"glyphs",len(f.getGlyphOrder()),"top",top,"total",len(lookups),"subtables",sum(l.SubTableCount for l in lookups),"gsub",len(f.getTableData("GSUB")))
    base=statistics.median(run(font,"x") for _ in range(20))
    text="9"*n+"*"+"9"*n+"="
    med=statistics.median(run(font,text) for _ in range(20))
    print("  median",round(med*1000,1),"ms baseline",round(base*1000,1),"net",round((med-base)*1000,1))
