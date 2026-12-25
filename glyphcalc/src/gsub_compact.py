"""GSUB compaction after feaLib (v3-compact, research/v3-compact.md): fewer subtables, same shaping.

Every transformation here is meant to leave every shaping result identical, on every engine, aborts
included. Each one is a rewrite of the compiled lookups that keeps the rule order an engine sees for
every glyph:

* ``merge_reverse_chain``: Type 8 (reverse chaining single substitution) subtables with the SAME
  backtrack and lookahead coverage sequences and disjoint input coverages become one subtable. A rule
  moves earlier only past subtables whose input coverage does not meet its own, so for every glyph the
  first subtable that can match it is unchanged. An engine checks a Type 8 subtable's input coverage
  before its context, so the context of a merged rule is matched exactly as often as before.
* ``merge_chain_format3``: a run of Type 6 format 3 subtables (one rule each) becomes one format 2
  (class-based) subtable when, in each role (backtrack, input, lookahead), every coverage the rules use
  is either equal to or disjoint from every other. Each distinct coverage becomes one class (class 0
  stays unused), so a glyph is in class c exactly when it is in that coverage; the rules of one first
  input class keep their order. HarfBuzz walks a format 2 rule set on its own fast path, so this one is
  measured separately for op-budget identity (it may move an abort by a few ops on 15.2).

* ``merge_nested_singles`` (v4-merge80, research/v4-merge80.md): single-subtable Type 1 / Type 2 lookups
  that no feature runs (nested helpers) and whose input domains are pairwise disjoint become one lookup;
  every call is repointed. A nested call acts at one glyph position, and at every call site that glyph is
  inside the helper's own domain, so the union writes the same glyph at the same position.
* ``merge_reverse_union``: two Type 8 subtables with the same mapping and contexts equal except at one
  position become one subtable whose coverage at that position is the union, when every subtable between
  them has an input coverage that does not meet theirs (so no glyph changes its first matching subtable).

The default build does not call this module (``build_font.py --compact-gsub``), so the shipped fonts
stay byte-identical until a transformation is proven behaviour-identical.
"""

import collections

from fontTools.ttLib.tables import otTables

SINGLE_TYPE = 1
MULTIPLE_TYPE = 2
CONTEXT_TYPE = 5
REVERSE_CHAIN_TYPE = 8
CHAIN_CONTEXT_TYPE = 6
CHAIN_FORMAT_CLASSES = 2
CHAIN_FORMAT_COVERAGES = 3
MERGE_REVERSE = "reverse_chain"
MERGE_CHAIN = "chain_format3_to_format2"
MERGE_NESTED = "nested_single_union"
MERGE_UNION = "reverse_chain_union"
MERGE_KINDS_V3 = (MERGE_REVERSE, MERGE_CHAIN)
MERGE_KINDS = (MERGE_REVERSE, MERGE_CHAIN, MERGE_NESTED, MERGE_UNION)
UNION_MIN_SUBTABLES = 5
COVERAGE_SIDES = ("BacktrackCoverage", "LookAheadCoverage")
UNUSED_CLASS = 0


def coverage_key(coverage):
    """Return a hashable key of a Coverage table: its glyph names in order.

    Args:
        coverage: an otTables.Coverage.
    """
    try:
        return tuple(coverage.glyphs)
    except Exception as error:
        raise RuntimeError(f"coverage_key failed: {error}") from error


def reverse_context_key(subtable):
    """Return (backtrack coverage keys, lookahead coverage keys) of a Type 8 subtable.

    Args:
        subtable: an otTables.ReverseChainSingleSubst.
    """
    try:
        backtrack = tuple(coverage_key(coverage) for coverage in subtable.BacktrackCoverage)
        lookahead = tuple(coverage_key(coverage) for coverage in subtable.LookAheadCoverage)
        return backtrack, lookahead
    except Exception as error:
        raise RuntimeError(f"reverse_context_key failed: {error}") from error


def reverse_mapping(subtable):
    """Return {input glyph: substitute} of a Type 8 subtable.

    Args:
        subtable: an otTables.ReverseChainSingleSubst.
    """
    try:
        return dict(zip(subtable.Coverage.glyphs, subtable.Substitute))
    except Exception as error:
        raise RuntimeError(f"reverse_mapping failed: {error}") from error


