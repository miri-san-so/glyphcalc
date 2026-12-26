#!/usr/bin/env python3
"""Test the v4 shared glyph-ID layout (src/glyph_blocks.py, research/v4-glyph-blocks.md).

Usage:
    python3 tests/test_glyph_blocks.py [--font-dir DIR] [--natural-dir DIR] [--report PATH]

Checks:
  1. Synthetic plans: with no M or D glyph the order is unchanged; otherwise every shift-6 residue
     ((glyph ID >> 6) & 63, counted modulo 4,096) holds glyphs of one category (or sub-category, "M/P") only, .notdef stays glyph 0,
     each category keeps its natural order (junction runs excepted), protected spans stay consecutive IDs,
     a junction's two runs are adjacent IDs, and the fillers stay under one block per category and lap.
  2. HarfBuzz digest skips on a synthetic font: three lookups that cover only F, M or D glyphs. Shaping an
     F-only line, HarfBuzz's message callback reports the M and D lookups "skipped ... because no glyph
     matches" in the arranged order, and not in a natural order whose M and D glyphs alias F residues (so
     the check can fail).
  3. The built fonts (fonts/, or --font-dir): when the build tagged M or D glyphs (its <font>.layout.json),
     the font's glyph order is the glyph-ID map's, the residue partition holds on the font's own IDs, and
     the filler count is the plan's; a build without tags has no filler glyph and no layout file.
  4. Same output (with --natural-dir, fonts built with --glyph-layout natural): every line of a corpus
     (exhaustive small operands for each operator, random 1..N-digit operands, chains, decimals, prose and
     malformed lines), plain, ss01 and ss02, shapes to the same glyph names and clusters in both fonts.
  5. Prose walks (with --baseline-dir, a v3.4 or v4-merge80 build in --output-dir layout): on lines that compute
     nothing, HarfBuzz walks (message callback; top-level lookups by name, from each build's stats) the same
     lookups as the baseline on `hello world`, 400 letters and the fox sentence, and no lookup the baseline skips
     on the other prose lines, plain, ss01 and ss02.
Exits with status 1 on any failure.
"""

import argparse
import json
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import glyph_blocks  # noqa: E402

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
REPORT_PATH = os.path.join(constants.REPORTS_DIR, "glyph_blocks.json")
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT, constants.STYLE_LCD)
FRONT = constants.LAYOUT_CATEGORY_FRONT
MUL = constants.LAYOUT_CATEGORY_MUL
DIV = constants.LAYOUT_CATEGORY_DIV
SYNTHETIC_SEEDS = (1, 2, 3, 4, 5, 6, 7, 8)
SYNTHETIC_F_GLYPHS = 300
SYNTHETIC_M_GLYPHS = 3000
SYNTHETIC_D_GLYPHS = 1000
SYNTHETIC_TEXT = "ab"
SYNTHETIC_FEATURE = "rlig"
LOOKUP_F = "LF"
LOOKUP_M = "LM"
LOOKUP_D = "LD"
MESSAGE_START = "start lookup"
MESSAGE_SKIPPED = "skipped lookup"
PROSE_GATE_LINES = ("hello world", "a" * 400, "The quick brown fox jumps over the lazy dog. " * 10)
PROSE_LINES = PROSE_GATE_LINES + ("Lorem ipsum, dolor sit amet!",
               "\u00dcber stra\u00dfe na\u00efve caf\u00e9 \u2014 \u201cquotes\u201d (a) [b] {c}", "\u041f\u0440\u0438\u0432\u0435\u0442 \u043c\u0438\u0440",
               "tab\there  two  spaces", "e\u0301 a\u0308 zero\u200bwidth")
