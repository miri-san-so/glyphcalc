#!/usr/bin/env python3
"""Rule/lookup coverage tracer for a GlyphCalc font.

Usage:
    python3 tests/test_coverage.py [--style Regular|Strict|both] [--sample-limit K] [--seed S]
                                   [--cases-per-operator K]

Program side: every substitution MAPPING a top-level lookup (the lookups listed by the rlig
feature, in execution order) can perform is extracted from the compiled GSUB: Type 1, Type 2,
Type 4 ligature (first component -> ligature glyph: the ss02 remainder form, D55), Type 6 chain
context formats 1-3 (each SubstLookupRecord applied to the glyphs allowed at its input position
through the nested Type 1/2 lookup) and Type 8 reverse chain. Identity mappings
(g -> g, e.g. the GLUE lookup and the '=' guard) are counted separately and excluded from the
coverage denominator.

Observation side: every test line is shaped with uharfbuzz and a message callback reads the glyph
buffer at the start and end of every top-level lookup; the before/after difference gives the
mappings that really fired. Lines are shaped with ss01 on (BEADS); every division line is shaped once
more with ss01 and ss02 on (D55: REMFORM_JOIN, REMFORM_SPLIT) and must decode as the remainder form.

Length-pair coverage: per operator family, which (len(A), len(B)) pairs computed a result. Required:
every pair in 1..N x 1..N for + and - and (decision D43) x, every (1..N, 1) for /, and every (1..N, 1..K)
for / in a multi-digit division build (v3 item 2.1, K from the display map; its grid lines and claims are
in coverage_div.py).

Reachability (decision D44): every defined mapping must be either observed or listed in
coverage_unreachable.py with a proof that no input can make it fire (observed U unreachable == defined).
A mapping that is listed as unreachable but observed is a bug in the analysis and fails. The
"reachable coverage" observed / (defined - unreachable) must be 100%. The extra suite "reach"
(coverage_reach.py) holds the inputs a uniform random corpus almost never produces. A register build (v4, D67,
the default x engine) adds the suite "register": the witness lines of coverage_mul_register.py, which also
supplies the register lookups' unreachable claims.

Writes tests/reports/coverage-<style>.json (with the complete lists of unobserved, unreachable,
unreachable-but-observed and reachable-but-unobserved mappings). Exits 1 if a top-level lookup with non-identity
mappings never fired, a line decodes wrongly, length-pair coverage is incomplete, or the reachability equation above
does not hold.
"""

import argparse
import difflib
import json
import os
import re
import sys
import time


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import coverage_div  # noqa: E402
import coverage_mul_register  # noqa: E402
import coverage_serial  # noqa: E402
import coverage_reach  # noqa: E402
import coverage_unreachable  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
import testpool  # noqa: E402
from testlib import constants  # noqa: E402

STYLE_BOTH = "both"
FEATURE_TAG = "rlig"
EXTENSION_LOOKUP_TYPE = 7
LOOKUP_TYPE_SINGLE = 1
LOOKUP_TYPE_MULTIPLE = 2
LOOKUP_TYPE_LIGATURE = 4
LOOKUP_TYPE_CHAIN = 6
LOOKUP_TYPE_REVERSE = 8
ALWAYS_COMPLETE_SUITES = ("lengths", "maxlen", "edge", "rt1", "rt4", "reach")
MESSAGE_PATTERN = re.compile(r"^(start|end) lookup (\d+) feature '(?:" + FEATURE_TAG + "|"
                             + "|".join(constants.DISPLAY_FEATURE_TAGS) + ")'$")
# RT4-C C-2: the caps lookups touch letters only. One extra line with every Latin letter is shaped
# with smcp and c2sc on (not decoded: small caps draw a-z as the capital glyphs on purpose).
CAPS_LINE = "".join(chr(code) for code in constants.LATIN_LOWERCASE_RANGE) + "".join(
    chr(code - constants.LATIN_CASE_OFFSET) for code in constants.LATIN_LOWERCASE_RANGE)
CAPS_FEATURES = {constants.FEATURE_SMALL_CAPS: True, constants.FEATURE_CAPS_TO_SMALL_CAPS: True}
REMAINDER_FORM_FEATURES = {constants.BEAD_FEATURE_TAG: True, constants.REMAINDER_FORM_FEATURE_TAG: True}
MESSAGE_START = "start"
MESSAGE_END = "end"
HB_OT_SHAPER = "ot"
NOT_A_PAIR_BEFORE = testlib.ALL_OPERATOR_CHARS + constants.CHAR_PERIOD
MAX_EXAMPLES = 40
MAX_FAILURES_KEPT = 20
REPORT_TEMPLATE = "coverage-{style}.json"
ARROW = " -> "
SEPARATOR = ","
FAMILY_ADD = "add"
FAMILY_SUB = "sub"
FAMILY_MUL = "mul"
FAMILY_DIV = "div"
FAMILIES_FULL_GRID = (FAMILY_ADD, FAMILY_SUB, FAMILY_MUL)
FAMILIES_ONE_DIGIT_B = (FAMILY_DIV,)
FAMILY_ORDER = (FAMILY_ADD, FAMILY_SUB, FAMILY_MUL, FAMILY_DIV)
UNKNOWN_GLYPH_TEMPLATE = "gid{glyph_id}"
SUITE_REACH = "reach"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--style", choices=[constants.STYLE_REGULAR, constants.STYLE_STRICT, STYLE_BOTH],
                            default=STYLE_BOTH)
        parser.add_argument("--sample-limit", type=int, default=30000,
                            help="sample every suite except lengths/maxlen/edge/rt1 down to this many lines")
        parser.add_argument("--cases-per-operator", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=20261223)
        testpool.add_jobs_argument(parser)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