def merge_reverse_chain(subtables, glyph_order_index):
    """Return the Type 8 subtables with every safe same-context merge applied (a new list).

    A subtable joins the latest earlier group that has its context, provided no group between them (and
    not that group itself) covers one of its input glyphs; otherwise it starts a group of its own.

    Args:
        subtables: the lookup's ReverseChainSingleSubst subtables, in order.
        glyph_order_index: {glyph name: glyph ID}, to keep each merged coverage sorted.
    """
    try:
        groups = []  # [context key, {input: substitute}, first subtable]
        for subtable in subtables:
            context = reverse_context_key(subtable)
            mapping = reverse_mapping(subtable)
            inputs = set(mapping)
            target = None
            for group in reversed(groups):
                group_inputs = set(group[1])
                if group[0] == context and not group_inputs & inputs:
                    target = group
                    break
                if group_inputs & inputs:
                    break
            if target is None:
                groups.append([context, dict(mapping), subtable])
            else:
                target[1].update(mapping)
        merged = []
        for _context, mapping, first in groups:
            subtable = otTables.ReverseChainSingleSubst()
            subtable.Format = 1
            ordered = sorted(mapping, key=lambda glyph: glyph_order_index[glyph])
            coverage = otTables.Coverage()
            coverage.glyphs = ordered
            subtable.Coverage = coverage
            subtable.BacktrackCoverage = list(first.BacktrackCoverage)
            subtable.BacktrackGlyphCount = len(subtable.BacktrackCoverage)
            subtable.LookAheadCoverage = list(first.LookAheadCoverage)
            subtable.LookAheadGlyphCount = len(subtable.LookAheadCoverage)
            subtable.Substitute = [mapping[glyph] for glyph in ordered]
            subtable.GlyphCount = len(ordered)
            merged.append(subtable)
        return merged
    except Exception as error:
        raise RuntimeError(f"merge_reverse_chain failed: {error}") from error


def assign_classes(coverage_sets):
    """Return {coverage key: class} if the sets are pairwise equal or disjoint, else None.

    Args:
        coverage_sets: list of coverage keys (tuples of glyph names) used in one role.
    """
    try:
        classes = {}
        owner = {}
        for key in coverage_sets:
            if key in classes:
                continue
            for glyph in key:
                if glyph in owner:
                    return None
            classes[key] = len(classes) + 1
            for glyph in key:
                owner[glyph] = key
        return classes
    except Exception as error:
        raise RuntimeError(f"assign_classes failed: {error}") from error


def build_class_def(classes):
    """Return an otTables.ClassDef for {coverage key: class}.

    Args:
        classes: from assign_classes.
    """
    try:
        class_def = otTables.ClassDef()
        class_def.classDefs = {glyph: number for key, number in classes.items() for glyph in key}
        return class_def
    except Exception as error:
        raise RuntimeError(f"build_class_def failed: {error}") from error


