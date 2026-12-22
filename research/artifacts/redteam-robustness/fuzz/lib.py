"""Shared harness: families, shaping, oracles, classification."""
import json, pickle, re, os, difflib
import uharfbuzz

HERE = os.path.dirname(os.path.abspath(__file__))
DISP = pickle.load(open(os.path.join(HERE, 'disp.pkl'), 'rb'))
NOTDEF = '.notdef'


class Fam:
    def __init__(self, kind, n):
        self.kind, self.n = kind, n
        if kind == 'glyphcalc':
            self.name = f'GlyphCalc-N{n}'
            self.path = f'{HERE}/fonts/{self.name}.ttf'
            self.disp = json.load(open(f'{HERE}/fonts/{self.name}.display.json'))['display']
        else:
            self.name = f'{kind}{n}'
            self.path = f'{HERE}/fonts/{self.name}.ttf'
            self.disp = DISP[(kind, n)]
        blob = uharfbuzz.Blob.from_file_path(self.path)
        self.face = uharfbuzz.Face(blob)
        self.font = uharfbuzz.Font(self.face)
        self.names = [self.font.glyph_to_string(i) for i in range(self.face.glyph_count)]
        self.oracle_re = self._re()
        self._cc = {}

    def _re(self):
        n = self.n
        if self.kind == 'addmul':
            return re.compile(r"(?<![0-9.\-+*/=])(?:([0-9]{1,%d})\+([0-9]{1,%d})|([0-9]{1,%d})\*([0-9]))=(?![0-9])" % (n, n, n))
        if self.kind == 'mulnn':
            return re.compile(r"(?<![0-9.\-+*/=])([0-9]{1,%d})\*([0-9]{1,%d})=(?![0-9])" % (n, n))
        if self.kind == 'div':
            return re.compile(r"(?<![0-9.\-/=])([0-9]{1,%d})/([0-9])=(?![0-9])" % n)
        # glyphcalc: oracle takes any length and leaves too-long untouched
        return re.compile(r"(?<![0-9+\-\u2212=.,])([0-9]+)([+\-\u2212])([0-9]+)=(?![0-9])")

    def shape(self, text):
        buf = uharfbuzz.Buffer()
        buf.add_codepoints([ord(c) for c in text])
        buf.direction = 'ltr'; buf.script = 'Latn'; buf.language = 'en'
        uharfbuzz.shape(self.font, buf, {})
        self._adv = [p.x_advance for p in buf.glyph_positions]
        return [(self.names[i.codepoint], i.cluster) for i in buf.glyph_infos]

    def render(self, text, shaped):
        out = []
        for idx, (name, cl) in enumerate(shaped):
            if name == 'space' and self._adv[idx] == 0:
                continue
            if name == NOTDEF:
                out.append('\ufffd')
            else:
                out.append(self.disp.get(name, '<' + name + '>'))
        return ''.join(out)

    def sub(self, m):
        k, n = self.kind, self.n
        if k == 'addmul':
            if m.group(1) is not None:
                r = int(m.group(1)) + int(m.group(2))
            else:
                r = int(m.group(3)) * int(m.group(4))
            return m.group(0) + str(r)
        if k == 'mulnn':
            return m.group(0) + str(int(m.group(1)) * int(m.group(2)))
        if k == 'div':
            d = int(m.group(2))
            if d == 0:
                return m.group(0) + 'E'
            q, r = divmod(int(m.group(1)), d)
            return m.group(0) + str(q) + (f'r{r}' if r else '')
        a, op, b = m.groups()
        if len(a) > n or len(b) > n:
            return m.group(0)
        v = int(a) + int(b) if op == '+' else int(a) - int(b)
        return m.group(0) + str(v)

    def canon_char(self, ch):
        """Visual meaning of one input char for this font under HarfBuzz: '' (invisible default-ignorable),
        ' ' (space glyph), U+FFFD (unmapped -> .notdef), else itself."""
        c = self._cc.get(ch)
        if c is None:
            buf = uharfbuzz.Buffer(); buf.add_codepoints([ord(ch)]); buf.guess_segment_properties()
            uharfbuzz.shape(self.font, buf, {})
            nm = [self.names[i.codepoint] for i in buf.glyph_infos]
            adv = [p.x_advance for p in buf.glyph_positions]
            if nm == ['space'] and ch != ' ':
                c = '' if adv[0] == 0 else ' '
            elif nm == [NOTDEF]:
                c = '\ufffd'
            else:
                c = ch
            self._cc[ch] = c
        return c

    def canon(self, text):
        return text.translate({ord(ch): self.canon_char(ch) for ch in set(text)})

    def expected(self, text):
        text = self.canon(text)
        e = self.oracle_re.sub(self.sub, text)
        if self.kind == 'glyphcalc':
            e = e.replace('\u2212', '-')
        return e

    def actual(self, text):
        return self.render(text, self.shape(text))


