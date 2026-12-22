"""Page 2: wrapping, textarea, SVG, canvas, find/copy, editing contexts."""
import base64
payload = base64.b64encode(open('GlyphCalcDiag.ttf', 'rb').read()).decode()
page = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: GC; src: url(data:font/ttf;base64,{payload}); }}
body {{ margin: 8px; font: 13px Helvetica, sans-serif; }}
.row {{ display: flex; gap: 12px; align-items: flex-start; border-bottom: 1px solid #ddd; padding: 4px 0; }}
.d {{ width: 380px; flex: none; }}
.t {{ font-family: GC, Helvetica; font-size: 32px; line-height: 1.2; }}
.box {{ width: 9ch; outline: 1px solid #aaa; }}
</style></head><body>
<div class="row"><div class="d">W1 overflow-wrap:break-word, 9ch: 1234567890123+1= (correct 1234567890124)</div><div id="w1" class="t box" style="overflow-wrap:break-word">1234567890123+1=</div></div>
<div class="row"><div class="d">W2 word-break:break-all, 9ch: 1234567890123+1=</div><div id="w2" class="t box" style="word-break:break-all">1234567890123+1=</div></div>
<div class="row"><div class="d">W3 overflow-wrap:anywhere, 9ch: 1234567890123+1=</div><div id="w3" class="t box" style="overflow-wrap:anywhere">1234567890123+1=</div></div>
<div class="row"><div class="d">W4 &lt;textarea cols=9&gt; (UA default wrapping): 1234567890123+1=</div><textarea id="w4" class="t" cols="9" rows="3">1234567890123+1=</textarea></div>
<div class="row"><div class="d">W5 &lt;input value&gt; 129+871=</div><input id="w5" class="t" size="14" value="129+871="></div>
<div class="row"><div class="d">W6 white-space:normal 9ch, text "price 99+1= ok" (no forced break)</div><div id="w6" class="t box">price 99+1= ok</div></div>
<div class="row"><div class="d">S1 SVG &lt;text&gt; plain</div><svg width="420" height="44"><text id="s1" x="0" y="34" class="t">129+871=</text></svg></div>
<div class="row"><div class="d">S2 SVG &lt;text x="0 40"&gt; (per-glyph x on 2nd char)</div><svg width="420" height="44"><text id="s2" x="0 40" y="34" class="t">129+871=</text></svg></div>
<div class="row"><div class="d">S3 SVG &lt;text dx="0 0 0 0 4"&gt; (kerning tweak on 5th char)</div><svg width="420" height="44"><text id="s3" x="0" dx="0 0 0 0 4" y="34" class="t">129+871=</text></svg></div>
<div class="row"><div class="d">S4 SVG &lt;text rotate="0 0 5"&gt;</div><svg width="420" height="44"><text id="s4" x="0" rotate="0 0 5" y="34" class="t">129+871=</text></svg></div>
<div class="row"><div class="d">S5 SVG textLength=400 lengthAdjust=spacing</div><svg width="420" height="44"><text id="s5" x="0" y="34" textLength="400" lengthAdjust="spacing" class="t">129+871=</text></svg></div>
<div class="row"><div class="d">S6 SVG &lt;textPath&gt; on a curve</div><svg width="420" height="80"><path id="p6" d="M10,60 Q200,0 410,60" fill="none" stroke="#eee"/><text class="t"><textPath id="s6" href="#p6">129+871=</textPath></text></svg></div>
<div class="row"><div class="d">C1 canvas fillText</div><canvas id="c1" width="420" height="44"></canvas></div>
<div class="row"><div class="d">C2 canvas letterSpacing='3px'</div><canvas id="c2" width="420" height="44"></canvas></div>
<div class="row"><div class="d">C3 canvas textRendering='optimizeSpeed'</div><canvas id="c3" width="420" height="44"></canvas></div>
<div class="row"><div class="d">C4 canvas fillText maxWidth=150</div><canvas id="c4" width="420" height="44"></canvas></div>
<div class="row"><div class="d">C5 canvas fontVariantCaps / fontKerning none</div><canvas id="c5" width="420" height="44"></canvas></div>
<div class="row"><div class="d">E1 contenteditable (typed by harness)</div><div id="e1" class="t" contenteditable="true" style="min-width:300px;outline:1px dashed #aaa"></div></div>
<div class="row"><div class="d">F1 plain text for find/copy: 129+871=</div><div id="f1" class="t">129+871=</div></div>
<script>
const FONT = '32px GC';
const results = {{ ua: navigator.userAgent, tag: 'page2' }};
function draw(id, setup, maxw) {{
  try {{
    const ctx = document.getElementById(id).getContext('2d');
    ctx.font = FONT; setup(ctx);
    if (maxw) ctx.fillText('129+871=', 0, 34, maxw); else ctx.fillText('129+871=', 0, 34);
    return ctx.measureText('129+871=').width;
  }} catch (err) {{ return 'ERR ' + err; }}
}}
async function run() {{
  try {{
    await document.fonts.load(FONT); await document.fonts.ready;
    results.c1 = draw('c1', c => {{}});
    results.c2 = draw('c2', c => {{ c.letterSpacing = '3px'; }});
    results.c3 = draw('c3', c => {{ c.textRendering = 'optimizeSpeed'; }});
    results.c4 = draw('c4', c => {{}}, 150);
    results.c5 = draw('c5', c => {{ c.fontVariantCaps = 'small-caps'; c.fontKerning = 'none'; }});
    for (const id of ['s1','s2','s3','s4','s5']) {{
      try {{ results[id] = document.getElementById(id).getComputedTextLength(); }} catch (err) {{ results[id] = 'ERR ' + err; }}
    }}
    results.find_1000 = window.find ? window.find('1000') : 'n/a';
    window.getSelection().removeAllRanges();
    results.find_expr = window.find ? window.find('871=') : 'n/a';
    window.getSelection().removeAllRanges();
    const r = document.createRange(); r.selectNodeContents(document.getElementById('f1'));
    window.getSelection().addRange(r); results.copy_text = window.getSelection().toString();
    window.getSelection().removeAllRanges();
    results.innerText = document.getElementById('f1').innerText;
    window.__RESULTS = results; document.title = 'DONE';
    if (location.protocol.startsWith('http')) await fetch('/post', {{ method: 'POST', body: JSON.stringify(results) }});
  }} catch (err) {{ document.title = 'ERR ' + err; }}
}}
run();
</script></body></html>'''
open('page2.html', 'w').write(page)
print('ok')
