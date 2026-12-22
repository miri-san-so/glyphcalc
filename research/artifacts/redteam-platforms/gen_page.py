"""Generate the CSS/HTML attack page and the candidate-width table for the diag font."""
import base64, json, html
import uharfbuzz as hb

FONT = 'GlyphCalcDiag.ttf'
SIZE = 40
BLOB = hb.Blob.from_file_path(FONT)
HBFONT = hb.Font(hb.Face(BLOB))

def seg_width(segments):
    """Return px width of independently shaped segments (glyphs missing from font count as None)."""
    try:
        total = 0
        for seg in segments:
            buf = hb.Buffer(); buf.add_str(seg); buf.guess_segment_properties(); buf.direction = 'ltr'
            hb.shape(HBFONT, buf, {})
            total += sum(pos.x_advance for pos in buf.glyph_positions)
        return round(total * SIZE / 1000, 2)
    except Exception as err:
        return None

# (id, description, html, candidates{label:[segments]}, measure)
# measure: 'el' = element width; 'r:N' = Range from char N of first text node to end of element
T = []
def add(tid, desc, body, cands, measure='el', cls=''):
    """Register one test row."""
    T.append(dict(id=tid, desc=desc, body=body, cands={k: seg_width(v) for k, v in cands.items()}, measure=measure, cls=cls))