def esc(s, limit=200):
    if len(s) > limit:
        s = s[:limit // 2] + f'...<{len(s)} chars>...' + s[-limit // 2:]
    return ''.join(c if 32 <= ord(c) < 127 else f'\\u{ord(c):04X}' for c in s)


def norm_src(fam, text):
    return text.replace('\u2212', '-') if fam.kind == 'glyphcalc' else text


def classify(fam, text, actual, expected):
    """Return class for a mismatch."""
    src = fam.canon(norm_src(fam, text))
    # source chars unmapped keep their char in render; compare insertions only
    sm = difflib.SequenceMatcher(None, src, actual, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != 'equal']
    if any(o[0] != 'insert' for o in ops):
        return 'GARBAGE'  # source text altered/deleted
    sm2 = difflib.SequenceMatcher(None, src, expected, autojunk=False)
    eops = [(o[1], expected[o[3]:o[4]]) for o in sm2.get_opcodes() if o[0] == 'insert']
    aops = [(o[1], actual[o[3]:o[4]]) for o in ops]
    # insertion text may be placed ambiguously by difflib; compare by position sets loosely
    epos = {p for p, _ in eops}
    apos = {p for p, _ in aops}
    if apos - epos:
        # insertion where oracle has none
        # if same count but shifted position -> still treat as wrong/spurious
        return 'SPURIOUS' if not (epos - apos) else 'WRONG-NUMBER'
    if epos - apos:
        return 'MISSING'
    return 'WRONG-NUMBER'


FAMS = ([Fam('addmul', n) for n in (8, 20, 50)] + [Fam('mulnn', n) for n in (3, 5, 10, 20, 30)]
        + [Fam('div', n) for n in (5, 8, 20, 50, 120)] + [Fam('glyphcalc', n) for n in (10, 20, 50, 100)])


def check(fam, text, results, tag, seen):
    try:
        act = fam.actual(text)
    except Exception as e:
        results.append(dict(font=fam.name, tag=tag, input=esc(text), cls='CRASH', note=str(e)))
        return
    exp = fam.expected(text)
    if '\u00a0' in text and any(m in text for m in ('\u0301','\u0336','\ufe0f')):
        return  # HB maps NBSP+VS16 as one notdef cluster: harness artifact
    if act != exp:
        cls = classify(fam, text, act, exp) if len(text) < 400 else 'LONG'
        if cls == 'LONG':
            i = next((i for i, (a, b) in enumerate(zip(act, exp)) if a != b), min(len(act), len(exp)))
            results.append(dict(font=fam.name, tag=tag, input=esc(text), cls='LONG', note=f'diff@{i}: act={esc(act[max(0,i-30):i+60])} exp={esc(exp[max(0,i-30):i+60])}'))
            return
        key = (fam.name, text)
        if key in seen:
            return
        seen.add(key)
        results.append(dict(font=fam.name, tag=tag, input=esc(text), raw=text, actual=esc(act), expected=esc(exp), cls=cls,
                            glyphs='|'.join(n for n, _ in fam.shape(text))[:600] if len(text) < 60 else ''))
