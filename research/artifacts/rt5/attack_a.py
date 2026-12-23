"""RT5 red team A (final round 2): misreads in the v2 syntax (decimals, signed first operand, chains).

Reproduces every finding of research/RT5-A-syntax.md. Each input line is shaped with the Regular
and the Strict font (uharfbuzz, in-process) and decoded with testlib.decode_glyphs; the Oracle's
rendering is printed next to it. Results are wrapped in \u27e6 \u27e7 (underlined on screen).

Usage (from the repository root):
    python3 research/artifacts/rt5/attack_a.py                # uharfbuzz, compare with the record
    python3 research/artifacts/rt5/attack_a.py --record       # rewrite attack_a-observed.json
    python3 research/artifacts/rt5/attack_a.py --hb-versions  # also the six HarfBuzz builds (2.6.4-15.2.0)
    python3 research/artifacts/rt5/attack_a.py --fuzz 20000   # font vs Oracle on random signed/decimal chains
"""

import argparse
import json
import os
import random
import sys
import tempfile
from decimal import Decimal, getcontext

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
GLYPHCALC_DIR = os.path.join(REPO_DIR, "glyphcalc")
TESTS_DIR = os.path.join(GLYPHCALC_DIR, "tests")
sys.path.insert(0, TESTS_DIR)
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "src"))
sys.path.insert(0, os.path.join(TESTS_DIR, "hb_versions"))

import constants  # noqa: E402
import testlib  # noqa: E402

STYLE_REGULAR = "Regular"
STYLE_STRICT = "Strict"
STYLES = (STYLE_REGULAR, STYLE_STRICT)
BOUNDARY_OF_STYLE = {STYLE_REGULAR: constants.BOUNDARY_LOOSE, STYLE_STRICT: constants.BOUNDARY_STRICT}
FONT_FILE_PATTERN = os.path.join(GLYPHCALC_DIR, "fonts", "GlyphCalc-{style}.ttf")
DISPLAY_FILE_PATTERN = os.path.join(GLYPHCALC_DIR, "build", "GlyphCalc-{style}.display.json")
OBSERVED_PATH = os.path.join(ARTIFACT_DIR, "attack_a-observed.json")
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
# The patched HarfBuzz drivers are built in the main checkout; a worktree has none.
HB_BIN_CANDIDATES = (
    os.path.join(TESTS_DIR, "hb_versions", "build", "bin"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(REPO_DIR))), "glyphcalc", "tests",
                 "hb_versions", "build", "bin"),
)
ABORTED_TEXT = "<ABORT>"
KEY_DECODED = "decoded"
KEY_ORACLE = "oracle"
STATUS_REPRODUCED = "REPRODUCED"
STATUS_CHANGED = "CHANGED"
STATUS_NEW = "NEW"
LEADING_SPACE = " "
ENCODING = "utf-8"
FUZZ_SEED = 5
DECIMAL_PRECISION = 400
CHAR_HYPHEN = "-"
CHAR_MINUS = "\u2212"
CHAR_PLUS = "+"