FEATURE_SETS = ({}, {"ss01": True}, {"ss02": True})
EXHAUSTIVE_LIMIT = 40
RANDOM_LINES_PER_OPERATOR = 600
RANDOM_CHAINS = 600
RANDOM_DECIMALS = 300
CORPUS_SEED = 6701
OPERATOR_CHARS = "+-\u2212*\u00d7/\u00f7"
EXTRA_LINES = ("", "abc", "x=", "=", "1+=", "+1=", "=1+1=", "1+1==", "1/0=", "0/0=", "9/3=?", "2^3=",
               "07:30", "3 + 4 =", "-5+3=", "1,000+2=", "Total 12+5= ok", "1**2=", "1*=", "*2=", "1\u00d7\u00d72=",
               "12345678901234567890123+1=", "99999999999999999999\u00d799999999999999999999=",
               "1.5\u00d72=", "1/3=", "22/7=", "1000/37=", "1000/123=", "17/5=", "129+871=")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font-dir", default=None,
                            help="fonts built with --output-dir DIR (default: fonts/ and build/)")
        parser.add_argument("--natural-dir", default=None,
                            help="the same build with --glyph-layout natural (check 4; skipped without it)")
        parser.add_argument("--baseline-dir", default=None,
                            help="a v3.4 or v4-merge80 build in --output-dir layout (check 5; skipped without it)")
        parser.add_argument("--report", default=REPORT_PATH, help="report path (default %(default)s)")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def record(results, check_name, passed, detail):
    """Append one result and print it as a PASS/FAIL line.

    Args:
        results: list collecting results.
        check_name: short name of the check.
        passed: True for PASS.
        detail: the numbers behind the verdict.
    """
    try:
        status = STATUS_PASS if passed else STATUS_FAIL
        results.append({"check": check_name, "status": status, "detail": detail})
        print(f"{status} {check_name}: {detail}")
    except Exception as error:
        raise RuntimeError(f"record({check_name}) failed: {error}") from error


def build_paths(font_dir, style):
    """Return the artefact paths of one style: the shipped layout, or a build's --output-dir.

    Args:
        font_dir: None for fonts/ and build/, else the --output-dir of a build.
        style: font style.
    """
    try:
        if font_dir is None:
            return constants.font_paths(style)
        stem = os.path.join(font_dir, constants.font_basename(style))
        return {"ttf": stem + ".ttf", "display_map": stem + ".display.json", "stats": stem + constants.STATS_SUFFIX,
                "glyph_ids": stem + constants.GLYPH_IDS_SUFFIX}
    except Exception as error:
        raise RuntimeError(f"build_paths({font_dir}, {style}) failed: {error}") from error


# ---------------------------------------------------------------------------
# 1. Synthetic plans
# ---------------------------------------------------------------------------
def synthetic_case(seed):
    """Return (natural names, categories, protected spans, junctions) of one random synthetic inventory.

    Families of 10..400 glyphs get a random category; F comes first (.notdef), one F run and one M run form
    a junction, and two F families are protected spans.

    Args:
        seed: random seed.
    """
    try:
        rng = random.Random(seed)
        names = [constants.NOTDEF]
        categories = {}
        families = []
        for index in range(rng.randint(20, 40)):
            size = rng.randint(10, 400)
            category = rng.choice((FRONT, FRONT, MUL, DIV, MUL + constants.LAYOUT_SUBCATEGORY_SEPARATOR + "P"))
            family = [f"s{seed}g{index}_{member}" for member in range(size)]
            families.append((category, family))
            names += family
            if category != FRONT:
                categories.update({name: category for name in family})
        front = [family for category, family in families if category == FRONT]
        mul = [family for category, family in families if category == MUL]
        protected = [tuple(family) for family in front[:2]]
        junctions = []
        if len(front) > 2 and mul:
            junctions.append((FRONT, tuple(front[2][:12]), MUL, tuple(mul[0][:5])))
        return names, categories, protected, junctions
    except Exception as error:
        raise RuntimeError(f"synthetic_case({seed}) failed: {error}") from error


