"""Gallery, glossary and grid parts."""
import json
import ast
import re

from common import *

CASES_DIR = os.path.join(REPO, "tests")
D50_DIR = os.path.join(REPO, "tests", "fixtures", "d50-control")
V1_DIR = os.path.join(REPO, "tests", "fixtures", "v1-control")
V1_INPUTS = ["2024-12-23=", "555-123-4567=", "2+2= 5", "1 000+1=", "0x10+1=", "10-2-3=", "2+2=5", "1.5+2.25=",
             "-3+5=", "12-4+7=", "512*512=", "1,5+2=", "l29+871="]


def visible(shaper, display_map, text, hidden_advances):
    """Return the visible line a reader sees for one text.

    Args:
        shaper: Shaper of the font.
        display_map: its display map.
        text: input.
        hidden_advances: True for the v1 control (hidden glyphs are blank cells).
    """
    try:
        names, clusters, _advances = shaper.shape(text)
        return test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map),
                                              hidden_advances)
    except Exception as error:
        raise RuntimeError(f"visible({text!r}) failed: {error}") from error


def case_notes(file_name, variable):
    """Return [(input, note)] for a case file: the nearest preceding section comment plus any inline comment.

    Args:
        file_name: case module file name.
        variable: tuple variable name.
    """
    try:
        path = os.path.join(CASES_DIR, file_name)
        source = open(path, encoding="utf-8").read()
        lines = source.splitlines()
        tree = ast.parse(source)
        result = []
        import importlib
        values = getattr(importlib.import_module(file_name[:-3]), variable)
        for node in tree.body:
            if isinstance(node, ast.Assign) and node.targets[0].id == variable:
                for position, element in enumerate(node.value.elts):
                    text = values[position][0]
                    lineno = element.lineno
                    section = ""
                    for index in range(lineno - 2, -1, -1):
                        stripped = lines[index].strip()
                        if stripped.startswith("#"):
                            section = stripped.lstrip("# ").strip()
                            # continue upward through a wrapped comment block to its first line
                            while index > 0 and lines[index - 1].strip().startswith("#"):
                                index -= 1
                                section = lines[index].strip().lstrip("# ").strip() + " " + section
                            break
                    inline = ""
                    if "#" in lines[lineno - 1].split("),")[-1]:
                        inline = lines[lineno - 1].split("#", 1)[1].strip()
                    result.append((text, (section + (" | " + inline if inline else "")).strip()))
        return result
    except Exception as error:
        raise RuntimeError(f"case_notes failed: {error}") from error


def build_gallery():
    """Return (gallery, gallery_v1)."""
    try:
        _w, now_map = testlib.load_display_map(DISPLAY)
        now_shaper = Shaper(FONT)
        d50_map = testlib.load_display_map(os.path.join(D50_DIR, "GlyphCalc-preD50-Regular.display.json"))[1]
        d50_shaper = Shaper(os.path.join(D50_DIR, "GlyphCalc-preD50-Regular.ttf"))
        v1_map = testlib.load_display_map(os.path.join(V1_DIR, "GlyphCalc-v1-Regular.display.json"))[1]
        v1_shaper = Shaper(os.path.join(V1_DIR, "GlyphCalc-v1-Regular.ttf"))
        gallery, seen_inputs = [], set()
        for file_name, variable, tag in (("rt4_cases.py", "RT4_CASES", "rt4"), ("rt1_cases.py", "RT1_CASES", "rt1")):
            for text, note in case_notes(file_name, variable):
                if text in seen_inputs:
                    continue
                seen_inputs.add(text)
                before = visible(d50_shaper, d50_map, text, False)
                after = visible(now_shaper, now_map, text, False)
                if before != after:
                    gallery.append({"input": text, "before": before, "after": after, "note": note, "source": tag})
        gallery_v1 = []
        for text in V1_INPUTS:
            gallery_v1.append({"input": text, "v1": visible(v1_shaper, v1_map, text, True),
                               "now": visible(now_shaper, now_map, text, False)})
        return gallery, gallery_v1
    except Exception as error:
        raise RuntimeError(f"build_gallery failed: {error}") from error


