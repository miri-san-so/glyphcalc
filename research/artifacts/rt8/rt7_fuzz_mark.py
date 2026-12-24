#!/usr/bin/env python3
"""RT7: uharfbuzz differential of the v3.0 RC fonts (glyphcalc/fonts) against the marked Oracle and against v2.1.

For every corpus line and style (Regular, Strict):
- rc: what the RC font draws, with `=?` marked (rt7lib.MARK_TEXT) and results bracketed;
- expected: Oracle.render(mark_results=True, mark_qmark=True);
- v21: what the v2.1 font draws (it has no `=?`).
A line is a FAIL when rc != expected. Each failure is classed FALSE_MARK (rc marks an '=' the Oracle does not),
MISSED_MARK (the Oracle marks, rc does not), or VALUE (the results differ). Lines where rc and v21 differ once the
marks are removed are counted as NEW. Lines of the prose / template / emoji groups on which rc shows a result
or a mark are kept (up to a cap) for reading by hand: the Oracle is the spec, but the criterion is the reader.

Usage: python3 research/artifacts/rt7/fuzz_mark.py [--count N] [--seed S] [--jobs 3] [--groups a,b] [--out NAME]
"""

import argparse
import re
import concurrent.futures
import json
import os
import random
import sys
import time
import unicodedata

import rt7lib
from rt7lib import constants

SPACE, NBSP, ZWSP, SHY, ZWJ, ZWNJ, WJ = " ", "\u00a0", "\u200b", "\u00ad", "\u200d", "\u200c", "\u2060"
VS15, VS16, KEYCAP = "\ufe0e", "\ufe0f", "\u20e3"
MINUS = "\u2212"
TIMES, DIVIDE = "\u00d7", "\u00f7"
ADDITIVE = ("+", "-", MINUS)
LENGTHS = (1, 2, 19, 20, 21, 22, 40, 140, 141, 159, 160, 161, 162)
FORMS = ("random", "nines", "power", "leading", "zeros", "ones")
EMOJI = ("\U0001F600", "\U0001F44D\U0001F3FD", "\U0001F468\u200d\U0001F469\u200d\U0001F467", "\U0001F1FA\U0001F1F8",
         "\u2764\ufe0f", "\u2764\ufe0e", "\U0001F522", "\u2795", "\u2796", "\u2797", "\u2716\ufe0f", "\U0001F7F0",
         "1\ufe0f\u20e3", "#\ufe0f\u20e3", "*\ufe0f\u20e3", "0\u20e3", "9\ufe0f", "\U0001F51F", "\u00a9\ufe0f",
         "\U0001F3F3\ufe0f\u200d\U0001F308", "\u261d\U0001F3FB", "\U0001F9D1\u200d\U0001F4BB")
WORDS = ("x", "a", "b", "A1", "B2", "SUM", "if", "Total:", "Balance", "v", "id", "key", "page", "ok", "e", "Nf3",
         "Q", "R", "abcdefghij", "price", "is", "and", "then", "\u00e9t\u00e9", "\u5b57", "\u05e1\u05da",
         "\u0627\u0644\u0645", "\u03c0", "\u221e", "\u00bd", "km", "USD", "rev")
PUNCT = ("(", ")", "[", "]", "{", "}", "?", "!", ",", ";", ":", ".", "#", "@", "%", "$", "&", "|", "'", '"', "/",
         "\\", "_", "~", "^", "<", ">", "`", "\u2013", "\u2014", "\u00b7", "\u2026", "\u00a7", "\u2116", "\u2260")
GROUPS = ("tier", "carry", "prose", "template", "emoji", "guard")
HAND_GROUPS = ("prose", "template", "emoji", "guard")
KEPT = 80
MIRRORS = str.maketrans({"(": ")", "[": "]", "{": "}", "<": ">", "\u00ab": "\u00bb"})
HAND_KEPT = 400
CHUNK = 250
WORKER = {}