def plan_problems(names, categories, protected, junctions, order):
    """Return a list of problems of an arranged order (empty when every property holds).

    Args:
        names: natural order.
        categories: {name: category}.
        protected: protected spans.
        junctions: junction tuples.
        order: the arranged order.
    """
    try:
        problems = []
        ids = {name: glyph_id for glyph_id, name in enumerate(order)}
        real = [name for name in order if not glyph_blocks.is_filler(name)]
        if sorted(real) != sorted(names):
            problems.append("glyph set changed")
        if order[0] != names[0]:
            problems.append(".notdef moved")
        shared = {value: owners for value, owners in glyph_blocks.residue_owners(order, categories).items()
                  if len(owners) > 1}
        if shared:
            problems.append(f"{len(shared)} residues shared")
        moved = set()
        for left, left_run, right, right_run in junctions:
            moved.update(left_run)
            moved.update(right_run)
            if ids[left_run[-1]] + 1 != ids[right_run[0]]:
                problems.append(f"junction {left_run[-1]} {right_run[0]} not adjacent")
            for run in (left_run, right_run):
                if [ids[name] for name in run] != list(range(ids[run[0]], ids[run[0]] + len(run))):
                    problems.append(f"junction run at {run[0]} not consecutive")
        for span in protected:
            if [ids[name] for name in span] != list(range(ids[span[0]], ids[span[0]] + len(span))):
                problems.append(f"protected span at {span[0]} split")
        for category in {glyph_blocks.category_of(categories, name) for name in names}:
            natural = [name for name in names if glyph_blocks.category_of(categories, name) == category
                       and name not in moved]
            arranged = [name for name in order if name in set(natural)]
            if natural != arranged:
                problems.append(f"category {category} reordered")
        fillers = len(order) - len(real)
        categories_present = len({glyph_blocks.category_of(categories, name) for name in names})
        laps = -(-len(order) // constants.LAYOUT_LAP)
        bound = constants.LAYOUT_BLOCK_SIZE * categories_present * laps + sum(len(span) for span in protected)
        if junctions:
            bound += constants.LAYOUT_BLOCK_SIZE * constants.LAYOUT_RESIDUES
        if fillers > bound:
            problems.append(f"{fillers} fillers over the bound {bound}")
        return problems
    except Exception as error:
        raise RuntimeError(f"plan_problems failed: {error}") from error


def check_synthetic(results):
    """Check 1 on random synthetic inventories and on the identity cases.

    Args:
        results: list collecting results.
    """
    try:
        names, categories, protected, junctions = synthetic_case(SYNTHETIC_SEEDS[0])
        unchanged = (glyph_blocks.arrange(names, {}) == names
                     and glyph_blocks.arrange(names, {name: FRONT for name in names}) == names)
        record(results, "1 no M or D glyph: the natural order, unchanged", unchanged, f"{len(names)} glyphs")
        for seed in SYNTHETIC_SEEDS:
            names, categories, protected, junctions = synthetic_case(seed)
            plan = glyph_blocks.plan_layout(names, categories, protected, junctions)
            problems = plan_problems(names, categories, protected, junctions, plan.order)
            record(results, f"1 synthetic plan seed {seed}", not problems,
                   f"{len(names)} glyphs -> {len(plan.order)} IDs, {plan.fillers} fillers, {plan.laps} laps, "
                   f"residues {plan.counts}" + (f"; {problems[:3]}" if problems else ""))
    except Exception as error:
        raise RuntimeError(f"check_synthetic failed: {error}") from error


# ---------------------------------------------------------------------------
# 2. HarfBuzz digest skips on a synthetic font
# ---------------------------------------------------------------------------
def synthetic_font_names():
    """Return (natural names, categories) of the digest-test font: .notdef a b, then F, M and D glyphs."""
    try:
        front = [f"f{index}" for index in range(SYNTHETIC_F_GLYPHS)]
        mul = [f"m{index}" for index in range(SYNTHETIC_M_GLYPHS)]
        division = [f"d{index}" for index in range(SYNTHETIC_D_GLYPHS)]
        names = [constants.NOTDEF, "a", "b"] + front + mul + division
        categories = {name: MUL for name in mul}
        categories.update({name: DIV for name in division})
        return names, categories
    except Exception as error:
        raise RuntimeError(f"synthetic_font_names failed: {error}") from error


def synthetic_font(order, path):
    """Build the digest-test font with glyph order order at path: LF covers a, LM every M glyph, LD every D glyph.

    Args:
        order: glyph names in ID order.
        path: TTF path to write.
    """
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(list(order))
        builder.setupCharacterMap({ord("a"): "a", ord("b"): "b"})
        empty = TTGlyphPen(None).glyph()
        builder.setupGlyf({name: empty for name in order})
        builder.setupHorizontalMetrics({name: (constants.ADVANCE_WIDTH, 0) for name in order})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "BlocksTest", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        mul = [name for name in order if name.startswith("m")]
        division = [name for name in order if name.startswith("d")]
        feature_text = (f"@MUL = [{' '.join(mul)}];\n@DIV = [{' '.join(division)}];\n"
                        f"lookup {LOOKUP_F} {{ sub a by f0; }} {LOOKUP_F};\n"
                        f"lookup {LOOKUP_M} {{ sub @MUL by m0; }} {LOOKUP_M};\n"
                        f"lookup {LOOKUP_D} {{ sub @DIV by d0; }} {LOOKUP_D};\n"
                        f"feature {SYNTHETIC_FEATURE} {{ lookup {LOOKUP_F}; lookup {LOOKUP_M}; lookup {LOOKUP_D}; }} "
                        f"{SYNTHETIC_FEATURE};\n")
        addOpenTypeFeaturesFromString(builder.font, feature_text)
        builder.save(path)
        return path
    except Exception as error:
        raise RuntimeError(f"synthetic_font failed: {error}") from error


def skipped_lookups(font_path, text):
    """Return (started, skipped) lookup index sets of HarfBuzz shaping text with the font.

    Args:
        font_path: TTF path.
        text: the line.
    """
    try:
        import uharfbuzz
        font = uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(font_path)))
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = set()
        skipped = set()

        def on_message(message):
            """Collect lookup starts and digest skips."""
            try:
                if message.startswith(MESSAGE_START):
                    started.add(int(message.split()[2]))
                elif message.startswith(MESSAGE_SKIPPED):
                    skipped.add(int(message.split()[2]))
                return True
            except Exception:
                return True

        buffer.set_message_func(on_message)
        uharfbuzz.shape(font, buffer, {})
        return started, skipped
    except Exception as error:
        raise RuntimeError(f"skipped_lookups failed: {error}") from error