# (finding id, classification, input line). Python escapes are the ones the report quotes.
FINDINGS = (
    # R5-A1: a space run after an operand-ending glyph that is not a digit, then a glued sign.
    ("R5-A1", "ORACLE-GAP (new with the signed first operand)", (
        " (2+3) -3+5=", "(2+3) -3+5=", " (2+3) \u22123+5=", " a+b -3+5=", " f(x) -3+5=", " 3! -3+5=",
        " |-5| -3+5=", " [2] -1+1=", " x -1.5+0.5=", " y -3+5=", " n -1+1=", " 50% -0.5+1=", " \u00bd -1+1=",
        " \u03c0 -3+5=", " 5) -3+5=",
        # controls: already blocked (digit, operator, x after digit, superscript, degree before the spaces)
        " 5 -3+5=", " 2+3 -3+5=", " 2x -3+5=", " x\u00b2 -3+5=", " 5\u00b0 -3+5=", "(2+3)-3+5=",
        # control: a word label still computes (intended)
        " Balance -3+5=",
    )),
    # R5-A2: a character the font does not cover, directly before the sign (Regular).
    ("R5-A2", "ORACLE-GAP (new with the signed first operand), Regular", (
        "\u03c0-3+5=", "\u03c0-0.14+1=", "\u03b1\u22123+5=", "\u00bd-1+1=", "\u221e-1+1=", "\u216b-3+5=",
        "\u0445-3+5=", "\uff09-3+5=", "\u201d-3+5=",
        # control: before v2 the same class showed the bare tail (known A9-type residual)
        "\u03c03+5=",
    )),
    # R5-A3: decimal points and digit separators the font does not cover.
    ("R5-A3", "ORACLE-GAP (RT4-A4 residual; the decimal syntax makes it read as a decimal)", (
        " 1+1=\uff0e5", " 1+1=\uff0e\uff15", " 1+1= \uff0e5", " 1+1=\u20245", " 1+1=\ufe525", "1+1=\u066b5",
        "1\uff0e5+2=", " 3\uff0e14+1=", "1\uff0c000+1=", " 12\uff0c345+1=", "1\u3001000+1=", "1\u066b5+2=",
        "1\u066c000+1=", "-1\u066b5+2=", "1\u20245+2=", "1\ufe525+2=",
        # controls: covered look-alikes are guarded
        " 1+1=\u00b75", " 1+1=,5", "1\u00b75+2=", "1,000+1=",
    )),
    # R5-A4: '=' + a visible glyph + a sign or point + digit (same root as the known `2+2=$-3+5=`).
    ("R5-A4", "ORACLE-GAP (variant of the known $- case)", (
        " 7-9=(-2)", " 7-9=(\u22122)", " 5-8=[-3]", " 2+2=\u20ac-3+5=", " 7-9=\u2013.5", " 7-9=\uff0d.5",
        " 3-5=\u2796 2", " 3-5= \u27962",
        # controls
        " 7-9=(2)", " 2+2=$-3+5=",
    )),
    # R5-A5: '=' after spaces after a digit (A8 residual in Strict) and the spaced run-on chain (both).
    ("R5-A5", "INCONSISTENT (Strict) / ORACLE-GAP (both)", (
        " 1+1 =2+3=", " 2+2 =5+1=", " 2+2 =-3+5=", " 2*3 =6+1=", " 2+2 = 5+1=", " 2 + 2 = 5+1=", " 2+2 = -3+5=",
        # controls
        " 2+2=5+1=", " 1+1= 2+2=",
    )),
    # R5-A6: hyphen guard is ASCII-only; mixed dash dates compute (argued NOT-A-BUG).
    ("R5-A6", "NOT-A-BUG (argued)", (
        "2024\u221212\u221223=", "2024-12\u221223=", "10\u22122-3=", "10-2\u22123=", " 2024-12\u221223=",
        "2024-12-23=", "10-2-3=", "2024\u201312\u201323=",
    )),
    # R5-A7: cosmetic: the guard is released by a taggable but invalid chain, spaced signs after '='.
    ("R5-A7", "COSMETIC", (
        " 3-5= -2-2-2=", " 3-5= -7-2-2=", " 1+1= - 2", " 3-5= \u2212 2", " 1+1=-\u00a05",
    )),
    # Checked and fine: decimals, signs, chains, written answers, widths.
    ("OK", "NOT-A-BUG (checked)", (
        "1.50+2.5=", "0.5-0.5=", "-3+5=", "\u22123+5=", "12-4+7=", "1+1= -3+5=", "v1.2+3=", "1.2.3+1=",
        "10.0.0.1+1=", "192.168.1.1-5=", "1,234.5+1=", "1 234.5+1=", "1\u00a0234.5+1=", "1\u202f234.5+1=",
        "1\u2009234.5+1=", "1'234.5+1=", "1\u2019234.5+1=", "1.234,5+1=", "2,5+1,5=", "12:30+1=", "$1.50+2.25=",
        "1.5\u20ac+2=", "\u20ac1.50+2=", "50%+10=", "1.5e3+1=", "1e-3+1=", "1.+2=", "1+.5=", ".5+1=", "-.5+1=",
        "\u2212.5+1=", "\u2013" + "5+3=", "1+-2=", "1--2=", "1-\u22122=", "1+\u22122=", " 1+2+3+4+5=", " 1+2+3+4=",
        " -1+2+3+4=", " -1+2+3+4+5=", "2+3\u00d74=", "2\u00d73+4=", "2+3*4=", "12\u00f74+1=", " -0+0=", " -0.0+0=",
        " -0.5+0.5=", " 0.1+0.2=", " -1.5-1.5=", " 1-1.25=", " 0.00000001+0=", " 0.000000001+0=", " 1.123456789+1=",
        " 1.5+1=2.5", " -3+5=2", " 1+1= -2", " 1+1=\u22122", " 1.5+1= 2.50", " 1+1=-.5", " 1.5+1=.5", " 1+1= .5",
        " 1 + -3+5=", " 5 * -3+5=", " 5 \u00d7 \u22123+5=", " 2+2=-3+5=", " =-3+5=", " x=-1.5+1=",
        " 0.333\u202f333+1=", " 1.5\u202f0+1=", " 12.30+1=", " 1. 5+2=", " \u03c0\u22483.14+1=", "1\u20623+4=",
        " " + "9" * 160 + "." + "9" * 8 + "+" + "9" * 160 + "." + "9" * 8 + "=",
        " " + "9" * 161 + "+1=", " 1+" + "9" * 161 + "=", " 1.99999999+2+3+4=",
        " -" + "9" * 160 + ".99999999-" + "9" * 160 + ".99999999+" + "9" * 160 + ".99999999\u2212" + "9" * 160 + ".99999999=",
        " 1+1= 2+2= -3+5= 1.5+1= 10-2-3= 2024-12-23= 1+2+3+4= -0.5+0.25=",
    )),
)