def digits(random_source, length, form):
    """Return a digit string of a given length and form.

    Args:
        random_source: random.Random.
        length: number of digits.
        form: one of FORMS.
    """
    try:
        if form == "nines":
            return "9" * length
        if form == "power":
            return "1" + "0" * (length - 1)
        if form == "zeros":
            return "0" * length
        if form == "ones":
            return "1" * length
        if form == "leading":
            tail = random_source.randint(1, min(length, 3))
            return "0" * (length - tail) + "".join(random_source.choice("123456789") for _index in range(tail))
        first = random_source.choice("123456789") if length > 1 else random_source.choice("0123456789")
        return first + "".join(random_source.choice("0123456789") for _index in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"digits failed: {error}") from error


def operand(random_source, length, form, fraction):
    """Return one operand: integer part of a given length and form, optional fraction of `fraction` digits.

    Args:
        random_source: random.Random.
        length: integer digits.
        form: one of FORMS.
        fraction: fraction digits (0 = none).
    """
    try:
        text = digits(random_source, length, form)
        if fraction:
            text += "." + "".join(random_source.choice("0123456789") for _index in range(fraction))
        return text
    except Exception as error:
        raise RuntimeError(f"operand failed: {error}") from error


def tier_line(random_source, prefix):
    """Return one random chain around the tier boundary (W1 = 20) and the limit (W = 160).

    Args:
        random_source: random.Random.
        prefix: style start marker.
    """
    try:
        count = random_source.choice((2, 2, 2, 3, 4))
        fraction_choices = (0, 0, 0, 1, 8, 8, 9)
        operands = [operand(random_source, random_source.choice(LENGTHS), random_source.choice(FORMS),
                            random_source.choice(fraction_choices)) for _index in range(count)]
        operators = [random_source.choice(ADDITIVE) for _index in range(count - 1)]
        body = operands[0] + "".join(operator + value for operator, value in zip(operators, operands[1:])) + "="
        if random_source.random() < 0.3:
            body = random_source.choice(("-", MINUS)) + body
            prefix = prefix or SPACE
        suffix = random_source.choice(("", "", "", " ok", " 5", "5", " ", "=", " 1+1=", "?", ".", ")"))
        lead = random_source.choice(("", "", "", "Total: ", "x", "a ", "(", "1 ", "\u5b57 "))
        return lead + prefix + body + suffix
    except Exception as error:
        raise RuntimeError(f"tier_line failed: {error}") from error


def carry_lines(random_source, prefix, count):
    """Return fixed and random lines whose carry or borrow crosses column 21 or column 161.

    Args:
        random_source: random.Random.
        prefix: style start marker.
        count: random lines.
    """
    try:
        signed = prefix or SPACE
        nines20, nines160 = "9" * 20, "9" * 160
        fixed = [f"{nines20}+1=", f"1+{nines20}=", f"0.00000001+{nines20}=", f"{nines20}.99999999+0.00000001=",
                 f"1{'0' * 20}-1=", f"1-1{'0' * 20}=", f"{nines20}+{nines20}+{nines20}+{nines20}=",
                 f"{nines160}+1=", f"{nines160}.99999999+0.00000001=", f"1{'0' * 159}-1=", f"1-1{'0' * 159}=",
                 f"{nines160}+{nines160}+{nines160}+{nines160}=", f"0{nines20}+1=", f"0{nines160}+1=",
                 f"{'0' * 141}{nines20}+1=", f"{'0' * 140}{nines20}+1=", f"{'0' * 21}1+1=", f"{'0' * 20}1+1=",
                 f"{'0' * 161}+0=", f"{'0' * 160}+0=", f"{'0' * 160}1+1=", f"1+{'0' * 160}1=",
                 f"{nines20}{MINUS}{nines20}=", f"{nines20}-{nines20}.00000001=", f"1{'0' * 20}.5-0.50000001=",
                 f"{nines20}+1-1=", f"1+{nines20}-{nines20}{MINUS}1=", f"{nines160}-{nines160}+{nines160}=",
                 f"12345678901234567890+87654321098765432110=", f"5{'0' * 19}+5{'0' * 19}=",
                 f"1{'0' * 19}-1=", f"1{'0' * 21}-1=", f"1{'0' * 21}-1{'0' * 20}=", f"1{'0' * 160}-1="]
        lines = [prefix + text for text in fixed]
        lines += [signed + "-" + text for text in fixed[:12]] + [signed + MINUS + text for text in fixed[12:24]]
        for _index in range(count):
            scale = random_source.choice((19, 20, 21, 159, 160))
            total = 10 ** scale + random_source.randint(-50, 50)
            parts = random_source.choice((2, 3, 4))
            if random_source.random() < 0.5:
                cuts = sorted(random_source.randint(0, total) for _index in range(parts - 1))
                values = [right - left for left, right in zip([0] + cuts, cuts + [total])]
                body = "+".join(str(value) for value in values)
            else:
                small = random_source.randint(1, 10 ** random_source.choice((1, 5, 19, 20)))
                body = f"{total}{random_source.choice(('-', MINUS))}{small}"
                if random_source.random() < 0.3:
                    body = f"{small}{random_source.choice(('-', MINUS))}{total}"
            if random_source.random() < 0.3:
                fraction = random_source.randint(1, 8)
                body = body.replace("+", f".{'9' * fraction}+", 1) if "+" in body else body + f".{'1' * fraction}"
            lines.append(prefix + body + "=")
        return lines
    except Exception as error:
        raise RuntimeError(f"carry_lines failed: {error}") from error