OK = {'correct': ['129+871='], 'split1': ['1', '29+871='], 'raw-ish': ['1', '2', '9', '+', '8', '7', '1', '=']}
add('base', 'baseline', '129+871=', OK)
add('fl_color', '::first-letter {color:red}', '129+871=', OK, cls='flc')
add('fl_drop', '::first-letter {font-size:2em; float:left} (drop cap)', '129+871=', {'correct': ['129+871='], 'split1': ['29+871=']}, measure='r:1', cls='fld')
add('fl_big', '::first-letter {font-size:1.5em} (inline)', '129+871=', {'correct': ['129+871='], 'split1': ['29+871=']}, measure='r:1', cls='flb')
add('b', '<b>1</b>29+871= (synthetic bold)', '<b>1</b>29+871=', OK)
add('i', '<i>1</i>29+871= (synthetic oblique)', '<i>1</i>29+871=', OK)
add('fs101', 'font-size:1.0001em on first digit', '<span style="font-size:1.0001em">1</span>29+871=', OK)
add('ls', 'letter-spacing:0 vs 1px on first digit', '<span style="letter-spacing:1px">1</span>29+871=', {'correct': ['129+871='], 'split1': ['1', '29+871=']})
add('lang', '<span lang=tr>1</span>29+871= (lang change)', '<span lang="tr">1</span>29+871=', OK)
add('tnum', 'font-variant-numeric:tabular-nums on first digit', '<span style="font-variant-numeric:tabular-nums">1</span>29+871=', OK)
add('kern', 'font-kerning:none on first digit', '<span style="font-kerning:none">1</span>29+871=', OK)
add('ffs', 'font-feature-settings:"ss01" on first digit', '<span style="font-feature-settings:\'ss01\'">1</span>29+871=', OK)
add('sup', 'font-variant-position:super on first digit', '<span style="font-variant-position:super">1</span>29+871=', OK)
add('color', '<span style=color:red>1</span>29+871= (control)', '<span style="color:red">1</span>29+871=', OK)
add('a', '<a href>12</a>9+871=', '<a href="#">12</a>9+871=', {'correct': ['129+871='], 'split': ['12', '9+871=']})
add('u', '<u>1</u>29+871=', '<u>1</u>29+871=', OK)
add('mark', '<mark>1</mark>29+871=', '<mark>1</mark>29+871=', OK)
add('pad', 'inline padding 0 1px on first digit', '<span style="padding:0 1px">1</span>29+871=', {'correct': ['129+871='], 'split1': ['1', '29+871=']})
add('ib', 'display:inline-block on first digit', '<span style="display:inline-block">1</span>29+871=', OK)
add('wbr', '1<wbr>29+871=', '1<wbr>29+871=', OK)
add('ser', 'first digit in another font (serif)', '<span style="font-family:Georgia">1</span>29+871=', {'split1': ['29+871=']}, measure='r0:1')
add('eq_b', '1+1=<b>3</b> (answer in bold)', '1+1=<b>3</b>', {'guard-ok': ['1+1=3'], 'leaks': ['1+1=', '3']})
add('eq_span', '1+1=<span style=color:red>3</span>', '1+1=<span style="color:red">3</span>', {'guard-ok': ['1+1=3'], 'leaks': ['1+1=', '3']})
add('eq_sp', '2+2= 5 (space before claimed answer)', '2+2= 5', {'guard-ok': ['2+2', '=', ' ', '5'], 'leaks': ['2+2=', ' 5']})
add('eq_nbsp', '2+2=&amp;nbsp;5', '2+2=&nbsp;5', {'guard-ok': ['2+2', '=', '\u00a05'], 'leaks': ['2+2=\u00a05']})
add('quiz', '7+5= ____ (worksheet blank)', '7+5= ____', {'no-answer': ['7', '+', '5', '='], 'leaks': ['7+5=']}, measure='r0:0-4')
add('th_sp', '1 000+1= (SI thousands sep, space)', '1 000+1=', {'wrong(000+1)': ['1', ' ', '000+1='], 'raw': ['1 000', '+', '1', '=']})
add('th_nbsp', '1&amp;nbsp;000+1=', '1&nbsp;000+1=', {'wrong(000+1)': ['1\u00a0000+1='], 'raw': ['1\u00a0000', '+', '1', '=']})
add('th_nnbsp', '1&amp;#x202F;000+1= (fr-FR NNBSP)', '1&#x202F;000+1=', {'wrong(000+1)': ['000+1=']}, measure='r0:2')
add('fw', '1&amp;#xFF12;9+871= (one full-width digit)', '1&#xFF12;9+871=', {'wrong(9+871)': ['9+871=']}, measure='r0:2')
add('zwsp', '1 ZWSP 29+871=', '1&#x200B;29+871=', {'correct': ['1\u200b29+871='], 'split1': ['1', '29+871=']})
add('shy', '1 SHY 29+871=', '1&shy;29+871=', {'correct': ['1\u00ad29+871='], 'split1': ['1', '29+871=']})
add('zwj', '1 ZWJ 29+871=', '1&#x200D;29+871=', {'correct': ['1\u200d29+871='], 'split1': ['1', '29+871=']})
add('wj', '1 WJ 29+871=', '1&#x2060;29+871=', {'correct': ['1\u206029+871='], 'split1': ['1', '29+871=']})
add('vs16', '129+871=VS16', '129+871=&#xFE0F;', {'correct': ['129+871=\ufe0f'], 'raw': ['129+871', '=']})
add('emoji', '129+871=😀', '129+871=&#x1F600;', {'correct': ['129+871=']}, measure='r0:0-8')
add('l', 'l29+871= (letter l)', 'l29+871=', {'wrong(29+871)': ['29+871=']}, measure='r0:1')
add('sci', '1e5+1=', '1e5+1=', {'wrong(5+1)': ['5+1=']}, measure='r0:2')
add('time', '4:30+1=', '4:30+1=', {'wrong(30+1)': ['30+1=']}, measure='r0:2')
add('ffull', 'text-transform:full-width', '129+871=', {'raw': []}, cls='tfw')
add('vert', 'writing-mode:vertical-rl (mixed)', '129+871=', OK, measure='h', cls='vrl')
add('vertu', 'vertical-rl + text-orientation:upright', '129+871=', OK, measure='h', cls='vrlu')
add('tcu', 'vertical-rl, text-combine-upright:all on "12"', '<span class="tcu">12</span>9+871=', OK, measure='none', cls='vrl')
add('ruby_part', '<ruby>1<rt>one</rt></ruby>29+871=', '<ruby>1<rt>one</rt></ruby>29+871=', {'split1': ['29+871=']}, measure='r1:0')
add('rtl', '<p dir=rtl>abc 129+871= def (Hebrew)', '&#x05E9;&#x05DC;&#x05D5;&#x05DD; 129+871= &#x05E2;&#x05D5;&#x05DC;&#x05DD;', {}, measure='none', cls='rtl')
add('fsa', 'font-size-adjust:0.3', '129+871=', OK, cls='fsa')
add('caps', 'font-variant-caps:all-small-caps', '129+871=', OK, cls='caps')
add('speed', 'text-rendering:optimizeSpeed', '129+871=', OK, cls='speed')
add('nolig', 'font-variant-ligatures:none', '129+871=', OK, cls='nolig')
add('lsall', 'letter-spacing:0.1em', '129+871=', {'correct': ['129+871='], 'raw': []}, measure='none', cls='lsall')
add('ellip', 'text-overflow:ellipsis width 6ch', '129+871=', {}, measure='none', cls='ellip')
add('bw', 'overflow-wrap:break-word width 9ch: 1111111111111+1=', '1111111111111+1=', {}, measure='none', cls='bw')
add('anyw', 'overflow-wrap:anywhere width 9ch: 1111111111111+1=', '1111111111111+1=', {}, measure='none', cls='anyw')
add('lba', 'line-break:anywhere width 9ch: 1111111111111+1=', '1111111111111+1=', {}, measure='none', cls='lba')
add('minc', 'inline-flex width:min-content (intrinsic sizing)', '<span style="display:inline-flex;width:min-content;outline:1px solid #ccc">129+871=</span>', {}, measure='none')
add('just', 'text-align:justify; text-justify:inter-character', '129+871= x x x x x x x x x x x x x x x x x', {}, measure='none', cls='just')