# ---------------------------------------------------------------------------
# Program side
# ---------------------------------------------------------------------------
def unwrap_subtables(lookup):
    """Return the real subtables of a lookup, unwrapping Extension (type 7) wrappers.

    Args:
        lookup: fontTools Lookup object.
    """
    try:
        subtables = []
        for subtable in lookup.SubTable:
            if lookup.LookupType == EXTENSION_LOOKUP_TYPE:
                subtables.append((subtable.ExtensionLookupType, subtable.ExtSubTable))
            else:
                subtables.append((lookup.LookupType, subtable))
        return subtables
    except Exception as error:
        raise RuntimeError(f"unwrap_subtables failed: {error}") from error


def simple_mapping(lookup):
    """Return glyph name -> output tuple of a Type 1/2 lookup (the first subtable matching a glyph wins).

    Args:
        lookup: fontTools Lookup of type 1 or 2 (possibly Extension wrapped).
    """
    try:
        mapping = {}
        for lookup_type, subtable in unwrap_subtables(lookup):
            if lookup_type == LOOKUP_TYPE_SINGLE:
                for glyph_name, output_name in subtable.mapping.items():
                    mapping.setdefault(glyph_name, (output_name,))
            elif lookup_type == LOOKUP_TYPE_MULTIPLE:
                for glyph_name, outputs in subtable.mapping.items():
                    mapping.setdefault(glyph_name, tuple(outputs))
        return mapping
    except Exception as error:
        raise RuntimeError(f"simple_mapping failed: {error}") from error


def chain_rules(subtable):
    """Yield (position predicates, substitution records) for every rule of a chain context subtable.

    Each predicate takes a glyph name and says whether that glyph is allowed at that input position.

    Args:
        subtable: fontTools ChainContextSubst subtable (format 1, 2 or 3).
    """
    try:
        rules = []
        if subtable.Format == 1:
            for first_glyph, rule_set in zip(subtable.Coverage.glyphs, subtable.ChainSubRuleSet or []):
                for rule in (rule_set.ChainSubRule if rule_set else []):
                    glyph_sets = [{first_glyph}] + [{glyph_name} for glyph_name in rule.Input]
                    rules.append(([glyph_set.__contains__ for glyph_set in glyph_sets], rule.SubstLookupRecord))
        elif subtable.Format == 2:
            class_defs = subtable.InputClassDef.classDefs
            coverage = set(subtable.Coverage.glyphs)
            for class_index, rule_set in enumerate(subtable.ChainSubClassSet or []):
                for rule in (rule_set.ChainSubClassRule if rule_set else []):
                    predicates = [(lambda glyph_name, wanted=class_index: glyph_name in coverage
                                   and class_defs.get(glyph_name, 0) == wanted)]
                    for wanted_class in rule.Input:
                        predicates.append(lambda glyph_name, wanted=wanted_class:
                                          class_defs.get(glyph_name, 0) == wanted)
                    rules.append((predicates, rule.SubstLookupRecord))
        elif subtable.Format == 3:
            predicates = [set(coverage.glyphs).__contains__ for coverage in subtable.InputCoverage]
            rules.append((predicates, subtable.SubstLookupRecord))
        return rules
    except Exception as error:
        raise RuntimeError(f"chain_rules failed: {error}") from error


def top_level_mappings(font, lookup_index, nested_cache):
    """Return the set of (input glyph name, output tuple of glyph names) a top-level lookup can perform.

    Args:
        font: fontTools TTFont.
        lookup_index: index in the LookupList.
        nested_cache: dict lookup index -> simple_mapping (filled lazily).
    """
    try:
        lookups = font["GSUB"].table.LookupList.Lookup
        defined = set()
        for lookup_type, subtable in unwrap_subtables(lookups[lookup_index]):
            if lookup_type in (LOOKUP_TYPE_SINGLE, LOOKUP_TYPE_MULTIPLE):
                for glyph_name, outputs in simple_mapping(lookups[lookup_index]).items():
                    defined.add((glyph_name, outputs))
                break
            if lookup_type == LOOKUP_TYPE_REVERSE:
                for glyph_name, output_name in zip(subtable.Coverage.glyphs, subtable.Substitute):
                    defined.add((glyph_name, (output_name,)))
            elif lookup_type == LOOKUP_TYPE_LIGATURE:
                # The observer sees a ligature as its first component replaced by the ligature glyph.
                for first_glyph, ligatures in subtable.ligatures.items():
                    for ligature in ligatures:
                        defined.add((first_glyph, (ligature.LigGlyph,)))
            elif lookup_type == LOOKUP_TYPE_CHAIN:
                for predicates, records in chain_rules(subtable):
                    for record in records:
                        if record.LookupListIndex not in nested_cache:
                            nested_cache[record.LookupListIndex] = simple_mapping(lookups[record.LookupListIndex])
                        predicate = predicates[record.SequenceIndex]
                        for glyph_name, outputs in nested_cache[record.LookupListIndex].items():
                            if predicate(glyph_name):
                                defined.add((glyph_name, outputs))
        return defined
    except Exception as error:
        raise RuntimeError(f"top_level_mappings({lookup_index}) failed: {error}") from error