def prose_token(random_source):
    """Return one random token of the prose alphabet.

    Args:
        random_source: random.Random.
    """
    try:
        roll = random_source.random()
        if roll < 0.25:
            return digits(random_source, random_source.choice((1, 1, 2, 3, 4, 20, 21, 161)), "random")
        if roll < 0.40:
            return random_source.choice(("=", "=", "==", "+=", "=?", "=+", "-=", "=-", "=="))
        if roll < 0.52:
            return random_source.choice(ADDITIVE + ("*", TIMES, "/", DIVIDE, "+", "+"))
        if roll < 0.64:
            return random_source.choice((SPACE, SPACE, SPACE, NBSP, ZWSP, SHY, WJ, "\t", "\u202f"))
        if roll < 0.78:
            return random_source.choice(WORDS)
        if roll < 0.92:
            return random_source.choice(PUNCT)
        if roll < 0.97:
            return random_source.choice(EMOJI)
        return random_source.choice((VS15, VS16, KEYCAP, ZWJ, ZWNJ, "\u0301", "\u034f", "."))
    except Exception as error:
        raise RuntimeError(f"prose_token failed: {error}") from error


def prose_line(random_source, prefix):
    """Return a random prose-like line with '=' near digits and operators.

    Args:
        random_source: random.Random.
        prefix: style start marker (sometimes used).
    """
    try:
        tokens = [prose_token(random_source) for _index in range(random_source.randint(2, 12))]
        if random_source.random() < 0.6:
            position = random_source.randint(0, len(tokens))
            tokens.insert(position, random_source.choice((
                "1+1=", "2+2=", "12-4=", "1.5+2=", "3" + MINUS + "5=", "9" * 21 + "+1=", "1" * 161 + "+1=",
                "5" + TIMES + "3" * 21 + "=", "17/5=", "1+2+3+4+5=", "10-2-3=")))
        line = "".join(tokens)
        if random_source.random() < 0.3:
            line = prefix + line
        if line and unicodedata.category(line[0]).startswith("M"):
            line = "a" + line
        return line
    except Exception as error:
        raise RuntimeError(f"prose_line failed: {error}") from error


def number(random_source):
    """Return a short or long random number for the templates.

    Args:
        random_source: random.Random.
    """
    try:
        return digits(random_source, random_source.choice((1, 1, 2, 3, 20, 21, 160, 161)), "random")
    except Exception as error:
        raise RuntimeError(f"number failed: {error}") from error