GLOSSARY = [
    # (pattern text, regex, meaning, kind)
    ("zero..nine", r"^(zero|one|two|three|four|five|six|seven|eight|nine)$", "A digit exactly as typed (plain glyph, not yet read by the font).", "typed"),
    ("plus / hyphen / minus / asterisk / slash / equal / period", r"^(plus|hyphen|minus|asterisk|multiply|slash|divide|equal|period)$", "An operator, '=' or decimal point exactly as typed.", "typed"),
    ("aT<d>_<p>", r"^aT\d_\d+$", "TAG: digit d at position p (from the right) of the left operand of x or /.", "typed"),
    ("aF<d>_<p>", r"^aF\d_\d+$", "TAG: the first (leftmost) digit d of the left operand of x or /, at position p.", "typed"),
    ("aV<d>", r"^aV\d$", "CONFIRM: digit d of the left operand of x or / is confirmed.", "typed"),
    ("dT<d>", r"^dT\d$", "TAG: the one-digit divisor d of /.", "typed"),
    ("dV<d>", r"^dV\d$", "CONFIRM: the one-digit divisor d of / is confirmed.", "typed"),
    ("opT_<name>", r"^opT_[a-z]+$", "TAG: the operator of x or / (typed operator glyph name after the underscore).", "typed"),
    ("opV_<name>", r"^opV_[a-z]+$", "CONFIRM: the operator of x or / is confirmed.", "typed"),
    ("eqAT", r"^eqAT$", "TAG: the '=' of a + - chain or of x.", "typed"),
    ("eqDT", r"^eqDT$", "TAG: the '=' of a division.", "typed"),
    ("eqD<d>", r"^eqD\d$", "CONFIRM: the '=' of a division by d.", "typed"),
    ("xT<t>_<d>", r"^xT\d_\d$", "TAG: digit d (right of any point) of + - operand t; t=1 is the last operand.", "typed"),
    ("xI<t>_<d>", r"^xI\d_\d$", "TAG: integer digit d, left of the point, of operand t.", "typed"),
    ("ptT<t>", r"^ptT\d$", "TAG: the decimal point of operand t.", "typed"),
    ("oT<t>_<op>", r"^oT\d_[a-z]+$", "TAG: the operator with operand t on its right.", "typed"),
    ("cd<t><s>_<d>", r"^cd\d[PNH]_\d$", "CONFIRM: digit d of operand t; s is its term sign (P plus, N minus, H ASCII hyphen).", "typed"),
    ("cp<t><s>", r"^cp\d[PNH]$", "CONFIRM: the decimal point of operand t with term sign s.", "typed"),
    ("oV<t>_<op>", r"^oV\d_[a-z]+$", "CONFIRM: the operator with operand t on its right is confirmed.", "typed"),
    ("eqC", r"^eqC$", "CONFIRM: the '=' of a + - chain is confirmed; the rods will be built after it.", "typed"),
    ("pad", r"^pad$", "Zero-width padding zero before A in x and / (blank operand slots).", "pad"),
    ("pad<t>", r"^pad\d$", "PAD_OPERANDS: fraction padding after operand t (8 per operand).", "pad"),
    ("vpt<t>", r"^vpt\d$", "PAD_OPERANDS: virtual decimal point of operand t that has none.", "pad"),
    ("sgnSlot", r"^sgnSlot$", "PAD: the sign slot of the result rods.", "frame"),
    ("stopC / stopX", r"^stop[CX]$", "PAD: the top rod of the result (stopC fresh, stopX exhausted after FETCH).", "frame"),
    ("slotC", r"^slotC$", "PAD: an empty value rod of the + - result (169 of them).", "frame"),
    ("slotD", r"^slotD$", "An empty result slot of a division.", "frame"),
    ("nrX", r"^nrX$", "Never-real rod: no operand reaches this column, so it stays empty.", "rod"),
    ("rv<a>_<L|X>", r"^rv(p\d+|n\d+|0)_[LX]$", "FETCH: rod holding the signed column sum a (p positive, n negative); L = still live, X = exhausted this pass.", "rod"),
    ("ptrL / ptrX", r"^ptr[LX]$", "The point rod of the result, live or exhausted.", "rod"),
    ("dH<d>", r"^dH\d$", "An operand digit d already read by FETCH (hidden ligature that later passes skip).", "operand-read"),
    ("padH", r"^padH$", "A padding glyph already read by FETCH.", "operand-read"),
    ("ptH", r"^ptH$", "A decimal point already read by FETCH.", "operand-read"),
    ("ne<e>_<c>", r"^ne(p\d+|n\d+|0)_(p\d+|n\d+|0)$", "NORMALIZE: signed digit e and carry c of a rod (p positive, n negative).", "rod"),
    ("ptc<c>", r"^ptc\d$", "NORMALIZE: carry c arriving at the point rod.", "rod"),
    ("sg<e><P|M>", r"^sg(p\d+|n\d+|0)[PM]$", "LOCAL: signed digit e plus the sign of the result (P positive, M negative).", "rod"),
    ("pU / pP / pM", r"^p[UPM]$", "LOCAL: sign state (undecided / positive / negative) of the point rod.", "rod"),
    ("rs<v>_<b>", r"^rs\d_\d$", "RIPPLE: magnitude digit v of a positive result, borrow out b.", "rod"),
    ("rn<v>_<b>", r"^rn\d_\d$", "RIPPLE: magnitude digit v of a negative result, borrow out b.", "rod"),
    ("pR<U|P|M><b>", r"^pR[UPM]\d$", "RIPPLE: the point rod with sign and borrow.", "rod"),
    ("da<v>", r"^da\d$", "Division: copy of A digit v.", "operand-read"),
    ("q<d>_<r>_<v>", r"^q\d_\d_\d$", "Division: quotient digit v by divisor d with running remainder r.", "rod"),
    ("bq", r"^bq$", "Blank rod, or a blanked leading result digit (GDEF ligature, SEAL skips it).", "blank"),
    ("bx<K><v>", r"^bx[LMTU]\d$", "Multiplication: confirmed B digit v heading a grid row of kind K (L low, M middle, T top, U single).", "grid"),
    ("xb<kind><b>", r"^xb(Lb|Lt|Mb|Mt|T|U)\d$", "Multiplication: blank grid cell inserted by PAD with multiplier digit b baked in.", "grid"),
    ("xf<R|Q|P>_<a>_<b>", r"^xf[RQP]_\d_\d$", "Multiplication: filled cell that knows A digit a and B digit b (R body, Q tail, P top row).", "grid"),
    ("xs<R|Q|P>_<low>_<high>", r"^xs[RQP]_\d_\d$", "Multiplication: carry-save cell holding a column sum as low and high digits.", "grid"),
    ("xc_<d>_<c>_<h>", r"^xc_\d_\d_\d$", "Multiplication: top-row cell after CARRY: final digit d, carry out c, own high digit h.", "grid"),
    ("eqX", r"^eqX$", "Multiplication: the '=' that starts the product rods.", "frame"),
    ("topX", r"^topX$", "Multiplication: top rod, reads a cell only on overflow (B longer than 20 digits).", "frame"),
    ("rodX", r"^rodX$", "Multiplication: an empty product rod.", "frame"),
    ("xr<v>", r"^xr\d$", "Multiplication: product rod holding digit v (READ output).", "rod"),
    ("h<v>", r"^h\d$", "Final hidden result digit v (after ZEROS), invisible, zero advance.", "result-hidden"),
    ("hMinus / hPoint / hRem / hErr", r"^h(Minus|Point|Rem|Err)$", "Final hidden result sign, point, remainder 'r' or error mark.", "result-hidden"),
    ("eqDone", r"^eqDone$", "SEAL: the '=' of a finished expression.", "frame"),
    ("hBar<v>", r"^hBar\d$", "Final hidden repeating fraction digit v (D55): drawn with a bar over it once revealed; invisible, zero advance.", "result-hidden"),
    ("hDivPt<r>", r"^hDivPt\d$", "Final hidden decimal point of a division, carrying the last remainder r for ss02 (D55). One Type 2 substitution writes it together with the whole fraction.", "result-hidden"),
    ("hs<v>", r"^hs\d$", "SEAL: sealed result digit v, not yet revealed: an underlined block crossed by a white X (D54).", "result-sealed"),
    ("hsMinus / hsPoint / hsRem / hsErr", r"^hs(Minus|Point|Rem|Err)$", "SEAL: sealed minus, point, remainder or error mark: the crossed pending block.", "result-sealed"),
    ("hsBar<v> / hsDivPt<r>", r"^hs(Bar|DivPt)\d$", "SEAL: sealed barred digit or division point: the crossed pending block (D55).", "result-sealed"),
    ("res<v>", r"^res\d$", "Visible, underlined result digit v (the last is written by SEAL, the rest by REVEAL).", "result-visible"),
    ("resBar<v> / resDivPt<r>", r"^res(Bar|DivPt)\d$", "Visible underlined result: a repeating digit v with a bar (digit, underline and a zero-advance overbar helper), or the division point (D55).", "result-visible"),
    ("resMinus / resPoint / resRem / resErr", r"^res(Minus|Point|Rem|Err)$", "Visible underlined result minus, point, remainder 'r' or error mark.", "result-visible"),
    # v3.0: tiered rods (D56)
    ("hd<t><P|N>_<d> / hpt<t> / hpad<t>", r"^(hd\d[PN]_\d|hpt\d|hpad\d)$", "Short tier (v3.0): digit d, point or padding of operand t already read by FETCH_t, hidden like dH / ptH / padH but per operand and signed, so UNHIDE can make it readable again if the long tier is needed.", "operand-read"),
    ("ovf1", r"^ovf1$", "Short tier (v3.0): the short frame's top rod read a digit, so this sum needs the long frame; EXPAND replaces it.", "frame"),
    ("topL / topLX", r"^topLX?$", "Long tier (v3.0): the top rod of the long frame (topLX once exhausted).", "frame"),
    ("vL", r"^vL$", "Long tier (v3.0): an empty long rod added by EXPAND (140 of them).", "frame"),
    ("nrXL", r"^nrXL$", "Long tier (v3.0): a long rod no operand reaches.", "rod"),
    ("rvL<a>_<L|X>", r"^rvL(p\d+|n\d+|0)_[LX]$", "Long tier (v3.0): long rod holding the signed column sum a, as rv but read by FETCH_1L to FETCH_4L.", "rod"),
    # v3.0: `=?` (D57)
    ("eqShown", r"^eqShown$", "REVEAL_EQ (v3.0): the plain '=' of a finished, fully revealed result. Until then the '=' of a recognised expression draws =?.", "frame"),
    # v3.0: the two-digit division grid (D58)
    ("kdT<d>_<p> / kdF<d>_<p> / kdV<d>", r"^kd(T\d_\d|F\d_\d|Fz\d|V\d|Vz)$", "Division grid (v3.0): divisor digit d at position p from the right, tagged (kdT), confirmed first digit (kdF) or confirmed (kdV).", "typed"),
    ("kdpad", r"^kdpad$", "Division grid: padding of the divisor up to two digits (counts as 0).", "pad"),
    ("kdOp_<name>", r"^kdOp_[a-z]+$", "Division grid: the confirmed / or ÷ of a two-digit division.", "typed"),
    ("kdEqT / kdEq / kdEq0 / kdEqR", r"^kdEq(T|0|R)?$", "Division grid: the '=' tagged, confirmed (kdEq, divisor > 0; draws =?), for a zero divisor (kdEq0) or in the ss02 remainder layout (kdEqR).", "typed"),
    ("kdslot<t>", r"^kdslot\d+$", "Division grid: slot t after the operator; KDIV_COPY makes it read digit t of the dividend.", "frame"),
    ("kdcp<d> / kdcpL<d>", r"^kdcpL?\d$", "Division grid: a slot that copied dividend digit d (kdcpL for slot 1, whose block has the final row).", "operand-read"),
    ("kd2Op_<name>", r"^kd2Op_[a-z]+$", "Division grid (v3.3): the confirmed / or ÷ of a two-digit division, a separate glyph so the shared grid knows the divisor has two digits.", "typed"),
    ("kd2slot<t>", r"^kd2slot\d+$", "Division grid (v3.3): slot t after a two-digit division's operator; KDIV_COPY makes it read digit t of the dividend, like kdslot.", "frame"),
    ("kd2cp<d> / kd2cpL<d>", r"^kd2cpL?\d$", "Division grid (v3.3): a two-digit division's slot that copied dividend digit d (kd2cpL for slot 1).", "operand-read"),
    ("kd2x / kd2xF", r"^kd2xF?$", "Division grid (v3.3): the dummy top cell of a row in a two-digit division (kd2xF in the final row); CASCADE sets it to 0 or 9 from the sign of the cell below.", "grid"),
    ("kdvz<d> / kdvzf<d>_<b>", r"^kdvz(f\d_\d|\d)$", "Division grid: row 1's c_0 cell holding the dividend digit d (kdvz), and the same after KDIV_FILL_B knows the divisor digit b (kdvzf).", "grid"),
    ("kdnull", r"^kdnull$", "Division grid: a slot that read the dividend's padding: no phase (a GDEF mark).", "blank"),
    ("kddvd<d>", r"^kddvd\d$", "Division grid: the dividend digit d brought down by this phase (0 in the fraction phases).", "grid"),
    ("kdvb<row> / kdvbt<row>", r"^kdvbt?[1-5F]$", "Division grid: a blank cell of row 1 to 5 (F: the final row) inserted by KDIV_EXPAND (kdvbt: the top cell).", "grid"),
    ("kdvf<row>_<b>", r"^kdvf[1-5F]_\d$", "Division grid: a cell that knows its divisor digit b (KDIV_FILL_B).", "grid"),
    ("kdvo<d>_<op><c> / kdvF<d>_<op><c>", r"^kdv[oF]\d_(S|A|I)m?\d$", "Division grid: a cell after KDIV_CASCADE: digit d, the row's operation (S subtract, A add, I idle) and the carry it passes left (m = minus). kdvF: a final-row cell, which holds the remainder.", "grid"),
    ("kdhb<r> / kdhd<r>_<q>_<s>", r"^kdh(b\d|d\d_\d+_\d)$", "Division grid: a row head, blank (kdhb) or computed: the partial quotient q after trial row r and the sign s of the row's result (1 negative).", "grid"),
    ("kdc<d>_<e>", r"^kdc\d_\d$", "Division grid: a remainder cell after the KDIV_EQ passes: digit d, and e = 1 while it equals the earlier remainder under test.", "grid"),
    ("kdS<state>", r"^kdS(\d|n|z)$", "Division grid: a phase's summary cell: which earlier remainder this one equals (digit p: the one p phases back), z for 0, n for none.", "grid"),
    ("kdD<state>", r"^kdD(pre|post|evZ|ev\d)$", "Division grid: a phase's decision cell: no event yet (pre), the decimal ends here (evZ), a repetend of p digits starts (ev<p>), or an earlier phase decided (post).", "grid"),
    ("kdfd<d><status>", r"^kdfd\d[HPBC]$", "Division grid: fraction digit d of a phase with its status: H hidden (after the end), P plain, B barred (repetend), C cut (the 8 digits do not end it: … follows).", "grid"),
    ("kdpt<I|F>", r"^kdpt[IF]$", "Division grid: slot 1's quotient holder: the result is an integer (I) or has a fraction (F).", "grid"),
    ("kdqrod<p> / kdqr<d>", r"^kdqr(od\d+|\d)$", "Division grid: quotient rod p, empty (kdqrod) or holding digit d after KDIV_QREAD (kdqr).", "rod"),
    ("kdptrod / kdfrod<k> / kdmkrod", r"^kd(ptrod|frod\d|mkrod)$", "Division grid: the point rod, fraction rod k and the cut-marker rod after the '='; KDIV_FREAD fills them, marker first.", "frame"),
    ("kdrTop / kdrrod / kdrr<d><flag>", r"^kdr(Top|rod|r\d[nz])$", "Division grid, ss02 layout: the 'r' rod and the remainder rods (KDIV_RREAD).", "rod"),
    ("hCut / hsCut / resCut", r"^(h|hs|res)Cut$", "The cut marker … of a decimal that does not end within 8 digits: hidden, sealed (three small squares, not a digit block) and shown. It is written first, so no cut can show the truncated digits without it.", "result-visible"),
    ("hNull / hsNull / resNull", r"^(h|hs|res)Null$", "Division grid, ss02: an empty result glyph for a leading zero of the remainder after 'r' (draws nothing).", "result-hidden"),
]