def extract_program(font_path, top_level=constants.TOP_LEVEL_LOOKUPS):
    """Return (lookup names, {lookup name: defined mappings}) from the compiled GSUB.

    Args:
        font_path: path of the TTF.
        top_level: the build's top-level lookup names in LookupList order (testlib.build_options).
    """
    try:
        font = testlib.open_font(font_path)
        table = font["GSUB"].table
        indexes = []
        # rlig holds every computing lookup; the display features the display-only ones (D39,
        # RT4-C). Together, in lookup list order, they are TOP_LEVEL_LOOKUPS.
        for feature_record in table.FeatureList.FeatureRecord:
            if feature_record.FeatureTag in (FEATURE_TAG,) + constants.DISPLAY_FEATURE_TAGS:
                indexes = sorted(set(indexes) | set(feature_record.Feature.LookupListIndex))
        names = list(top_level)
        if len(indexes) != len(names):
            raise ValueError(f"{len(indexes)} top-level lookups in the font, {len(names)} in constants")
        nested_cache = {}
        mappings = {name: top_level_mappings(font, index, nested_cache) for name, index in zip(names, indexes)}
        return dict(zip(indexes, names)), mappings, font.getGlyphOrder()
    except Exception as error:
        raise RuntimeError(f"extract_program({font_path}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Observation side
# ---------------------------------------------------------------------------
def group_by_cluster(glyph_ids, clusters):
    """Return a list of (cluster, glyph id list) for consecutive glyphs with the same cluster.

    Args:
        glyph_ids: glyph IDs.
        clusters: cluster per glyph.
    """
    try:
        groups = []
        for glyph_id, cluster in zip(glyph_ids, clusters):
            if groups and groups[-1][0] == cluster:
                groups[-1][1].append(glyph_id)
            else:
                groups.append((cluster, [glyph_id]))
        return groups
    except Exception as error:
        raise RuntimeError(f"group_by_cluster failed: {error}") from error


def diff_group(before, after, runs=None):
    """Return the (glyph, output tuple) mappings that turn one glyph group into another.

    A changed run of several glyphs that became a run of another length is attributed to its first glyph;
    when ``runs`` is a list, the run is also appended to it as (before ids, after ids), so that the observer can
    split it by the lookup's defined sequences (LookupObserver.split_observed).

    Args:
        before: glyph IDs before the lookup.
        after: glyph IDs after the lookup.
        runs: None, or a list that receives every such multi-glyph run.
    """
    try:
        if len(before) == 1:
            return [] if tuple(after) == (before[0],) else [(before[0], tuple(after))]
        found = []
        for tag, before_start, before_end, after_start, after_end in difflib.SequenceMatcher(
                None, before, after, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            before_count, after_count = before_end - before_start, after_end - after_start
            if tag == "replace" and before_count == after_count:
                found.extend((before[before_start + offset], (after[after_start + offset],))
                             for offset in range(before_count))
            elif tag == "insert" and before_start > 0:
                previous = before[before_start - 1]
                found.append((previous, (previous,) + tuple(after[after_start:after_end])))
            elif before_count:
                found.append((before[before_start], tuple(after[after_start:after_end])))
                if runs is not None and before_count > 1:
                    runs.append((tuple(before[before_start:before_end]), tuple(after[after_start:after_end])))
        return found
    except Exception as error:
        raise RuntimeError(f"diff_group failed: {error}") from error


def diff_snapshots(before, after, runs=None):
    """Return the (glyph, output tuple) mappings between two (glyph ids, clusters) snapshots.

    Args:
        before: (glyph IDs, clusters) before a lookup.
        after: (glyph IDs, clusters) after the lookup.
        runs: None, or a list that receives the multi-glyph runs (see diff_group).
    """
    try:
        before_ids, before_clusters = before
        after_ids, after_clusters = after
        if len(before_ids) == len(after_ids):
            return [(old, (new,)) for old, new in zip(before_ids, after_ids) if old != new]
        before_groups = group_by_cluster(before_ids, before_clusters)
        after_groups = group_by_cluster(after_ids, after_clusters)
        if [cluster for cluster, _ in before_groups] == [cluster for cluster, _ in after_groups]:
            found = []
            for (_, old_group), (_, new_group) in zip(before_groups, after_groups):
                found.extend(diff_group(old_group, new_group, runs))
            return found
        return diff_group(list(before_ids), list(after_ids), runs)
    except Exception as error:
        raise RuntimeError(f"diff_snapshots failed: {error}") from error


class LookupObserver:
    """Collects (lookup name, glyph id, output ids) mappings that fired, using the HarfBuzz message callback."""

    def __init__(self, lookup_names, glyph_order=None, defined=None):
        """Create an empty observer.

        Args:
            lookup_names: dict lookup index -> top-level lookup name.
            glyph_order: glyph names by glyph ID (with ``defined``: split multi-glyph runs, see split_observed).
            defined: {lookup name: defined mappings} or None.
        """
        try:
            self.lookup_names = lookup_names
            self.glyph_order = glyph_order
            self.defined = defined or {}
            self.glyph_ids = {glyph_name: glyph_id for glyph_id, glyph_name in enumerate(glyph_order or [])}
            self.observed = set()
            self.buffer = None
            self.last_snapshot = None
            self.pending = {}
            # v4 serial division: SIMPLE deletions (a run of machine glyphs that became nothing, next to the
            # token that advanced) are attributed glyph by glyph even when the first glyph's own mapping explains
            # the run's output (see split_observed); False keeps main's and the grid's attribution.
            self.split_known_first = constants.LOOKUP_SERIAL_DELX in (lookup_names or {}).values()
        except Exception as error:
            raise RuntimeError(f"LookupObserver init failed: {error}") from error

    def snapshot(self):
        """Return (glyph ids, clusters) of the buffer right now."""
        try:
            infos = self.buffer.glyph_infos
            return ([info.codepoint for info in infos], [info.cluster for info in infos])
        except Exception as error:
            raise RuntimeError(f"snapshot failed: {error}") from error

    def on_message(self, message):
        """HarfBuzz message callback: diff the buffer around every top-level lookup.

        Args:
            message: message text such as "start lookup 76 feature 'rlig'".
        """
        try:
            match = MESSAGE_PATTERN.match(message)
            if match:
                lookup_index = int(match.group(2))
                if match.group(1) == MESSAGE_START:
                    self.pending[lookup_index] = self.last_snapshot or self.snapshot()
                else:
                    after = self.snapshot()
                    before = self.pending.pop(lookup_index, None)
                    self.last_snapshot = after
                    if before is not None and lookup_index in self.lookup_names \
                            and (before[0] != after[0]):
                        runs = []
                        for glyph_id, outputs in diff_snapshots(before, after, runs):
                            self.observed.add((self.lookup_names[lookup_index], glyph_id, outputs))
                        for before_run, after_run in runs:
                            self.split_observed(self.lookup_names[lookup_index], before_run, after_run)
            return True
        except Exception as error:
            raise RuntimeError(f"on_message failed: {error}") from error

    def split_observed(self, lookup_name, before_run, after_run):
        """Replace the first-glyph attribution of a multi-glyph run (diff_group) by its glyph-by-glyph split.

        HarfBuzz gives the outputs of a multiple substitution the cluster of its input; the grid's slots all
        come from the operator (PAD), so KDIV_EXPAND rewrites a run of slots inside one cluster. Only a run
        whose first-glyph attribution is no defined mapping is split (split_run); in main's fonts every such
        attribution is a defined mapping, so nothing changes there.

        Args:
            lookup_name: the top-level lookup.
            before_run: glyph IDs of the run before the lookup.
            after_run: glyph IDs after it.
        """
        try:
            defined_mappings = self.defined.get(lookup_name)
            if not defined_mappings or not self.glyph_order:
                return
            before_names = [self.glyph_order[glyph_id] for glyph_id in before_run]
            after_names = tuple(self.glyph_order[glyph_id] for glyph_id in after_run)
            if not self.split_known_first and (before_names[0], after_names) in defined_mappings:
                return
            pieces = split_run(before_names, after_names, defined_mappings)
            if pieces is None:
                return
            self.observed.discard((lookup_name, before_run[0], tuple(after_run)))
            self.observed.update((lookup_name, self.glyph_ids[glyph_name],
                                  tuple(self.glyph_ids[output] for output in outputs))
                                 for glyph_name, outputs in pieces)
        except Exception as error:
            raise RuntimeError(f"split_observed({lookup_name}) failed: {error}") from error

    def shape(self, uharfbuzz, font, text, features=None):
        """Shape one line with tracing; return (glyph ids, clusters) or None if shaping aborted.

        Args:
            uharfbuzz: the uharfbuzz module.
            font: uharfbuzz.Font.
            text: input line.
            features: feature settings (default: ss01 on).
        """
        try:
            buffer = uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            self.buffer = buffer
            self.last_snapshot = None
            self.pending = {}
            buffer.set_message_func(self.on_message)
            try:
                # ss01 on (D39): BEADS runs after every computing lookup and its rods decode as their
                # digits, so it observes the display lookup without changing anything else.
                uharfbuzz.shape(font, buffer, features or {constants.BEAD_FEATURE_TAG: True}, shapers=[HB_OT_SHAPER])
            except (MemoryError, RuntimeError):
                return None
            snapshot = self.snapshot()
            self.buffer = None
            return snapshot
        except Exception as error:
            raise RuntimeError(f"shape({text[:60]!r}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Lines and length pairs
# ---------------------------------------------------------------------------
def operator_families():
    """Return operator character -> family name."""
    try:
        names = {constants.OPERATOR_ADD: FAMILY_ADD, constants.OPERATOR_SUB: FAMILY_SUB,
                 constants.OPERATOR_MUL: FAMILY_MUL, constants.OPERATOR_DIV: FAMILY_DIV}
        return {character: names[operator] for operator, characters in constants.OPERATOR_CHARS.items()
                for character in characters}
    except Exception as error:
        raise RuntimeError(f"operator_families failed: {error}") from error


def collect_lines(style, arguments, max_digits, tier1_digits=None):
    """Return the (suite name, line) list for one style, sampling the big suites.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        arguments: parsed arguments.
        max_digits: N.
        tier1_digits: W1 of a tiered-rod build (adds its long-tier witnesses), or None (main).
    """
    try:
        harfbuzz_arguments = test_harfbuzz.parse_arguments(
            ["--style", style, "--exhaustive", "--cases-per-operator", str(arguments.cases_per_operator),
             "--seed", str(arguments.seed)])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        random_source = testlib.make_random_source(arguments.seed + 3)
        collected = []
        for suite_name, lines, _ in test_harfbuzz.build_suites(harfbuzz_arguments, max_digits, boundary):
            if suite_name not in ALWAYS_COMPLETE_SUITES and len(lines) > arguments.sample_limit:
                lines = random_source.sample(lines, arguments.sample_limit)
            collected.extend((suite_name, text) for text in lines)
        collected.extend((SUITE_REACH, text) for text in coverage_reach.reach_lines(
            max_digits, test_harfbuzz.sentinel_prefix(boundary), arguments.seed, tier1_digits))
        if getattr(max_digits, "div_path", None) == constants.DIV_PATH_SERIAL:
            # v4: the serial long-division path (no K grid): its model's witness lines (coverage_serial.py).
            collected.extend((coverage_serial.SUITE_SERIAL, text) for text in coverage_serial.serial_lines(
                test_harfbuzz.sentinel_prefix(boundary)))
        elif getattr(max_digits, "divisor", 1) > 1:
            collected.extend((coverage_div.SUITE_GRID, text) for text in coverage_div.grid_lines(
                max_digits, test_harfbuzz.sentinel_prefix(boundary)))
        if coverage_mul_register.register_build(max_digits):
            # v4 (D67): the register's witness lines (every reachable local state of every place).
            collected.extend((coverage_mul_register.SUITE_REGISTER, text) for text in coverage_mul_register.register_lines(
                max_digits, test_harfbuzz.sentinel_prefix(boundary)))
        return collected
    except Exception as error:
        raise RuntimeError(f"collect_lines failed: {error}") from error


def record_length_pairs(text, oracle, families, pairs):
    """Add the (len(A), len(B)) of every computed expression of a line to the family pair sets.

    Args:
        text: input line.
        oracle: testlib.Oracle.
        families: operator character -> family name.
        pairs: dict family -> set of (len(A), len(B)).
    """
    try:
        computed_ends = {end for end, _ in oracle.expressions(text)}
        if not computed_ends:
            return
        for match in testlib.CANDIDATE_PATTERN.finditer(text):
            # The tail of a decimal or of a chain (`5+2=` in `1.5+2=`, `2+3=` in `1+2+3=`, D-SYNTAX) is
            # not a two-operand integer expression: only whole A op B pairs count.
            if match.start() > 0 and text[match.start() - 1] in NOT_A_PAIR_BEFORE:
                continue
            if match.end() in computed_ends:
                pairs[families[match.group(2)]].add((len(match.group(1)), len(match.group(3))))
    except Exception as error:
        raise RuntimeError(f"record_length_pairs failed: {error}") from error


def split_run(before_names, after_names, defined_mappings):
    """Return the (glyph, outputs) mappings that turn before_names into after_names, glyph by glyph, each
    glyph either unchanged or replaced by one of its defined output sequences; None if there is no such split.

    Args:
        before_names: glyph names of the run before the lookup.
        after_names: glyph names after it.
        defined_mappings: the lookup's defined (glyph, outputs) set.
    """
    try:
        candidates = {}
        for glyph_name, outputs in defined_mappings:
            candidates.setdefault(glyph_name, []).append(outputs)

        def split_from(before_index, after_index):
            """Return the split of before_names[before_index:] onto after_names[after_index:], or None."""
            try:
                if before_index == len(before_names):
                    return [] if after_index == len(after_names) else None
                glyph_name = before_names[before_index]
                for outputs in [(glyph_name,)] + candidates.get(glyph_name, []):
                    if tuple(after_names[after_index:after_index + len(outputs)]) != outputs:
                        continue
                    rest = split_from(before_index + 1, after_index + len(outputs))
                    if rest is not None:
                        return ([] if outputs == (glyph_name,) else [(glyph_name, outputs)]) + rest
                return None
            except Exception as error:
                raise RuntimeError(f"split_from({before_index}, {after_index}) failed: {error}") from error

        return split_from(0, 0)
    except Exception as error:
        raise RuntimeError(f"split_run failed: {error}") from error


def missing_pairs(pairs, max_digits):
    """Return family -> sorted list of required (len(A), len(B)) pairs that never computed.

    Args:
        pairs: dict family -> set of observed pairs.
        max_digits: N.
    """
    try:
        missing = {}
        for family in FAMILY_ORDER:
            if family in FAMILIES_FULL_GRID:
                required = {(left, right) for left in range(1, max_digits + 1) for right in range(1, max_digits + 1)}
            else:
                required = {(left, right) for left in range(1, max_digits + 1)
                            for right in range(1, getattr(max_digits, "divisor", 1) + 1)}
            missing[family] = sorted(required - pairs[family])
        return missing
    except Exception as error:
        raise RuntimeError(f"missing_pairs failed: {error}") from error


# ---------------------------------------------------------------------------
# Per style run
# ---------------------------------------------------------------------------
def format_mapping(glyph_name, outputs):
    """Return a readable 'in -> out1,out2' string.

    Args:
        glyph_name: input glyph name.
        outputs: tuple of output glyph names.
    """
    try:
        return f"{glyph_name}{ARROW}{SEPARATOR.join(outputs)}"
    except Exception as error:
        raise RuntimeError(f"format_mapping failed: {error}") from error


def run_style(style, arguments):
    """Trace one style; return (report dict, exit failure flag).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        arguments: parsed arguments.
    """
    try:
        import uharfbuzz

        started = time.perf_counter()
        paths = constants.font_paths(style)
        max_digits, display_map = testlib.load_display_map(paths["display_map"])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        oracle = testlib.Oracle(max_digits, boundary)
        top_level, tier1_digits = testlib.build_options(paths["display_map"])
        lookup_names, defined, glyph_order = extract_program(paths["ttf"], top_level)
        with open(paths["ttf"], "rb") as font_file:
            font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        coverage_div.set_model_jobs(testpool.resolve_jobs(arguments.jobs))
        lines = collect_lines(style, arguments, max_digits, tier1_digits)
        observer = LookupObserver(lookup_names, glyph_order, defined)
        jobs = testpool.resolve_jobs(arguments.jobs)
        division_lines = [(suite_name, text) for suite_name, text in lines if test_harfbuzz.is_division_line(text)]
        if jobs <= 1:
            wrong, aborted, pairs = observe_lines(observer, uharfbuzz, font, glyph_order, display_map, oracle, lines)
            # D55: the ss02 remainder form (with ss01, so REMFORM_SPLIT's digit is also drawn by BEADS).
            remainder_wrong, remainder_aborted = observe_remainder_lines(
                observer, uharfbuzz, font, glyph_order, display_map, remainder_form_oracle(max_digits, boundary),
                division_lines)
        else:
            wrong, aborted, pairs, remainder_wrong, remainder_aborted = observe_lines_sharded(
                style, lookup_names, glyph_order, defined, lines, division_lines, observer, jobs)
        if observer.shape(uharfbuzz, font, CAPS_LINE, CAPS_FEATURES) is None:
            aborted += 1
        wrong += remainder_wrong
        aborted += remainder_aborted
        observed_named = {(name, glyph_order[glyph_id], tuple(glyph_order[out] for out in outputs))
                          for name, glyph_id, outputs in observer.observed}
        lookup_reports = {}
        total_defined = total_observed = 0
        total_unreachable = total_reachable_observed = total_reachable_unobserved = reach_failures = 0
        unreachable = coverage_unreachable.unreachable_mappings(max_digits, tier1_digits, defined)
        for name in top_level:
            identity = {mapping for mapping in defined[name] if mapping[1] == (mapping[0],)}
            real = defined[name] - identity
            seen = {(glyph, outputs) for lookup, glyph, outputs in observed_named if lookup == name}
            seen_real = seen & real
            seen_identity_style = seen - real
            unobserved = sorted(real - seen_real)
            unreachable_claims = unreachable.get(name, {})
            claimed = set(unreachable_claims)
            claimed_not_defined = sorted(claimed - real)
            claimed_but_observed = sorted(claimed & seen_real)
            reachable_unobserved = sorted(real - seen_real - claimed)
            reachable_defined = real - claimed
            total_defined += len(real)
            total_observed += len(seen_real)
            total_unreachable += len(claimed & real)
            total_reachable_observed += len(seen_real - claimed)
            total_reachable_unobserved += len(reachable_unobserved)
            reach_failures += len(claimed_not_defined) + len(claimed_but_observed) + len(reachable_unobserved)
            lookup_reports[name] = {
                "defined_non_identity": len(real), "identity_mappings": len(identity),
                "observed": len(seen_real), "fraction": round(len(seen_real) / len(real), 4) if real else None,
                "fired": bool(seen) or not real, "observed_not_in_program_extraction": len(seen_identity_style),
                "unobserved_examples": [format_mapping(glyph, outputs) for glyph, outputs in unobserved[:MAX_EXAMPLES]],
                "unobserved_all": [format_mapping(glyph, outputs) for glyph, outputs in unobserved],
                "unreachable": len(claimed & real),
                "reachable_defined": len(reachable_defined),
                "reachable_fraction": round(len(seen_real - claimed) / len(reachable_defined), 4)
                if reachable_defined else None,
                "unreachable_claimed_but_observed": [format_mapping(glyph, outputs)
                                                     for glyph, outputs in claimed_but_observed],
                "unreachable_claimed_but_not_defined": [format_mapping(glyph, outputs)
                                                        for glyph, outputs in claimed_not_defined],
                "reachable_but_unobserved": [format_mapping(glyph, outputs)
                                             for glyph, outputs in reachable_unobserved],
            }
        missing = missing_pairs(pairs, max_digits)
        never_fired = [name for name, entry in lookup_reports.items() if not entry["fired"]]
        report = {
            "style": style, "max_digits": max_digits, "lines": len(lines), "aborted_lines": aborted,
            "wrong_lines": len(wrong), "wrong_examples": wrong[:MAX_FAILURES_KEPT],
            "lookups": lookup_reports, "never_fired": never_fired,
            "overall_defined": total_defined, "overall_observed": total_observed,
            "overall_fraction": round(total_observed / total_defined, 4) if total_defined else None,
            "overall_unreachable": total_unreachable,
            "overall_reachable_defined": total_defined - total_unreachable,
            "overall_reachable_observed": total_reachable_observed,
            "overall_reachable_fraction": round(total_reachable_observed / (total_defined - total_unreachable), 4)
            if total_defined > total_unreachable else None,
            "reachability_failures": reach_failures,
            "length_pairs_observed": {family: sorted(pairs[family]) for family in FAMILY_ORDER},
            "length_pairs_missing": missing,
            "seconds": round(time.perf_counter() - started, 1),
        }
        failed = bool(never_fired or wrong or aborted or any(missing.values()) or reach_failures)
        return report, failed
    except Exception as error:
        raise RuntimeError(f"run_style({style}) failed: {error}") from error


def observe_lines(observer, uharfbuzz, font, glyph_order, display_map, oracle, lines):
    """Shape, trace and check (suite name, line) pairs in order; return (wrong lines, aborted count, length pairs).

    Args:
        observer: LookupObserver (collects the mappings that fired).
        uharfbuzz: the uharfbuzz module.
        font: uharfbuzz.Font.
        glyph_order: glyph names by glyph ID.
        display_map: display map of the font.
        oracle: testlib.Oracle.
        lines: list of (suite name, line).
    """
    try:
        families = operator_families()
        pairs = {family: set() for family in FAMILY_ORDER}
        wrong, aborted = [], 0
        for suite_name, text in lines:
            snapshot = observer.shape(uharfbuzz, font, text)
            if snapshot is None:
                aborted += 1
                continue
            glyph_ids, clusters = snapshot
            actual = testlib.decode_glyphs([glyph_order[glyph_id] for glyph_id in glyph_ids], clusters, text,
                                           display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if actual != expected:
                wrong.append({"suite": suite_name, "input": text, "expected": expected, "actual": actual})
            else:
                record_length_pairs(text, oracle, families, pairs)
        return wrong, aborted, pairs
    except Exception as error:
        raise RuntimeError(f"observe_lines failed: {error}") from error


def remainder_form_oracle(max_digits, boundary):
    """Return the ss02 remainder-form Oracle (D55) of a style.

    Args:
        max_digits: operand width of the font.
        boundary: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        return testlib.Oracle(max_digits, boundary, division_form=constants.DIVISION_FORM_REMAINDER)
    except Exception as error:
        raise RuntimeError(f"remainder_form_oracle failed: {error}") from error


def observe_remainder_lines(observer, uharfbuzz, font, glyph_order, display_map, remainder_oracle, lines):
    """Shape, trace and check division lines with ss01 + ss02 on (D55); return (wrong lines, aborted count).

    Args:
        observer: LookupObserver (collects the mappings that fired).
        uharfbuzz: the uharfbuzz module.
        font: uharfbuzz.Font.
        glyph_order: glyph names by glyph ID.
        display_map: display map of the font.
        remainder_oracle: from remainder_form_oracle.
        lines: list of (suite name, division line).
    """
    try:
        wrong, aborted = [], 0
        for suite_name, text in lines:
            snapshot = observer.shape(uharfbuzz, font, text, REMAINDER_FORM_FEATURES)
            if snapshot is None:
                aborted += 1
                continue
            glyph_ids, clusters = snapshot
            actual = testlib.decode_glyphs([glyph_order[glyph_id] for glyph_id in glyph_ids], clusters, text,
                                           display_map, mark_results=True)
            expected = remainder_oracle.render(text, mark_results=True)
            if actual != expected:
                wrong.append({"suite": f"{suite_name} ss02", "input": text, "expected": expected, "actual": actual})
        return wrong, aborted
    except Exception as error:
        raise RuntimeError(f"observe_remainder_lines failed: {error}") from error


# Per-worker state of the sharded observation (filled by _init_observer_worker in each spawned worker).
_OBSERVER_WORKER = {}


def _init_observer_worker(style, lookup_names, glyph_order, defined):
    """Open this worker's own uharfbuzz font, display map and oracle (testpool initializer).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        lookup_names: dict lookup index -> top-level lookup name.
        glyph_order: glyph names by glyph ID.
        defined: {lookup name: defined mappings}.
    """
    try:
        import uharfbuzz

        paths = constants.font_paths(style)
        max_digits, display_map = testlib.load_display_map(paths["display_map"])
        with open(paths["ttf"], "rb") as font_file:
            _OBSERVER_WORKER["font"] = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        _OBSERVER_WORKER["uharfbuzz"] = uharfbuzz
        _OBSERVER_WORKER["lookup_names"] = lookup_names
        _OBSERVER_WORKER["glyph_order"] = glyph_order
        _OBSERVER_WORKER["defined"] = defined
        _OBSERVER_WORKER["display_map"] = display_map
        _OBSERVER_WORKER["oracle"] = testlib.Oracle(max_digits, test_harfbuzz.STYLE_BOUNDARY[style])
        _OBSERVER_WORKER["remainder_oracle"] = remainder_form_oracle(max_digits, test_harfbuzz.STYLE_BOUNDARY[style])
    except Exception as error:
        raise RuntimeError(f"_init_observer_worker failed: {error}") from error


def _observe_chunk(task):
    """Run observe_lines (or, for ss02, observe_remainder_lines) on one contiguous chunk in a worker.

    Returns (wrong, aborted, length pairs or None, observed mappings).

    Args:
        task: (remainder form, list of (suite name, line)).
    """
    try:
        remainder_form, lines = task
        observer = LookupObserver(_OBSERVER_WORKER["lookup_names"], _OBSERVER_WORKER["glyph_order"],
                                  _OBSERVER_WORKER["defined"])
        if remainder_form:
            wrong, aborted = observe_remainder_lines(
                observer, _OBSERVER_WORKER["uharfbuzz"], _OBSERVER_WORKER["font"], _OBSERVER_WORKER["glyph_order"],
                _OBSERVER_WORKER["display_map"], _OBSERVER_WORKER["remainder_oracle"], lines)
            return wrong, aborted, None, observer.observed
        wrong, aborted, pairs = observe_lines(observer, _OBSERVER_WORKER["uharfbuzz"], _OBSERVER_WORKER["font"],
                                              _OBSERVER_WORKER["glyph_order"], _OBSERVER_WORKER["display_map"],
                                              _OBSERVER_WORKER["oracle"], lines)
        return wrong, aborted, pairs, observer.observed
    except Exception as error:
        raise RuntimeError(f"_observe_chunk failed: {error}") from error


def observe_lines_sharded(style, lookup_names, glyph_order, defined, lines, division_lines, observer, jobs):
    """Return observe_lines(lines) + observe_remainder_lines(division_lines) computed by ``jobs`` workers.

    Returns (wrong, aborted, pairs, remainder wrong, remainder aborted). Both runs are cut into contiguous
    chunks of one task list. Wrong lines are concatenated in chunk order (the sequential order); aborted
    counts add up; length pairs and the observed mappings (added to ``observer.observed``) are sets, so
    their union does not depend on the order.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        lookup_names: dict lookup index -> top-level lookup name.
        glyph_order: glyph names by glyph ID.
        defined: {lookup name: defined mappings} (LookupObserver splits multi-glyph runs with it).
        lines: list of (suite name, line).
        division_lines: list of (suite name, division line), checked again with ss01 + ss02 (D55).
        observer: the LookupObserver of run_style.
        jobs: worker count.
    """
    try:
        pairs = {family: set() for family in FAMILY_ORDER}
        wrong, aborted, remainder_wrong, remainder_aborted = [], 0, [], 0
        tasks = ([(False, chunk) for chunk in testpool.split_chunks(lines, jobs)]
                 + [(True, chunk) for chunk in testpool.split_chunks(division_lines, jobs)])
        for chunk_wrong, chunk_aborted, chunk_pairs, observed in testpool.map_ordered(
                _observe_chunk, tasks, jobs, _init_observer_worker, (style, lookup_names, glyph_order, defined)):
            observer.observed |= observed
            if chunk_pairs is None:
                remainder_wrong.extend(chunk_wrong)
                remainder_aborted += chunk_aborted
                continue
            wrong.extend(chunk_wrong)
            aborted += chunk_aborted
            for family, family_pairs in chunk_pairs.items():
                pairs[family] |= family_pairs
        return wrong, aborted, pairs, remainder_wrong, remainder_aborted
    except Exception as error:
        raise RuntimeError(f"observe_lines_sharded failed: {error}") from error


def print_summary(report):
    """Print a compact table for one style.

    Args:
        report: the report dict of run_style.
    """
    try:
        print(f"[{report['style']}] {report['lines']} lines, {report['wrong_lines']} wrong, "
              f"{report['aborted_lines']} aborted, {report['seconds']}s")
        print(f"  {'lookup':10s} {'defined':>8s} {'observed':>9s} {'fraction':>9s} {'identity':>9s} "
              f"{'unreach.':>9s} {'reachable':>10s}")
        for name, entry in report["lookups"].items():
            fraction = "-" if entry["fraction"] is None else f"{entry['fraction']:.3f}"
            reachable = "-" if entry["reachable_fraction"] is None else f"{entry['reachable_fraction']:.3f}"
            print(f"  {name:10s} {entry['defined_non_identity']:8d} {entry['observed']:9d} {fraction:>9s} "
                  f"{entry['identity_mappings']:9d} {entry['unreachable']:9d} {reachable:>10s}"
                  f"{'' if entry['fired'] else '  NEVER FIRED'}")
            for key in ("unreachable_claimed_but_observed", "unreachable_claimed_but_not_defined",
                        "reachable_but_unobserved"):
                if entry[key]:
                    print(f"    {key.upper()} ({len(entry[key])}): {', '.join(entry[key][:MAX_EXAMPLES])}")
        print(f"  overall {report['overall_observed']}/{report['overall_defined']} = {report['overall_fraction']}")
        print(f"  reachable coverage {report['overall_reachable_observed']}/{report['overall_reachable_defined']} = "
              f"{report['overall_reachable_fraction']} ({report['overall_unreachable']} mappings proven unreachable, "
              f"{report['reachability_failures']} reachability failures)")
        for family in FAMILY_ORDER:
            print(f"  length pairs {family}: {len(report['length_pairs_observed'][family])} observed, "
                  f"{len(report['length_pairs_missing'][family])} required pairs missing")
    except Exception as error:
        raise RuntimeError(f"print_summary failed: {error}") from error


def main(argv=None):
    """Run the tracer for the requested styles; return the process exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        styles = [constants.STYLE_REGULAR, constants.STYLE_STRICT] if arguments.style == STYLE_BOTH \
            else [arguments.style]
        any_failed = False
        os.makedirs(constants.REPORTS_DIR, exist_ok=True)
        for style in styles:
            report, failed = run_style(style, arguments)
            any_failed = any_failed or failed
            report_path = os.path.join(constants.REPORTS_DIR, REPORT_TEMPLATE.format(style=style))
            with open(report_path, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=1, ensure_ascii=False)
            print_summary(report)
            print(f"  -> {report_path}")
        return 1 if any_failed else 0
    except Exception as error:
        raise RuntimeError(f"test_coverage main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