def template_line(random_source, prefix):
    """Return a line from a structured prose template (spreadsheet, URL, key=value, table, chess, version, code).

    Args:
        random_source: random.Random.
        prefix: style start marker.
    """
    try:
        first, second, third = number(random_source), number(random_source), number(random_source)
        operator = random_source.choice(ADDITIVE + ("*", TIMES, "/"))
        templates = (
            f"=A{first}+B{second}", f"=A1+{first}", f"={first}+{second}", f"={first}+{second}=",
            f"=SUM({first}+{second})", f"=SUM({first}+{second})=", f"=({first}+{second})", f"={first}{operator}{second}*",
            f"https://x.org/p?a={first}+{second}", f"https://x.org/p?a={first}+{second}=", f"?q={first}{operator}{second}=&r=1",
            f"/calc?{first}+{second}=", f"#{first}+{second}=", f"key={first}, val={second}+{third}=",
            f"a={first};b={second}+{third}=", f"x={first}+{second}=", f"k: {first}+{second}= v", f"| {first}+{second}= | {third} |",
            f"|{first}+{second}=|{third}|", f"| {first} | {second}+{third}= |", f"{first}. e4 e5 {second}. Nf3+ Nc6=",
            f"e8=Q+ {first}+{second}=", f"v{first}.{second}+{third}=", f"{first}.{second}.{third}+1=", f"v{first}+{second}=",
            f"if ({first}+{second}=={third})", f"if (a+{first}=={second})", f"{first}+{second}=={third}",
            f"{first}+{second}={third}?", f"{first}+{second}= {third}?", f"i+={first}+{second}=", f"{first}+={second}",
            f"={operator}{first}=", f"{first}{operator}={second}", f"x={first}{operator}{second}=", f"f({first})={second}+{third}=",
            f"{first}\ufe0f\u20e3={second}", f"{first}\u20e3+{second}=", f"{first}+{second}\ufe0f\u20e3=", f"#\ufe0f\u20e3{first}+{second}=",
            f"{first}+{second}=\u2753", f"{first}+{second}=?{third}", f"{first}-{second}-{third}=", f"{first}/{second}/{third}=",
            f"{first}:{second}+{third}=", f"{first}'{second}+{third}=", f"ISBN {first}-{second}=", f"tel {first}-{second}-{third}=",
            f"{first}e{second}+{third}=", f"0x{first}+{second}=", f"{first}%+{second}=", f"${first}+{second}=",
            f"{first}+{second}=${third}", f"{first}+{second}= -{third}", f"{first}+{second}= {third}+{first}=",
            f"{first}={second}+{third}=", f"{first} = {second}+{third}=", f"{first}{operator}{second}= {third}",
            f"{first}{operator}{second}=\u00a0{third}", f"{first}{operator}{second}=\u00a0\u00a0{third}+1=",
        )
        line = random_source.choice(templates)
        if random_source.random() < 0.3:
            line = prefix + line
        return line
    except Exception as error:
        raise RuntimeError(f"template_line failed: {error}") from error


def emoji_line(random_source, prefix):
    """Return an expression with an emoji, keycap, VS or ZWJ sequence inserted next to or inside an operand.

    Args:
        random_source: random.Random.
        prefix: style start marker.
    """
    try:
        count = random_source.choice((2, 2, 3))
        operands = [operand(random_source, random_source.choice((1, 2, 3, 19, 20, 21, 22, 160, 161)), "random", 0)
                    for _index in range(count)]
        operators = [random_source.choice(ADDITIVE) for _index in range(count - 1)]
        if count == 2 and random_source.random() < 0.3:
            operators = [random_source.choice(("*", TIMES, "/", DIVIDE))]
            operands = [operands[0][:random_source.choice((1, 3, 20, 21))] or "7", operands[1][:random_source.choice((1, 1, 21))] or "3"]
        body = operands[0] + "".join(operator + value for operator, value in zip(operators, operands[1:])) + "="
        piece = random_source.choice(EMOJI + (VS15, VS16, KEYCAP, ZWJ, "\U0001F3FD", "\ufe0f\u20e3"))
        position = random_source.randint(0, len(body))
        line = body[:position] + piece + body[position:]
        suffix = random_source.choice(("", "", " ", " 5", piece, "=", " ok"))
        lead = random_source.choice(("", "", " ", piece, "x "))
        return lead + prefix + line + suffix
    except Exception as error:
        raise RuntimeError(f"emoji_line failed: {error}") from error


