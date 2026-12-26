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
    ("bx<K><v>", r"^bx[LMTU]\d$", "Multiplication: confirmed B digit v (v4.0: the front end only; MUL_B_OPEN turns them into mBo).", "grid"),
    ("eqXV", r"^eqXV$", "Multiplication: the '=' once every register cell is final (MUL_REG_READ); SEAL only seals next to it.", "frame"),
    ("mBo<v> / mBd<v>", r"^mB[od]\d$", "Multiplication: a digit v of B that is still to be used (mBo) or already used up (mBd, a ligature, so the register's view skips it).", "typed"),
    ("mZ", r"^mZ$", "Multiplication: a register cell above the working window (a GDEF mark: skipped, blank).", "grid"),
    ("mBL / mBLT", r"^mBLT?$", "Multiplication: a blank register cell inserted by PAD (mBLT: the cell just above A's longest length).", "grid"),
    ("mEND", r"^mEND$", "Multiplication: the right end of the register; cell 0 is next to it.", "frame"),
    ("mM<a>_<r>", r"^mM\d_\d$", "Multiplication: a register cell holding A's digit a and the running-total digit r of its column (MUL_LOAD_A, MUL_SHIFT).", "grid"),
    ("mP<x>_<a>_<r>", r"^mP\d_\d_\d$", "Multiplication: a cell that knows this place's B digit x, A's digit a and the running digit r (MUL_XB).", "grid"),
    ("mL<x>_<a>_<r>", r"^mL\d_\d_\d$", "Multiplication: like mP, for the window's top cell when this is B's last place.", "grid"),
    ("mC<c>_<a>_<d>", r"^mC\d_\d_\d$", "Multiplication: a cell after MUL_ACC: its new running digit d, the carry c it passes up, and A's digit a.", "grid"),
    ("mK<c>_<d>", r"^mK\d_\d$", "Multiplication: the window's top cell after the last place: final digit d, carry c (always 0).", "grid"),
    ("mF<d>", r"^mF\d$", "Multiplication: a retired register cell, a final digit d of the product.", "grid"),
    ("kdEqT<b> / kdEq<b> / kdEqR<b>", r"^kdEq(T|R)?\d+$", "Division: the '=' of a division with a b-digit divisor: tagged by TAG, confirmed by CONFIRM (kdEq0: divisor 0, so E), or kdEqR under ss02.", "typed"),
    ("kdOp_<name>", r"^kdOp_[a-z]+$", "Division by 2 to 20 digits: the confirmed / or ÷.", "typed"),
    ("kstk<n>", r"^kstk\d+$", "Serial division: the completion token right after '=': every pass of the walk advances it, only the last (KS_DELM) removes it, and SEAL is blocked while it sits there.", "frame"),
    ("ksX / ksxb<d>", r"^ks(X|xb\d)$", "Serial division: a raw register cell spawned by PAD, and the same after it read divisor digit d (KS_LOADB).", "grid"),
    ("ksc<b><n><r>", r"^ksc\d{3}$", "Serial division: a register cell: its own divisor digit b, its right neighbour's digit n and its value digit r (the remainder so far).", "grid"),
    ("kst<k><b><n><r>", r"^kst\d{4}$", "Serial division: a register cell during a trial subtraction (k: borrow coming in).", "grid"),
    ("ksQ / ksZ / ksQR / ksZR", r"^ks(Q|Z|QR|ZR)$", "Serial division: a queue glyph: a place that will bring down a dividend digit (ksQ) or a 0 (ksZ); the R forms are the ss02 layout.", "frame"),
    ("ksqv<d>", r"^ksqv\d(R)?$", "Serial division: a queue glyph that read dividend digit d (KS_LOADA).", "operand-read"),
    ("ksqs<d><s>", r"^ksqs\d\d$", "Serial division: a quotient slot holding digit d (s: a nonzero digit is already to its left).", "rod"),
    ("ksrU / ksrS<d> / ksrZ", r"^ks(rU|rS\d|rZ)$", "Serial division: a remainder cell: a leading zero (ksrU), a digit d (ksrS), or the cell of a zero remainder (ksrZ).", "rod"),
    ("ksEnd...", r"^ksEnd(Z|N|R|RZ|RN)?$", "Serial division: the right end of the register; KS_FIN learns whether the remainder is 0 (Z) or not (N); R: ss02.", "frame"),
    ("ksP / ksM / ksR / ksMx", r"^ks(P|M|R|Mx)$", "Serial division: the place where the point (ksP), the cut marker (ksM) or the r of the remainder form (ksR) will be written; ksMx: the marker of an exact decimal, not shown.", "frame"),
    ("ksf<d> / ksfz", r"^ksf(\d|z)$", "Serial division, 4 to 20 digits: a shown fraction digit d, or a trailing zero of an exact decimal (not shown).", "rod"),
    ("kspb / kspr", r"^ksp(b|r)$", "Serial division: a hidden point or remainder-form glyph made by KS_SHOW.", "result-hidden"),
    ("kshd<w>_<j>_<t>", r"^kshd\d_\d_\d$", "Serial division, 2 to 3 digits: the snapshot of the remainder after fraction place j (digit t of it), for the repeat and end tests.", "grid"),
    ("gbf<n>", r"^gbf\d+$", "Layout filler: an empty glyph that only keeps the other glyph IDs in their own blocks, so HarfBuzz can skip lookups that cannot match (v4.0).", "frame"),
    ("eqX", r"^eqX$", "Multiplication: the '=' that starts the product rods.", "frame"),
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
    ("kdT<d> / kdF<d> / kdV<d>", r"^kd(T\d|F\d|Fz|V\d|Vz)$", "Division: divisor digit d, tagged by TAG (kdT), confirmed as the first digit (kdF; kdFz for a leading 0) or confirmed (kdV; kdVz for a 0 with only zeros to its left).", "typed"),
    ("kdc<d>_<e>", r"^kdc\d_\d$", "Serial division, 2 to 3 digits: a remainder cell after the KDIV_EQ passes: digit d, and e = 1 while it equals the earlier remainder under test.", "grid"),
    ("kdSb", r"^kdSb$", "Serial division, 2 to 3 digits: a phase's summary cell before KS_EQ0 has compared anything.", "grid"),
    ("kdS<state>", r"^kdS(\d|n|z)$", "Serial division, 2 to 3 digits: a phase's summary cell: which earlier remainder this one equals (digit p: the one p phases back), z for 0, n for none.", "grid"),
    ("kdD<state>", r"^kdD(pre|post|evZ|ev\d)$", "Serial division, 2 to 3 digits: a phase's decision cell: no event yet (pre), the decimal ends here (evZ), a repetend of p digits starts (ev<p>), or an earlier phase decided (post).", "grid"),
    ("kdfd<d><status>", r"^kdfd\d[HPBC]$", "Serial division, 2 to 3 digits: fraction digit d of a phase with its status: H hidden (after the end), P plain, B barred (repetend), C cut (the 8 digits do not end it: … follows).", "grid"),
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
    (re.compile(r"^mBo(\d)$"), lambda m: {"role": "open B digit", "b_digit": int(m[1])}),
    (re.compile(r"^mBd(\d)$"), lambda m: {"role": "used B digit", "b_digit": int(m[1])}),
    (re.compile(r"^mM(\d)_(\d)$"), lambda m: {"role": "loaded cell", "a_digit": int(m[1]), "running": int(m[2])}),
    (re.compile(r"^m([PL])(\d)_(\d)_(\d)$"), lambda m: {"role": "cell with multiplier", "top": m[1] == "L", "b_digit": int(m[2]), "a_digit": int(m[3]), "running": int(m[4])}),
    (re.compile(r"^mC(\d)_(\d)_(\d)$"), lambda m: {"role": "added cell", "carry_out": int(m[1]), "a_digit": int(m[2]), "digit": int(m[3])}),
    (re.compile(r"^mK(\d)_(\d)$"), lambda m: {"role": "final top cell", "carry_out": int(m[1]), "digit": int(m[2])}),
    (re.compile(r"^mF(\d)$"), lambda m: {"role": "retired cell", "digit": int(m[1])}),
]
GRID_STAGES = ["PAD", "MUL_LOAD_A", "MUL_B_OPEN", "MUL_XB_0", "MUL_ACC_0", "MUL_REG_READ", "ZEROS", "REVEAL"]


REGISTER_CELLS = 41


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
    """Return the register section for 12*34=: after each lookup, the decoded cells (cell c is the glyph c + 2 from the end)."""
    try:
        paths = truncated_paths(FONT, "regular")
        text = "12*34="
        out = {"input": text, "stages": {}}
        for stage in GRID_STAGES:
            count = LOOKUPS.index(stage) + 1
            names = Shaper(paths[count]).shape(text)[0]
            cells = [{"cell": cell, "index": len(names) - 2 - cell, "name": names[len(names) - 2 - cell],
                      "fields": decode_name(names[len(names) - 2 - cell])} for cell in range(REGISTER_CELLS)]
            out["stages"][stage] = {"after_lookup": stage, "k": count, "glyph_count": len(names), "cells": cells}
        return out
    except Exception as error:
        raise RuntimeError(f"build_grid failed: {error}") from error


if __name__ == "__main__":
    gallery, gallery_v1 = build_gallery()
    print(len(gallery))
    grid = build_grid()
    for stage, entry in grid["stages"].items():
        print(stage, entry["glyph_count"], [cell["name"] for cell in entry["cells"][:4]])