def chain_format2_from_run(run, glyph_order_index):
    """Return one ChainContextSubst format 2 subtable equal to a run of format 3 subtables, or None.

    Args:
        run: list of ChainContextSubst format 3 subtables (one rule each), in lookup order.
        glyph_order_index: {glyph name: glyph ID}.
    """
    try:
        backtrack_keys = [coverage_key(coverage) for subtable in run for coverage in subtable.BacktrackCoverage]
        input_keys = [coverage_key(coverage) for subtable in run for coverage in subtable.InputCoverage]
        lookahead_keys = [coverage_key(coverage) for subtable in run for coverage in subtable.LookAheadCoverage]
        backtrack_classes = assign_classes(backtrack_keys)
        input_classes = assign_classes(input_keys)
        lookahead_classes = assign_classes(lookahead_keys)
        if backtrack_classes is None or input_classes is None or lookahead_classes is None:
            return None
        rules_by_class = {}
        first_glyphs = set()
        for subtable in run:
            first_key = coverage_key(subtable.InputCoverage[0])
            first_glyphs.update(first_key)
            rule = otTables.ChainSubClassRule()
            rule.Backtrack = [backtrack_classes[coverage_key(coverage)] for coverage in subtable.BacktrackCoverage]
            rule.BacktrackGlyphCount = len(rule.Backtrack)
            rule.Input = [input_classes[coverage_key(coverage)] for coverage in subtable.InputCoverage[1:]]
            rule.InputGlyphCount = len(subtable.InputCoverage)
            rule.LookAhead = [lookahead_classes[coverage_key(coverage)] for coverage in subtable.LookAheadCoverage]
            rule.LookAheadGlyphCount = len(rule.LookAhead)
            rule.SubstLookupRecord = list(subtable.SubstLookupRecord)
            rule.SubstCount = len(rule.SubstLookupRecord)
            rules_by_class.setdefault(input_classes[first_key], []).append(rule)
        merged = otTables.ChainContextSubst()
        merged.Format = CHAIN_FORMAT_CLASSES
        coverage = otTables.Coverage()
        coverage.glyphs = sorted(first_glyphs, key=lambda glyph: glyph_order_index[glyph])
        merged.Coverage = coverage
        merged.BacktrackClassDef = build_class_def(backtrack_classes)
        merged.InputClassDef = build_class_def(input_classes)
        merged.LookAheadClassDef = build_class_def(lookahead_classes)
        class_sets = []
        for class_number in range(max(input_classes.values()) + 1):
            rules = rules_by_class.get(class_number)
            if not rules:
                class_sets.append(None)
                continue
            class_set = otTables.ChainSubClassSet()
            class_set.ChainSubClassRule = rules
            class_set.ChainSubClassRuleCount = len(rules)
            class_sets.append(class_set)
        merged.ChainSubClassSet = class_sets
        merged.ChainSubClassSetCount = len(class_sets)
        return merged
    except Exception as error:
        raise RuntimeError(f"chain_format2_from_run failed: {error}") from error


def run_has_classes(run):
    """Return True if a run of format 3 subtables can be one format 2 subtable (classes in every role).

    Args:
        run: list of ChainContextSubst format 3 subtables.
    """
    try:
        for attribute in ("BacktrackCoverage", "InputCoverage", "LookAheadCoverage"):
            keys = [coverage_key(coverage) for subtable in run for coverage in getattr(subtable, attribute)]
            if assign_classes(keys) is None:
                return False
        return True
    except Exception as error:
        raise RuntimeError(f"run_has_classes failed: {error}") from error


def merge_chain_format3(subtables, glyph_order_index):
    """Return the Type 6 subtables with consecutive format 3 subtables merged into format 2 where valid.

    Greedy: a run grows while its coverages still form classes in every role, then it is merged.

    Args:
        subtables: the lookup's ChainContextSubst subtables, in order.
        glyph_order_index: {glyph name: glyph ID}.
    """
    try:
        result = []
        run = []

        def flush():
            """Append the pending run, merged when that is valid and saves a subtable."""
            try:
                if len(run) > 1:
                    merged = chain_format2_from_run(run, glyph_order_index)
                    if merged is not None:
                        result.append(merged)
                        run.clear()
                        return
                result.extend(run)
                run.clear()
            except Exception as inner_error:
                raise RuntimeError(f"flush failed: {inner_error}") from inner_error

        for subtable in subtables:
            if subtable.Format == CHAIN_FORMAT_COVERAGES:
                if run and not run_has_classes(run + [subtable]):
                    flush()
                run.append(subtable)
            else:
                flush()
                result.append(subtable)
        flush()
        return result
    except Exception as error:
        raise RuntimeError(f"merge_chain_format3 failed: {error}") from error


def substitution_records(subtable):
    """Return every SubstLookupRecord object of a Type 5 / Type 6 subtable (any format), else [].

    Args:
        subtable: an otTables subtable.
    """
    try:
        records = []
        if getattr(subtable, "Format", 0) == CHAIN_FORMAT_COVERAGES:
            return list(getattr(subtable, "SubstLookupRecord", []))
        for attribute in ("ChainSubRuleSet", "ChainSubClassSet", "SubRuleSet", "SubClassSet"):
            for rule_set in getattr(subtable, attribute, None) or []:
                if rule_set is None:
                    continue
                for rule_attribute in ("ChainSubRule", "ChainSubClassRule", "SubRule", "SubClassRule"):
                    for rule in getattr(rule_set, rule_attribute, None) or []:
                        records.extend(rule.SubstLookupRecord)
        return records
    except Exception as error:
        raise RuntimeError(f"substitution_records failed: {error}") from error