def guard_line(random_source, prefix):
    """Return a line built on a D54 guard (written answer, prose equality, sign context, hyphen guard, look-alike).

    Args:
        random_source: random.Random.
        prefix: style start marker.
    """
    try:
        first, second, third = number(random_source), number(random_source), number(random_source)
        space = random_source.choice((SPACE, SPACE, NBSP, "\u202f", SPACE * 3, "\t"))
        templates = (
            f"{first}+{second}={third}", f"{first}+{second}={space}{third}", f"{first}+{second}={space}{third}+{third}",
            f"{first}+{second}={space}1{space}000+1=", f"{first}+{second}=({third})", f"{first}-{second}=(-{third})",
            f"{first}+{second}=[-{third}]", f"{first}+{second}=$-{third}+5=", f"{first}-{second}=\u2013.{third}",
            f"{first}+{second}=.{third}", f"{first}+{second}=${third}", f"{first}+{second}={space}\u2013{third}",
            f"{first}+{second}={space}-{third}+5=", f"{first}{space}={space}{second}+{third}=", f"{first}{space}= {second}+{third}=",
            f"({first}+{second}){space}-{third}+5=", f"a{space}-{third}+5=", f"{first}{space}-{third}+5=", f"x!{space}-{first}+2=",
            f"Balance{space}-{first}+5=", f"Total:{space}-{first}+3=", f"abcdefghij{space}-{first}+3=", f"abcdefgh{space}-{first}+3=",
            f"{first}-{second}-{third}=", f"{first}-{second}{MINUS}{third}=", f"{first}{space}{second}+{third}=",
            f"{first}\u2260{second}+{third}=", f"{first}+{second}\u2260{third}", f"{first}+{second}=={third}",
            f"{first}+{second}={space}={third}", f"{first}+{second}=-x", f"{first}+{second}=-", f"{first}+{second}=)",
            f"{first}+{second}=?", f"{first}+{second}= ____", f"{first}.{second}.{third}+1=", f"{first},{second}+{third}=",
            f"{first}+{second}={space}{first}+{second}={space}{third}", f"{first}+{second}={space}{space}{third}{space}+1=",
            f"-{first}+{second}=", f"{space}-{first}+{second}={third}", f"{first}+{second}=e{third}",
            f"{first}\u00b7{second}+{third}=", f"\u221a{first}+{second}=", f"\u00b1{first}+{second}=",
            f"{first}\u00b0+{second}=", f"{first}\u2032+{second}=", f"{first}x{second}=", f"{first}X{second}+1=",
        )
        line = random_source.choice(templates)
        if random_source.random() < 0.5:
            line = prefix + line
        return line
    except Exception as error:
        raise RuntimeError(f"guard_line failed: {error}") from error


RESULT_PATTERN = re.compile(re.escape(rt7lib.testlib.RESULT_OPEN) + "(.*?)" + re.escape(rt7lib.testlib.RESULT_CLOSE))


def results_of(text):
    """Return the list of bracketed results of a rendering (what was computed, in order).

    Args:
        text: a rendering with RESULT_OPEN / RESULT_CLOSE.
    """
    try:
        return RESULT_PATTERN.findall(text)
    except Exception as error:
        raise RuntimeError(f"results_of failed: {error}") from error


def fold_mirrors(text):
    """Return a rendering with mirrored bracket pairs folded together (a right-to-left run draws `(` as `)`;
    the decoder reports the mirrored glyph; that is the harness, not the font).

    Args:
        text: a rendering.
    """
    try:
        return text.translate(MIRRORS)
    except Exception as error:
        raise RuntimeError(f"fold_mirrors failed: {error}") from error