def check_digest_skips(results):
    """Check 2: the arranged synthetic font skips its M and D lookups on an F line; the aliasing natural order
    does not.

    Args:
        results: list collecting results.
    """
    try:
        names, categories = synthetic_font_names()
        arranged = glyph_blocks.arrange(names, categories)
        lookup_indexes = {LOOKUP_F: 0, LOOKUP_M: 1, LOOKUP_D: 2}
        with tempfile.TemporaryDirectory(prefix="glyph_blocks_") as scratch:
            outcome = {}
            for label, order in (("arranged", arranged), ("natural", names)):
                path = synthetic_font(order, os.path.join(scratch, f"{label}.ttf"))
                outcome[label] = skipped_lookups(path, SYNTHETIC_TEXT)
        started, skipped = outcome["arranged"]
        passed = (lookup_indexes[LOOKUP_M] in skipped and lookup_indexes[LOOKUP_D] in skipped
                  and lookup_indexes[LOOKUP_F] not in skipped and len(started) == len(lookup_indexes))
        record(results, "2 arranged order: HarfBuzz skips the M and D lookups on an F line", passed,
               f"started {sorted(started)}, skipped {sorted(skipped)}; {len(arranged)} IDs")
        natural_started, natural_skipped = outcome["natural"]
        aliasing = not {lookup_indexes[LOOKUP_M], lookup_indexes[LOOKUP_D]} <= natural_skipped
        record(results, "2 natural order: the aliasing M or D lookup walks the F line (the check can fail)", aliasing,
               f"started {sorted(natural_started)}, skipped {sorted(natural_skipped)}")
    except Exception as error:
        raise RuntimeError(f"check_digest_skips failed: {error}") from error