def merge_nested_singles(font):
    """Merge disjoint single-subtable nested Type 1 / Type 2 lookups in place; return lookups removed.

    A candidate is in no feature, has one subtable of type 1 or 2 and lookup flag 0. Candidates of one
    type are grouped greedily (largest domain first) so that the domains in a group are pairwise
    disjoint; each group's mappings go to its lowest-index lookup, the others are removed and every call
    (Type 5 / Type 6 records) and feature entry is repointed.

    Args:
        font: TTFont with a compiled GSUB (lookups not yet wrapped in Extension).
    """
    try:
        table = font["GSUB"].table
        lookups = table.LookupList.Lookup
        in_feature = {index for record in table.FeatureList.FeatureRecord
                      for index in record.Feature.LookupListIndex}
        candidates = collections.defaultdict(list)
        for index, lookup in enumerate(lookups):
            if index in in_feature or len(lookup.SubTable) != 1 or lookup.LookupFlag != 0:
                continue
            if lookup.LookupType in (SINGLE_TYPE, MULTIPLE_TYPE):
                candidates[lookup.LookupType].append(index)
        redirect = {}
        for lookup_type in sorted(candidates):
            domains = {index: set(lookups[index].SubTable[0].mapping) for index in candidates[lookup_type]}
            groups = []
            for index in sorted(candidates[lookup_type], key=lambda item: (-len(domains[item]), item)):
                for group in groups:
                    if all(not domains[index] & domains[other] for other in group):
                        group.append(index)
                        break
                else:
                    groups.append([index])
            for group in groups:
                if len(group) < 2:
                    continue
                head = min(group)
                head_subtable = lookups[head].SubTable[0]
                head_subtable.mapping = dict(head_subtable.mapping)
                for index in group:
                    if index != head:
                        head_subtable.mapping.update(lookups[index].SubTable[0].mapping)
                        redirect[index] = head
        if not redirect:
            return 0
        keep = [index for index in range(len(lookups)) if index not in redirect]
        new_index = {old: position for position, old in enumerate(keep)}
        for old, head in redirect.items():
            new_index[old] = new_index[head]
        for lookup in lookups:
            for subtable in lookup.SubTable:
                if lookup.LookupType in (CONTEXT_TYPE, CHAIN_CONTEXT_TYPE):
                    for record in substitution_records(subtable):
                        record.LookupListIndex = new_index[record.LookupListIndex]
        for record in table.FeatureList.FeatureRecord:
            record.Feature.LookupListIndex = [new_index[index] for index in record.Feature.LookupListIndex]
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)
        table.LookupList.Lookup = [lookups[index] for index in keep]
        table.LookupList.LookupCount = len(keep)
        return len(redirect)
    except Exception as error:
        raise RuntimeError(f"merge_nested_singles failed: {error}") from error


def reverse_signature(subtable, side, position):
    """Return the hashable (mapping, backtrack, lookahead) of a Type 8 subtable with one position blanked.

    Args:
        subtable: an otTables.ReverseChainSingleSubst.
        side: "BacktrackCoverage" or "LookAheadCoverage".
        position: index in that side's coverage list that is left out (None).
    """
    try:
        backtrack = [coverage_key(coverage) for coverage in subtable.BacktrackCoverage]
        lookahead = [coverage_key(coverage) for coverage in subtable.LookAheadCoverage]
        (backtrack if side == COVERAGE_SIDES[0] else lookahead)[position] = None
        mapping = tuple(zip(subtable.Coverage.glyphs, subtable.Substitute))
        return mapping, tuple(backtrack), tuple(lookahead)
    except Exception as error:
        raise RuntimeError(f"reverse_signature failed: {error}") from error