def corpus(style, count, seed, groups):
    """Return [(group, line)] of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        count: lines per random group.
        seed: random seed.
        groups: group names to build.
    """
    try:
        random_source = random.Random(f"{seed}-{style}")
        prefix = rt7lib.style_prefix(style)
        lines = []
        builders = {"tier": tier_line, "prose": prose_line, "template": template_line, "emoji": emoji_line,
                    "guard": guard_line}
        for group in groups:
            if group == "carry":
                lines += [(group, text) for text in carry_lines(random_source, prefix, max(count // 4, 1))]
                continue
            seen = set()
            for _index in range(count):
                text = builders[group](random_source, prefix)
                if text not in seen:
                    seen.add(text)
                    lines.append((group, text))
        return lines
    except Exception as error:
        raise RuntimeError(f"corpus({style}) failed: {error}") from error


def judge_task(task):
    """Worker: shape one chunk of lines with the RC and v2.1 fonts; return counts and kept examples.

    Args:
        task: (style, [(group, line)]).
    """
    try:
        style, chunk = task
        if style not in WORKER:
            WORKER[style] = (rt7lib.Font(rt7lib.RELEASE_RC, style), rt7lib.Font(rt7lib.RELEASE_V21, style))
        current, previous = WORKER[style]
        out = {"style": style, "counts": {}, "fails": [], "new": [], "hand": []}
        for group, text in chunk:
            counts = out["counts"].setdefault(group, {"lines": 0, "pass": 0, "FALSE_MARK": 0, "MISSED_MARK": 0,
                                                      "VALUE": 0, "MIRROR": 0, "DECODE": 0, "aborted": 0, "results_differ_v21": 0, "marked": 0,
                                                      "computed": 0})
            seen, aborted = current.shape(text)
            want = current.expected(text)
            old, _old_aborted = previous.shape(text)
            counts["lines"] += 1
            counts["aborted"] += int(aborted)
            counts["marked"] += int(rt7lib.MARK_TEXT in seen)
            counts["computed"] += int(rt7lib.testlib.RESULT_OPEN in seen)
            if seen == want and not aborted:
                counts["pass"] += 1
            elif fold_mirrors(seen) == fold_mirrors(want) and not aborted:
                counts["MIRROR"] += 1
            elif results_of(seen) == results_of(want) and seen.count(rt7lib.MARK_TEXT) == want.count(rt7lib.MARK_TEXT) \
                    and not aborted:
                # Same results and marks; the decoder repeats a cluster's text for a mark or default-ignorable glyph.
                counts["DECODE"] += 1
            else:
                seen_marks, want_marks = seen.count(rt7lib.MARK_TEXT), want.count(rt7lib.MARK_TEXT)
                plain_seen, plain_want = rt7lib.strip_marks(seen), rt7lib.strip_marks(want)
                if plain_seen != plain_want or seen.replace(rt7lib.MARK_TEXT, "") != want.replace(rt7lib.MARK_TEXT, ""):
                    kind = "VALUE"
                elif seen_marks > want_marks:
                    kind = "FALSE_MARK"
                else:
                    kind = "MISSED_MARK"
                counts[kind] += 1
                if len(out["fails"]) < KEPT:
                    out["fails"].append({"group": group, "kind": kind, "input": text, "rc": seen, "expected": want,
                                         "v21": old, "aborted": aborted})
            if results_of(seen) != results_of(old):
                counts["results_differ_v21"] += 1
                if len(out["new"]) < KEPT:
                    out["new"].append({"group": group, "input": text, "rc": seen, "v21": old, "expected": want})
            if group in HAND_GROUPS and (rt7lib.MARK_TEXT in seen) and len(out["hand"]) < HAND_KEPT:
                out["hand"].append({"group": group, "input": text, "rc": seen})
        return out
    except Exception as error:
        raise RuntimeError(f"judge_task failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--count", type=int, default=20000)
        parser.add_argument("--seed", default="rt7")
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--groups", default=",".join(GROUPS))
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--out", default="fuzz_mark")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Build the corpus, judge it in --jobs processes and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        started = time.time()
        tasks = []
        for style in arguments.styles.split(","):
            lines = corpus(style, arguments.count, arguments.seed, arguments.groups.split(","))
            tasks += [(style, lines[start:start + CHUNK]) for start in range(0, len(lines), CHUNK)]
        merged = {"counts": {}, "fails": [], "new": [], "hand": []}
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            for out in pool.map(judge_task, tasks):
                for group, counts in out["counts"].items():
                    target = merged["counts"].setdefault(out["style"], {}).setdefault(group, dict.fromkeys(counts, 0))
                    for key, value in counts.items():
                        target[key] += value
                for key, cap in (("fails", KEPT * 4), ("new", KEPT * 4), ("hand", HAND_KEPT * 2)):
                    room = cap - len(merged[key])
                    merged[key] += [dict(item, style=out["style"]) for item in out[key][:max(room, 0)]]
        merged["seconds"] = round(time.time() - started, 1)
        merged["arguments"] = vars(arguments)
        rt7lib.ensure_dir(rt7lib.RESULTS)
        with open(os.path.join(rt7lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(merged, handle, ensure_ascii=False, indent=1)
        for style, groups in merged["counts"].items():
            for group, counts in groups.items():
                print(style, group, counts)
        print("fails kept", len(merged["fails"]), "new kept", len(merged["new"]), "hand kept", len(merged["hand"]),
              "seconds", merged["seconds"])
        return 0
    except Exception as error:
        print(f"fuzz_mark failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