def build_glossary(names):
    """Return the glossary list; verify every name matches exactly one regex.

    Args:
        names: all internal glyph names of the pipeline.
    """
    try:
        compiled = [re.compile(entry[1]) for entry in GLOSSARY]
        problems = []
        used = set()
        for name in names:
            hits = [index for index, regex in enumerate(compiled) if regex.match(name)]
            if len(hits) != 1:
                problems.append(f"{name}: {len(hits)} matches {[GLOSSARY[index][0] for index in hits]}")
            used.update(hits)
        unused = [GLOSSARY[index][0] for index in range(len(GLOSSARY)) if index not in used]
        entries = [{"pattern": pattern, "regex": regex, "meaning": meaning, "kind": kind}
                   for pattern, regex, meaning, kind in GLOSSARY]
        return entries, problems, unused
    except Exception as error:
        raise RuntimeError(f"build_glossary failed: {error}") from error


CELL_PATTERNS = [
    (re.compile(r"^bx([LMTU])(\d)$"), lambda m: {"role": "row head (confirmed B digit)", "row_kind": m[1], "b_digit": int(m[2])}),
    (re.compile(r"^xb(Lb|Lt|Mb|Mt|T|U)(\d)$"), lambda m: {"role": "blank cell", "blank_kind": m[1], "b_digit": int(m[2])}),
    (re.compile(r"^xf([RQP])_(\d)_(\d)$"), lambda m: {"role": "filled cell", "cell_kind": m[1], "a_digit": int(m[2]), "b_digit": int(m[3])}),
    (re.compile(r"^xs([RQP])_(\d)_(\d)$"), lambda m: {"role": "carry-save sum", "cell_kind": m[1], "low": int(m[2]), "high": int(m[3]), "sum": int(m[3]) * 10 + int(m[2])}),
    (re.compile(r"^xc_(\d)_(\d)_(\d)$"), lambda m: {"role": "carried top-row cell", "digit": int(m[1]), "carry_out": int(m[2]), "own_high": int(m[3])}),
]
GRID_STAGES = ["PAD", "MUL_FILL_A0", "MUL_FILL_A", "MUL_CSA", "MUL_CARRY", "MUL_READ", "ZEROS", "REVEAL"]
CELLS_PER_ROW = 21