def load_fonts():
    """Return {style: (HarfBuzzShaper, display map, Oracle)} for Regular and Strict."""
    try:
        fonts = {}
        for style in STYLES:
            widths, display_map = testlib.load_display_map(DISPLAY_FILE_PATTERN.format(style=style))
            shaper = testlib.HarfBuzzShaper(FONT_FILE_PATTERN.format(style=style))
            fonts[style] = (shaper, display_map, testlib.Oracle(widths, BOUNDARY_OF_STYLE[style]))
        return fonts
    except Exception as error:
        raise RuntimeError(f"load_fonts failed: {error}") from error


def all_lines():
    """Return [(finding id, classification, line)] over every finding."""
    try:
        return [(finding_id, classification, line)
                for finding_id, classification, lines in FINDINGS for line in lines]
    except Exception as error:
        raise RuntimeError(f"all_lines failed: {error}") from error


def observe(fonts):
    """Shape every line in both fonts; return {line: {style: {decoded, oracle}}}.

    Args:
        fonts: from load_fonts.
    """
    try:
        observed = {}
        for _finding_id, _classification, line in all_lines():
            entry = {}
            for style, (shaper, display_map, oracle) in fonts.items():
                names, clusters, succeeded = shaper.shape_full(line)
                decoded = testlib.decode_glyphs(names, clusters, line, display_map, mark_results=True)
                entry[style] = {KEY_DECODED: decoded if succeeded else ABORTED_TEXT,
                                KEY_ORACLE: oracle.render(line, mark_results=True)}
            observed[line] = entry
        return observed
    except Exception as error:
        raise RuntimeError(f"observe failed: {error}") from error


def print_table(observed, recorded):
    """Print each line with what both fonts show, the Oracle's verdict and the reproduction status.

    Args:
        observed: from observe.
        recorded: the stored record (dict) or None.
    """
    try:
        counts = {STATUS_REPRODUCED: 0, STATUS_CHANGED: 0, STATUS_NEW: 0}
        current_finding = None
        for finding_id, classification, line in all_lines():
            if finding_id != current_finding:
                print(f"\n== {finding_id}: {classification}")
                current_finding = finding_id
            entry = observed[line]
            status = STATUS_NEW if recorded is None or line not in recorded else (
                STATUS_REPRODUCED if recorded[line] == entry else STATUS_CHANGED)
            counts[status] += 1
            cells = []
            for style in STYLES:
                decoded = entry[style][KEY_DECODED]
                agrees = "=oracle" if decoded == entry[style][KEY_ORACLE] else f"!=oracle {entry[style][KEY_ORACLE]!r}"
                cells.append(f"{style}: {decoded!r} ({agrees})")
            shown = line if len(line) < 70 else line[:67] + "..."
            print(f"  [{status}] {shown!r}\n      " + "\n      ".join(cells))
        print(f"\n{counts}")
        return counts
    except Exception as error:
        raise RuntimeError(f"print_table failed: {error}") from error


def find_hb_bin():
    """Return the directory that holds the patched HarfBuzz drivers, or None."""
    try:
        for candidate in HB_BIN_CANDIDATES:
            if os.path.isdir(candidate):
                return candidate
        return None
    except Exception as error:
        raise RuntimeError(f"find_hb_bin failed: {error}") from error


def run_hb_versions(fonts, observed):
    """Shape every line with the six HarfBuzz builds and report lines that differ from uharfbuzz.

    Args:
        fonts: from load_fonts.
        observed: from observe (the uharfbuzz baseline).
    """
    try:
        bin_dir = find_hb_bin()
        if bin_dir is None:
            print("no HarfBuzz driver directory found; skipped")
            return None
        import hb_constants
        hb_constants.BIN_DIR = bin_dir
        import test_hb_versions
        lines = [line for _finding_id, _classification, line in all_lines()]
        disagreements = 0
        with tempfile.TemporaryDirectory() as scratch_dir:
            for style, (_shaper, display_map, _oracle) in fonts.items():
                font_path = FONT_FILE_PATTERN.format(style=style)
                for version in HB_VERSIONS:
                    _reported, shaped, _stderr = test_hb_versions.run_driver(version, font_path, lines, scratch_dir)
                    for line, (succeeded, names, clusters) in zip(lines, shaped):
                        decoded = testlib.decode_glyphs(names, clusters, line, display_map, mark_results=True)
                        decoded = decoded if succeeded else ABORTED_TEXT
                        if decoded != observed[line][style][KEY_DECODED]:
                            disagreements += 1
                            print(f"  {style} {version}: {line[:60]!r} shows {decoded[:80]!r}")
        print(f"HarfBuzz versions {', '.join(HB_VERSIONS)}: {disagreements} disagreement(s) on {len(lines)} lines x 2 fonts")
        return disagreements
    except Exception as error:
        raise RuntimeError(f"run_hb_versions failed: {error}") from error