# ---------------------------------------------------------------------------
# 3. The built fonts
# ---------------------------------------------------------------------------
def load_json(path):
    """Return a JSON file's content.

    Args:
        path: file path.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as error:
        raise RuntimeError(f"load_json({path}) failed: {error}") from error


def built_categories(layout):
    """Return {name: category} from a layout side file's payload.

    Args:
        layout: the parsed <font>.layout.json.
    """
    try:
        categories = {}
        for category, names in layout[constants.LAYOUT_KEY_CATEGORIES].items():
            categories.update({name: category for name in names})
        return categories
    except Exception as error:
        raise RuntimeError(f"built_categories failed: {error}") from error


def check_built_fonts(results, font_dir):
    """Check 3 on every style present.

    Args:
        results: list collecting results.
        font_dir: None for the shipped layout, else a build directory.
    """
    try:
        for style in STYLES:
            paths = build_paths(font_dir, style)
            if not os.path.exists(paths["ttf"]):
                continue
            font = testlib.open_font(paths["ttf"])
            order = load_json(paths["glyph_ids"])[constants.GLYPH_IDS_KEY]
            same_count = len(order) == len(font.getGlyphOrder())
            fillers = sum(1 for name in order if glyph_blocks.is_filler(name))
            layout_file = constants.layout_path(paths["stats"])
            if not os.path.exists(layout_file):
                record(results, f"3 [{style}] no M or D glyph: no layout file and no filler", same_count and not fillers,
                       f"{len(order)} glyphs, {fillers} fillers")
                continue
            layout = load_json(layout_file)
            categories = built_categories(layout)
            stats = load_json(paths["stats"])
            if layout[constants.LAYOUT_KEY_MODE] == constants.LAYOUT_MODE_NATURAL:
                record(results, f"3 [{style}] --glyph-layout natural: no filler", same_count and not fillers,
                       f"{len(order)} glyphs, {len(categories)} tagged")
                continue
            shared = {value: sorted(owners) for value, owners in glyph_blocks.residue_owners(order, categories).items()
                      if len(owners) > 1}
            counted = {category: sum(1 for name in order if not glyph_blocks.is_filler(name)
                                     and glyph_blocks.top_category(glyph_blocks.category_of(categories, name)) == category)
                       for category in constants.LAYOUT_CATEGORIES}
            passed = (same_count and not shared and order[0] == constants.NOTDEF
                      and fillers == layout[constants.LAYOUT_KEY_FILLERS] == stats.get("layout_fillers"))
            owners = glyph_blocks.residue_owners(order, categories)
            labels = sorted({label for value in owners for label in owners[value]})
            residues = {label: sum(1 for value in owners if owners[value] == {label}) for label in labels}
            record(results, f"3 [{style}] residue partition on the font's glyph IDs", passed,
                   f"{len(order)} IDs, glyphs per category {counted}, residues per category {residues}, "
                   f"{fillers} fillers, {layout[constants.LAYOUT_KEY_LAPS]} laps"
                   + (f"; shared residues {dict(list(shared.items())[:3])}" if shared else ""))
    except Exception as error:
        raise RuntimeError(f"check_built_fonts failed: {error}") from error


# ---------------------------------------------------------------------------
# 4. Same output as the natural order
# ---------------------------------------------------------------------------
def corpus_lines(max_digits):
    """Return the check-4 corpus: exhaustive small operands, random lines, chains, decimals and extras.

    Args:
        max_digits: N of the build.
    """
    try:
        lines = list(EXTRA_LINES)
        for operator in OPERATOR_CHARS:
            for left in range(EXHAUSTIVE_LIMIT):
                for right in range(EXHAUSTIVE_LIMIT):
                    lines.append(f"{left}{operator}{right}=")
        source = testlib.make_random_source(CORPUS_SEED)
        for operator in OPERATOR_CHARS:
            for _ in range(RANDOM_LINES_PER_OPERATOR):
                lines.append(testlib.random_expression(source, max_digits, operator))
        widths = testlib.default_widths()
        for _ in range(RANDOM_CHAINS):
            lines.append(testlib.random_chain_expression(source, widths))
        for _ in range(RANDOM_DECIMALS):
            left = testlib.random_decimal_text(source, widths.addsub, widths.fraction)
            right = testlib.random_decimal_text(source, widths.addsub, widths.fraction)
            lines.append(f"{left}{source.choice('+-')}{right}=")
        return list(dict.fromkeys(lines))
    except Exception as error:
        raise RuntimeError(f"corpus_lines failed: {error}") from error


def shaped_names(font, glyph_names, text, features):
    """Return the (glyph name, cluster) list of shaping text.

    Args:
        font: uharfbuzz.Font.
        glyph_names: the font's glyph names by ID.
        text: the line.
        features: uharfbuzz feature dict.
    """
    try:
        import uharfbuzz
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, features)
        return [(glyph_names[info.codepoint], info.cluster) for info in buffer.glyph_infos]
    except Exception as error:
        raise RuntimeError(f"shaped_names failed: {error}") from error


def check_same_output(results, font_dir, natural_dir):
    """Check 4 on every style present in both directories.

    Args:
        results: list collecting results.
        font_dir: the arranged build (None: fonts/).
        natural_dir: the --glyph-layout natural build.
    """
    try:
        import uharfbuzz
        for style in STYLES:
            arranged_paths = build_paths(font_dir, style)
            natural_paths = build_paths(natural_dir, style)
            if not (os.path.exists(arranged_paths["ttf"]) and os.path.exists(natural_paths["ttf"])):
                continue
            max_digits = load_json(arranged_paths["stats"])["max_digits"]
            lines = corpus_lines(max_digits)
            fonts = []
            for paths in (arranged_paths, natural_paths):
                names = load_json(paths["glyph_ids"])[constants.GLYPH_IDS_KEY]
                fonts.append((uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(paths["ttf"]))), names))
            differences = []
            shapings = 0
            for text in lines:
                for features in FEATURE_SETS:
                    arranged = shaped_names(fonts[0][0], fonts[0][1], text, features)
                    natural = shaped_names(fonts[1][0], fonts[1][1], text, features)
                    shapings += 1
                    if arranged != natural:
                        differences.append((text, sorted(features)))
            different_order = fonts[0][1] != fonts[1][1]
            record(results, f"4 [{style}] same glyph names and clusters as --glyph-layout natural",
                   not differences and different_order,
                   f"{len(lines)} lines x {len(FEATURE_SETS)} feature sets = {shapings} shapings, "
                   f"{len(differences)} differ; glyph orders differ: {different_order}"
                   + (f"; first {differences[:3]}" if differences else ""))
    except Exception as error:
        raise RuntimeError(f"check_same_output failed: {error}") from error


# ---------------------------------------------------------------------------
# 5. Prose walks the baseline's lookups
# ---------------------------------------------------------------------------
def top_level_names(paths):
    """Return {lookup index: top-level lookup name} of a build: the feature lookups in index order are the stats'
    rule_counts_top_level keys in order.

    Args:
        paths: build_paths of one style.
    """
    try:
        font = testlib.open_font(paths["ttf"])
        indexes = sorted({index for record in font["GSUB"].table.FeatureList.FeatureRecord
                          for index in record.Feature.LookupListIndex})
        names = list(load_json(paths["stats"])["rule_counts_top_level"])
        if len(names) != len(indexes):
            raise ValueError(f"{len(indexes)} feature lookups but {len(names)} top-level names")
        return dict(zip(indexes, names))
    except Exception as error:
        raise RuntimeError(f"top_level_names failed: {error}") from error


def walked_lookups(paths, text, features):
    """Return the names of the top-level lookups HarfBuzz walks (starts and does not skip) shaping text.

    Args:
        paths: build_paths of one style.
        text: the line.
        features: uharfbuzz feature dict.
    """
    try:
        import uharfbuzz
        names = top_level_names(paths)
        font = uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(paths["ttf"])))
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        events = []

        def on_message(message):
            """Record lookup starts and digest skips."""
            try:
                if message.startswith(MESSAGE_START):
                    events.append([int(message.split()[2]), False])
                elif message.startswith(MESSAGE_SKIPPED) and events:
                    events[-1][1] = True
                return True
            except Exception:
                return True

        buffer.set_message_func(on_message)
        uharfbuzz.shape(font, buffer, features)
        return sorted({names.get(index, str(index)) for index, skipped in events if not skipped})
    except Exception as error:
        raise RuntimeError(f"walked_lookups failed: {error}") from error


def check_prose_walks(results, font_dir, baseline_dir):
    """Check 5 on every style present in both directories.

    Args:
        results: list collecting results.
        font_dir: the build under test (None: fonts/).
        baseline_dir: the baseline build.
    """
    try:
        for style in STYLES:
            paths = build_paths(font_dir, style)
            baseline = build_paths(baseline_dir, style)
            if not (os.path.exists(paths["ttf"]) and os.path.exists(baseline["ttf"])):
                continue
            differences = []
            sample = {}
            for text in PROSE_LINES:
                typed = (constants.CHAR_EQUAL + text) if style == constants.STYLE_STRICT else text
                for features in FEATURE_SETS:
                    walked = walked_lookups(paths, typed, features)
                    expected = walked_lookups(baseline, typed, features)
                    sample.setdefault(text[:12], walked)
                    # gate lines: the same walk set; the rest: no lookup the baseline skips (the baseline's natural
                    # order can alias on accented letters, so the layout may walk fewer)
                    exact = text in PROSE_GATE_LINES
                    if (walked != expected) if exact else not set(walked) <= set(expected):
                        differences.append((text[:20], sorted(features), walked, expected))
            record(results, f"5 [{style}] prose walks the baseline's lookups", not differences,
                   f"{len(PROSE_LINES)} lines x {len(FEATURE_SETS)} feature sets ({len(PROSE_GATE_LINES)} must match "
                   f"exactly, the rest walk a subset); walked {sample}"
                   + (f"; first differences {differences[:2]}" if differences else ""))
    except Exception as error:
        raise RuntimeError(f"check_prose_walks failed: {error}") from error


def main(argv=None):
    """Run every check, write the report, return 1 on any failure.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        results = []
        check_synthetic(results)
        check_digest_skips(results)
        check_built_fonts(results, arguments.font_dir)
        if arguments.natural_dir:
            check_same_output(results, arguments.font_dir, arguments.natural_dir)
        else:
            print("SKIP 4 same output: no --natural-dir")
        if arguments.baseline_dir:
            check_prose_walks(results, arguments.font_dir, arguments.baseline_dir)
        else:
            print("SKIP 5 prose walks: no --baseline-dir")
        failures = [result for result in results if result["status"] == STATUS_FAIL]
        os.makedirs(os.path.dirname(os.path.abspath(arguments.report)), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump({"checks": len(results), "failures": len(failures), "results": results}, report_file, indent=1)
        print(f"glyph_blocks: {len(results) - len(failures)} / {len(results)} PASS -> {arguments.report}")
        return 1 if failures else 0
    except Exception as error:
        print(f"test_glyph_blocks failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