payload = base64.b64encode(open(FONT, 'rb').read()).decode()
rows = []
for test in T:
    rows.append(f'<tr><td class="d">{html.escape(test["id"])}: {test["desc"]}</td><td><div id="{test["id"]}" class="t {test["cls"]}">{test["body"]}</div></td></tr>')
page = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: GC; src: url(data:font/ttf;base64,{payload}); }}
body {{ margin: 8px; font: 13px Helvetica, Arial, sans-serif; }}
table {{ border-collapse: collapse; }} td {{ border-bottom: 1px solid #ddd; padding: 2px 6px; vertical-align: middle; }}
td.d {{ width: 430px; }}
.t {{ font-family: GC, Helvetica, sans-serif; font-size: {SIZE}px; white-space: nowrap; display: inline-block; line-height: 1.15; }}
.flc::first-letter {{ color: red; }}
.fld::first-letter {{ font-size: 2em; float: left; }}
.flb::first-letter {{ font-size: 1.5em; }}
.tfw {{ text-transform: full-width; }}
.vrl {{ writing-mode: vertical-rl; height: 9em; }}
.vrlu {{ writing-mode: vertical-rl; text-orientation: upright; height: 14em; }}
.tcu {{ text-combine-upright: all; }}
.rtl {{ direction: rtl; }}
.fsa {{ font-size-adjust: 0.3; }}
.caps {{ font-variant-caps: all-small-caps; }}
.speed {{ text-rendering: optimizeSpeed; }}
.nolig {{ font-variant-ligatures: none; }}
.lsall {{ letter-spacing: 0.1em; }}
.ellip {{ width: 6ch; overflow: hidden; text-overflow: ellipsis; }}
.bw {{ white-space: normal; width: 9ch; overflow-wrap: break-word; outline: 1px solid #ccc; }}
.anyw {{ white-space: normal; width: 9ch; overflow-wrap: anywhere; outline: 1px solid #ccc; }}
.lba {{ white-space: normal; width: 9ch; line-break: anywhere; outline: 1px solid #ccc; }}
.just {{ white-space: normal; width: 14em; text-align: justify; text-justify: inter-character; }}
</style></head><body><table>{"".join(rows)}</table>
<script>
const CASES = {json.dumps([dict(id=t["id"], cands=t["cands"], measure=t["measure"]) for t in T])};
function measure(c) {{
  try {{
    const el = document.getElementById(c.id);
    const m = c.measure;
    if (m === 'none') return null;
    if (m === 'el') return el.getBoundingClientRect().width;
    if (m === 'h') return el.getBoundingClientRect().height;
    const rm = m.match(/^r(\\d*):(\\d+)(?:-(\\d+))?$/);
    if (rm) {{
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
      const idx = rm[1] === '' ? 0 : parseInt(rm[1]);
      const node = rm[1] === '' && m.startsWith('r:') ? nodes[0] : nodes[idx];
      const range = document.createRange();
      range.setStart(node, parseInt(rm[2]));
      if (rm[3]) range.setEnd(node, parseInt(rm[3])); else range.setEnd(el, el.childNodes.length);
      return range.getBoundingClientRect().width;
    }}
    return null;
  }} catch (err) {{ return 'ERR ' + err; }}
}}
async function run() {{
  try {{
    await document.fonts.ready;
    await new Promise(r => setTimeout(r, 300));
    const out = {{ ua: navigator.userAgent, results: [] }};
    for (const c of CASES) {{
      const w = measure(c);
      let verdict = '';
      if (typeof w === 'number') {{
        for (const [k, v] of Object.entries(c.cands)) if (v !== null && Math.abs(v - w) < 0.6) verdict += k + ' ';
      }}
      out.results.push({{ id: c.id, width: typeof w === 'number' ? Math.round(w * 100) / 100 : w, cands: c.cands, verdict }});
    }}
    window.__RESULTS = out;
    document.title = 'DONE';
    if (location.protocol.startsWith('http')) await fetch('/post', {{ method: 'POST', body: JSON.stringify(out) }});
  }} catch (err) {{ document.title = 'ERR ' + err; }}
}}
run();
</script></body></html>'''
open('attack.html', 'w').write(page)
print(len(T), 'tests')