def random_number(random_source):
    """Return a random operand text: 1-30 integer digits and 0, 1, 3 or 8 fraction digits.

    Args:
        random_source: random.Random.
    """
    try:
        integer = "".join(random_source.choice(constants.DIGIT_CHARS) for _ in range(random_source.randint(1, 30)))
        fraction_length = random_source.choice((0, 0, 1, 3, 8))
        fraction = "".join(random_source.choice(constants.DIGIT_CHARS) for _ in range(fraction_length))
        return integer + (constants.CHAR_PERIOD + fraction if fraction else "")
    except Exception as error:
        raise RuntimeError(f"random_number failed: {error}") from error


def run_fuzz(fonts, count):
    """Check signed decimal chains of 2-4 operands against Python's Decimal (independent of the Oracle).

    Args:
        fonts: from load_fonts.
        count: number of random chains.
    """
    try:
        getcontext().prec = DECIMAL_PRECISION
        random_source = random.Random(FUZZ_SEED)
        wrong = checked = 0
        for _ in range(count):
            operands = [random_number(random_source) for _ in range(random_source.randint(2, 4))]
            operators = [random_source.choice((CHAR_PLUS, CHAR_HYPHEN, CHAR_MINUS)) for _ in operands[1:]]
            if any(left == right == CHAR_HYPHEN for left, right in zip(operators, operators[1:])):
                continue
            sign = random_source.choice(("", CHAR_HYPHEN, CHAR_MINUS))
            line = LEADING_SPACE + sign + operands[0] + "".join(
                operator + operand for operator, operand in zip(operators, operands[1:])) + constants.CHAR_EQUAL
            total = Decimal(operands[0]) * (-1 if sign else 1)
            for operator, operand in zip(operators, operands[1:]):
                total += Decimal(operand) if operator == CHAR_PLUS else -Decimal(operand)
            scale = max(len(operand.partition(constants.CHAR_PERIOD)[2]) for operand in operands)
            wanted = f"{total:.{scale}f}"
            if Decimal(wanted) == 0:
                wanted = wanted.lstrip(CHAR_HYPHEN)
            for style, (shaper, display_map, _oracle) in fonts.items():
                names, clusters, _succeeded = shaper.shape_full(line)
                shown = testlib.decode_glyphs(names, clusters, line, display_map)[len(line):]
                checked += 1
                if shown != wanted:
                    wrong += 1
                    print(f"  WRONG {style}: {line!r} shows {shown!r}, exact {wanted!r}")
        print(f"fuzz: {checked} shapings, {wrong} wrong (exact Decimal reference)")
        return wrong
    except Exception as error:
        raise RuntimeError(f"run_fuzz failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list or None.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--record", action="store_true", help="rewrite attack_a-observed.json")
        parser.add_argument("--hb-versions", action="store_true", help="also shape with HarfBuzz 2.6.4-15.2.0")
        parser.add_argument("--fuzz", type=int, default=0, help="random signed decimal chains vs Decimal")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run the reproduction.

    Args:
        argv: argument list or None.
    """
    try:
        arguments = parse_arguments(argv)
        fonts = load_fonts()
        observed = observe(fonts)
        recorded = None
        if os.path.exists(OBSERVED_PATH) and not arguments.record:
            with open(OBSERVED_PATH, encoding=ENCODING) as observed_file:
                recorded = json.load(observed_file)
        counts = print_table(observed, recorded)
        if arguments.record:
            with open(OBSERVED_PATH, "w", encoding=ENCODING) as observed_file:
                json.dump(observed, observed_file, ensure_ascii=True, indent=1, sort_keys=True)
            print(f"recorded {len(observed)} lines to {OBSERVED_PATH}")
        if arguments.hb_versions:
            run_hb_versions(fonts, observed)
        if arguments.fuzz:
            run_fuzz(fonts, arguments.fuzz)
        return 1 if counts[STATUS_CHANGED] else 0
    except Exception as error:
        raise RuntimeError(f"attack_a main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