def union_one_pair(subtables, glyph_order_index):
    """Merge the first mergeable pair of Type 8 subtables in place (list); return True if one merged.

    Two subtables qualify when they have the same mapping and contexts equal except at one position,
    and every subtable between them has inputs disjoint from theirs. The survivor keeps its place and
    gets a new coverage object (coverage objects may be shared) holding the union at that position.

    Args:
        subtables: list of ReverseChainSingleSubst, in lookup order (modified).
        glyph_order_index: {glyph name: glyph ID}.
    """
    try:
        for side in COVERAGE_SIDES:
            width = max(len(getattr(subtable, side)) for subtable in subtables)
            for position in range(width):
                signatures = collections.defaultdict(list)
                for index, subtable in enumerate(subtables):
                    if position < len(getattr(subtable, side)):
                        signatures[reverse_signature(subtable, side, position)].append(index)
                for indexes in signatures.values():
                    if len(indexes) < 2:
                        continue
                    first, second = indexes[0], indexes[1]
                    inputs = set(subtables[first].Coverage.glyphs)
                    between = range(first + 1, second)
                    if any(inputs & set(subtables[index].Coverage.glyphs) for index in between):
                        continue
                    survivor, removed = subtables[first], subtables[second]
                    joined = sorted(set(getattr(survivor, side)[position].glyphs)
                                    | set(getattr(removed, side)[position].glyphs),
                                    key=lambda glyph: glyph_order_index[glyph])
                    coverage = otTables.Coverage()
                    coverage.glyphs = joined
                    coverages = list(getattr(survivor, side))
                    coverages[position] = coverage
                    setattr(survivor, side, coverages)
                    del subtables[second]
                    return True
        return False
    except Exception as error:
        raise RuntimeError(f"union_one_pair failed: {error}") from error


def merge_reverse_union(subtables, glyph_order_index):
    """Return the Type 8 subtables with every one-position union merge applied (a new list).

    Args:
        subtables: the lookup's ReverseChainSingleSubst subtables, in order.
        glyph_order_index: {glyph name: glyph ID}.
    """
    try:
        result = list(subtables)
        while union_one_pair(result, glyph_order_index):
            pass
        return result
    except Exception as error:
        raise RuntimeError(f"merge_reverse_union failed: {error}") from error


def compact_gsub(font, kinds=MERGE_KINDS):
    """Apply the chosen merges to every (unwrapped) GSUB lookup in place; return {kind: subtables saved}.

    Must run before wrap_lookups_in_extension (it reads each lookup's own type).

    Args:
        font: TTFont with a compiled GSUB.
        kinds: subset of MERGE_KINDS.
    """
    try:
        glyph_order_index = {name: index for index, name in enumerate(font.getGlyphOrder())}
        saved = dict.fromkeys(kinds, 0)
        for lookup in font["GSUB"].table.LookupList.Lookup:
            before = len(lookup.SubTable)
            if lookup.LookupType == REVERSE_CHAIN_TYPE and MERGE_REVERSE in kinds:
                lookup.SubTable = merge_reverse_chain(lookup.SubTable, glyph_order_index)
                saved[MERGE_REVERSE] += before - len(lookup.SubTable)
            elif lookup.LookupType == CHAIN_CONTEXT_TYPE and MERGE_CHAIN in kinds:
                lookup.SubTable = merge_chain_format3(lookup.SubTable, glyph_order_index)
                saved[MERGE_CHAIN] += before - len(lookup.SubTable)
            lookup.SubTableCount = len(lookup.SubTable)
        if MERGE_UNION in kinds:
            for lookup in font["GSUB"].table.LookupList.Lookup:
                if lookup.LookupType == REVERSE_CHAIN_TYPE and len(lookup.SubTable) >= UNION_MIN_SUBTABLES:
                    before = len(lookup.SubTable)
                    lookup.SubTable = merge_reverse_union(lookup.SubTable, glyph_order_index)
                    lookup.SubTableCount = len(lookup.SubTable)
                    saved[MERGE_UNION] += before - len(lookup.SubTable)
        if MERGE_NESTED in kinds:
            saved[MERGE_NESTED] = merge_nested_singles(font)
        return saved
    except Exception as error:
        raise RuntimeError(f"compact_gsub failed: {error}") from error