def decode_name(name):
    """Return the decoded fields of a grid or rod glyph name.

    Args:
        name: internal glyph name.
    """
    try:
        for regex, builder in CELL_PATTERNS:
            match = regex.match(name)
            if match:
                return builder(match)
        for regex, role in ((re.compile(r"^xr(\d)$"), "product rod digit"), (re.compile(r"^h(\d)$"), "hidden result digit"),
                            (re.compile(r"^hs(\d)$"), "sealed result digit"), (re.compile(r"^res(\d)$"), "visible result digit")):
            match = regex.match(name)
            if match:
                return {"role": role, "digit": int(match[1])}
        return {"role": name}
    except Exception as error:
        raise RuntimeError(f"decode_name failed: {error}") from error


def build_grid():
    """Return the grid section for 12*34=."""
    try:
        paths = truncated_paths(FONT, "regular")
        text = "12*34="
        out = {"input": text, "stages": {}}
        for stage in GRID_STAGES:
            count = LOOKUPS.index(stage) + 1
            names = Shaper(paths[count]).shape(text)[0]
            heads = [index for index, name in enumerate(names) if name.startswith("bx")]
            entry = {"after_lookup": stage, "k": count, "names": names, "glyph_count": len(names), "cells": []}
            if heads:
                rows = []
                for row_index, head in enumerate(sorted(heads, reverse=True)):
                    # row 0 is the head nearest '=' (the last head); rows are listed row 0 first
                    rows.append((row_index, head))
                first_head = min(heads)
                operator_index = first_head - 1
                entry["structure"] = {
                    "pad_glyphs": [0, operator_index - 3],
                    "A_digits": [operator_index - 2, operator_index - 1],
                    "operator": operator_index,
                    "rows": [{"row": row_number, "head": head, "cells": [head + 1, head + CELLS_PER_ROW],
                              "cells_note": "21 cells, left to right k'=20..0 (k' = digit position of A, 0 rightmost)"}
                             for row_number, head in rows],
                }
                last_head = max(heads)
                eq_index = last_head + CELLS_PER_ROW + 1
                entry["structure"]["eqX"] = eq_index
                entry["structure"]["topX"] = eq_index + 1
                entry["structure"]["rods"] = [eq_index + 2, len(names) - 1]
                entry["structure"]["rods_note"] = "40 rods; rod c is read from column c of the grid (c = 0 is the last, rightmost rod)"
                for row_number, head in rows:
                    entry["cells"].append({"row": row_number, "col": None, "index": head, "name": names[head],
                                           "fields": decode_name(names[head])})
                    for offset in range(CELLS_PER_ROW):
                        position = head + 1 + offset
                        entry["cells"].append({"row": row_number, "col": CELLS_PER_ROW - 1 - offset, "index": position,
                                               "name": names[position], "fields": decode_name(names[position])})
                for rod_number, position in enumerate(range(eq_index + 2, len(names))):
                    entry["cells"].append({"row": "rod", "col": len(names) - 1 - position, "index": position,
                                           "name": names[position], "fields": decode_name(names[position])})
            out["stages"][stage] = entry
        return out
    except Exception as error:
        raise RuntimeError(f"build_grid failed: {error}") from error


if __name__ == "__main__":
    gallery, gallery_v1 = build_gallery()
    print(len(gallery))
    for item in gallery[:5]:
        print(item)
    for item in gallery_v1:
        print(item)
    names = json.load(open(os.path.join(WORK, "names.json")))
    entries, problems, unused = build_glossary(names)
    print(problems, unused)
    grid = build_grid()
    for stage, entry in grid["stages"].items():
        print(stage, entry["glyph_count"], entry.get("structure", {}).get("rods"), entry.get("structure", {}).get("eqX"))
