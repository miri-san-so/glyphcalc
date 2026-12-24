"""Executable, symbolic model of HarfBuzz GSUB application, read from a compiled font.

The model is an interpreter for the binary GSUB / GDEF tables (read with fontTools), not for the
feature file, so it sees exactly what HarfBuzz sees: compiled subtable formats, coverage tables,
class definitions, lookup flags, extension wrappers and the lookup order of the rlig feature.

Semantics modelled (HarfBuzz 15.0 hb-ot-layout.cc apply_forward / apply_backward,
hb-ot-layout-gsubgpos.hh; research/01 and research/05 §1.2):

- Top-level lookups of the rlig feature run in lookup-index order, each one pass over the buffer.
- A forward pass (types 1, 2, 3, 6) builds an output buffer left to right. At each glyph that the
  lookup flags do not skip, the subtables are tried in order and the first one that applies wins;
  otherwise the glyph is copied. Type 6 backtrack reads the OUTPUT buffer (glyphs this pass has
  already rewritten); lookahead reads the INPUT buffer (not yet processed). After a context match
  the nested lookups run at their input positions and the cursor moves past the input.
- A Type 8 pass runs in place, right to left: backtrack reads unprocessed glyphs (left), lookahead
  reads glyphs this pass has already rewritten (right). Type 8 is never applied as a nested lookup.
- Context matching skips every glyph the lookup flags ignore (IgnoreBaseGlyphs / IgnoreLigatures /
  IgnoreMarks via the GDEF glyph class; MarkAttachmentType and UseMarkFilteringSet for marks), in
  backtrack, input and lookahead alike. A non-skipped glyph that does not match ends the match.
- Format 2 classes: a glyph absent from a ClassDef has class 0 (HarfBuzz get_class).
- Nested lookups (from a Type 6 SubstLookupRecord) apply their subtables directly to the glyph at
  the record's position, with no glyph-property check (HarfBuzz apply_recurse_func). Type 1, 2 and
  3 nested lookups are supported; anything else raises (it does not occur in GlyphCalc).
- Type 3 under a feature value of 1 selects alternate index 0.

Not modelled (out of scope, see research/v3-proof.md §5): the max_ops / max_len budgets and aborts,
unsafe-to-break flags (no glyph effect), Unicode normalisation and default-ignorable handling
(the proven slice contains neither), Type 4 / 5 lookups (absent from the rlig program).

Only the lookups the rlig feature can reach (directly, or through SubstLookupRecords of reachable
lookups, in any script) are read. Every other lookup (for example the Type 4 ligatures v2.1 put
under the off-by-default ss02) is loaded as an UNREACHABLE stub, and applying or nesting a stub
raises. So an unmodelled lookup can never be skipped silently: it is either unreachable from the
program that runs, or the run fails.

Symbolic representation. A buffer is a list of CELLS; a cell is a dict glyph id -> MDD guard (the
set of digit assignments under which that position holds that glyph), guards pairwise disjoint.
A PATH is (path guard, cells). A decision that changes the LAYOUT (how many glyphs an outcome
writes) and differs between assignments splits the path; a decision that only changes which glyph
a position holds is merged into the cell. Context matching over cells whose skip status differs
between assignments is exact: matching is a dynamic programme over (position, matched elements)
carrying guards, so no path split is needed for it.
"""

import json

from fontTools.ttLib import TTFont

import proof_constants as pc
import constants  # noqa: E402  (glyphcalc/src, put on sys.path by proof_constants)
import mdd

FALSE = mdd.FALSE
TRUE = mdd.TRUE


class Matcher:
    """A set of glyph ids, or the complement of one (class 0 of a format 2 ClassDef)."""

    __slots__ = ("members", "negated")

    def __init__(self, members, negated=False):
        """Create a matcher.

        Args:
            members: frozenset of glyph ids.
            negated: True to match every glyph NOT in members.
        """
        try:
            self.members = members
            self.negated = negated
        except Exception as error:
            raise RuntimeError(f"Matcher init failed: {error}") from error

    def contains(self, glyph_id):
        """Return True if the matcher accepts ``glyph_id``.

        Args:
            glyph_id: glyph id.
        """
        try:
            return (glyph_id in self.members) != self.negated
        except Exception as error:
            raise RuntimeError(f"Matcher.contains failed: {error}") from error


class ContextRule:
    """One chain-context rule: backtrack (nearest first), input after the first glyph, lookahead."""

    __slots__ = ("backtrack", "input_rest", "lookahead", "records", "rule_id")

    def __init__(self, backtrack, input_rest, lookahead, records, rule_id):
        """Create a rule.

        Args:
            backtrack: list of Matcher, nearest glyph first.
            input_rest: list of Matcher for input glyphs 2.. (empty in GlyphCalc).
            lookahead: list of Matcher, nearest glyph first.
            records: list of (sequence index, lookup index).
            rule_id: unique id (cache key).
        """
        try:
            self.backtrack = backtrack
            self.input_rest = input_rest
            self.lookahead = lookahead
            self.records = records
            self.rule_id = rule_id
        except Exception as error:
            raise RuntimeError(f"ContextRule init failed: {error}") from error


class Subtable:
    """A normalised subtable: kind plus the data that kind needs."""

    __slots__ = ("kind", "mapping", "coverage", "rules_by_glyph", "rules_by_class", "input_classes",
                 "backtrack", "lookahead", "substitutes", "format_number")

    def __init__(self, kind):
        """Create an empty subtable of one lookup type.

        Args:
            kind: lookup type (LOOKUP_* in proof_constants).
        """
        try:
            self.kind = kind
            self.mapping = None
            self.coverage = None
            self.rules_by_glyph = None
            self.rules_by_class = None
            self.input_classes = None
            self.backtrack = None
            self.lookahead = None
            self.substitutes = None
            self.format_number = None
        except Exception as error:
            raise RuntimeError(f"Subtable init failed: {error}") from error

    def candidate_rules(self, glyph_id):
        """Return the context rules to try, in order, when the first input glyph is ``glyph_id``.

        Args:
            glyph_id: glyph id.
        """
        try:
            if glyph_id not in self.coverage:
                return ()
            if self.format_number == 2:
                return self.rules_by_class.get(self.input_classes.get(glyph_id, 0), ())
            return self.rules_by_glyph.get(glyph_id, ())
        except Exception as error:
            raise RuntimeError(f"candidate_rules failed: {error}") from error


class Lookup:
    """A normalised lookup: type, flags, subtables."""

    __slots__ = ("index", "kind", "flag", "mark_set", "subtables")

    def __init__(self, index, kind, flag, mark_set, subtables):
        """Create a lookup.

        Args:
            index: lookup index.
            kind: lookup type after unwrapping extensions.
            flag: LookupFlag.
            mark_set: frozenset of glyph ids of the mark filtering set, or None.
            subtables: list of Subtable.
        """
        try:
            self.index = index
            self.kind = kind
            self.flag = flag
            self.mark_set = mark_set
            self.subtables = subtables
        except Exception as error:
            raise RuntimeError(f"Lookup init failed: {error}") from error


class Path:
    """One symbolic buffer: a path guard and its cells."""

    __slots__ = ("guard", "cells")

    def __init__(self, guard, cells):
        """Create a path.

        Args:
            guard: MDD node: the assignments this path describes.
            cells: list of dict glyph id -> guard.
        """
        try:
            self.guard = guard
            self.cells = cells
        except Exception as error:
            raise RuntimeError(f"Path init failed: {error}") from error


class FontModel:
    """The GSUB program of one compiled font, ready to be run on symbolic buffers."""

    def __init__(self, ttf_path, display_path=None):
        """Load and normalise the GSUB and GDEF tables.

        Args:
            ttf_path: path of the compiled TTF.
            display_path: path of its display map; its "top_level_lookups" key (v3.0: tiered or single-frame
                pipeline of that very font) names the rlig lookups. None or a map without the key falls back
                to the single-frame list of v2 (constants.top_level_lookups(None)).
        """
        try:
            self.ttf_path = ttf_path
            self.top_level_names = self.read_top_level_names(display_path)
            font = TTFont(ttf_path)
            # v3.1 (D62): the shipped fonts carry short `uXXXX.<n>` post names, so the internal names come from
            # the glyph-ID map beside the font (or in glyphcalc/build). GSUB refers to glyphs by ID, so renaming
            # the glyph order before any table is decompiled changes nothing the model runs.
            id_names = constants.load_glyph_id_names(ttf_path)
            if id_names is not None:
                if len(id_names) != font["maxp"].numGlyphs:
                    raise ValueError(f"glyph-ID map has {len(id_names)} names for {font['maxp'].numGlyphs} glyphs")
                font.setGlyphOrder(list(id_names))
            self.glyph_order = font.getGlyphOrder()
            self.glyph_ids = {name: glyph_id for glyph_id, name in enumerate(self.glyph_order)}
            self.internal_names = [constants.internal_glyph_name(name) for name in self.glyph_order]
            self.internal_ids = {name: glyph_id for glyph_id, name in enumerate(self.internal_names)}
            self.cmap = {code: self.glyph_ids[name] for code, name in font.getBestCmap().items()}
            self.glyph_props, self.mark_sets = self.read_gdef(font)
            gsub = font["GSUB"].table
            self.class_cache = {}
            self.rule_counter = 0
            self.feature_lookups = self.read_feature_lookups(gsub, pc.FEATURE_RLIG)
            self.reachable = self.reachable_lookup_indices(gsub, pc.FEATURE_RLIG)
            if set(self.feature_lookups) - self.reachable:
                raise ValueError("an rlig lookup is missing from the reachable set")
            self.lookups = [self.read_lookup(index, lookup) if index in self.reachable
                            else Lookup(index, pc.LOOKUP_KIND_UNREACHABLE, lookup.LookupFlag, None, [])
                            for index, lookup in enumerate(gsub.LookupList.Lookup)]
            self.skip_cache = {}
        except Exception as error:
            raise RuntimeError(f"FontModel({ttf_path}) failed: {error}") from error

    # ------------------------------------------------------------------ loading
    def read_gdef(self, font):
        """Return (glyph props per glyph id, list of mark filtering sets) from GDEF.

        Args:
            font: TTFont.
        """
        try:
            props = [0] * len(self.glyph_order)
            mark_sets = []
            if "GDEF" not in font:
                return props, mark_sets
            gdef = font["GDEF"].table
            class_defs = gdef.GlyphClassDef.classDefs if gdef.GlyphClassDef else {}
            attach_defs = gdef.MarkAttachClassDef.classDefs if getattr(gdef, "MarkAttachClassDef", None) else {}
            for name, glyph_class in class_defs.items():
                glyph_id = self.glyph_ids[name]
                value = pc.GLYPH_PROPS_OF_CLASS.get(glyph_class, 0)
                if glyph_class == pc.GDEF_CLASS_MARK:
                    value |= attach_defs.get(name, 0) << pc.LOOKUP_FLAG_MARK_ATTACHMENT_SHIFT
                props[glyph_id] = value
            glyph_sets = getattr(gdef, "MarkGlyphSetsDef", None)
            if glyph_sets is not None:
                for coverage in glyph_sets.Coverage:
                    mark_sets.append(frozenset(self.glyph_ids[name] for name in coverage.glyphs))
            return props, mark_sets
        except Exception as error:
            raise RuntimeError(f"read_gdef failed: {error}") from error

    def coverage_set(self, coverage):
        """Return the frozenset of glyph ids of a Coverage table (cached by content).

        Args:
            coverage: fontTools Coverage.
        """
        try:
            key = ("coverage", tuple(coverage.glyphs))
            cached = self.class_cache.get(key)
            if cached is None:
                cached = Matcher(frozenset(self.glyph_ids[name] for name in coverage.glyphs))
                self.class_cache[key] = cached
            return cached
        except Exception as error:
            raise RuntimeError(f"coverage_set failed: {error}") from error

    def class_matcher(self, class_def, class_value):
        """Return the Matcher of one class of a ClassDef (class 0 = every glyph not in the ClassDef).

        Args:
            class_def: fontTools ClassDef (or None).
            class_value: class number.
        """
        try:
            definitions = class_def.classDefs if class_def is not None else {}
            key = ("class", id(class_def), class_value)
            cached = self.class_cache.get(key)
            if cached is None:
                if class_value == 0:
                    members = frozenset(self.glyph_ids[name] for name, value in definitions.items() if value != 0)
                    cached = Matcher(members, negated=True)
                else:
                    members = frozenset(self.glyph_ids[name] for name, value in definitions.items()
                                        if value == class_value)
                    cached = Matcher(members)
                self.class_cache[key] = cached
            return cached
        except Exception as error:
            raise RuntimeError(f"class_matcher failed: {error}") from error

    def next_rule_id(self):
        """Return a fresh rule id."""
        try:
            self.rule_counter += 1
            return self.rule_counter
        except Exception as error:
            raise RuntimeError(f"next_rule_id failed: {error}") from error

    def records_of(self, rule_or_subtable):
        """Return the (sequence index, lookup index) list of a rule or format 3 subtable.

        Args:
            rule_or_subtable: fontTools object with SubstLookupRecord.
        """
        try:
            records = getattr(rule_or_subtable, "SubstLookupRecord", None) or []
            return [(record.SequenceIndex, record.LookupListIndex) for record in records]
        except Exception as error:
            raise RuntimeError(f"records_of failed: {error}") from error

    def read_chain_context(self, raw):
        """Normalise a ChainContextSubst subtable (formats 1, 2, 3).

        Args:
            raw: fontTools ChainContextSubst.
        """
        try:
            subtable = Subtable(pc.LOOKUP_CHAIN_CONTEXT)
            subtable.format_number = raw.Format
            if raw.Format == 3:
                input_coverages = [self.coverage_set(coverage) for coverage in raw.InputCoverage]
                subtable.coverage = input_coverages[0].members
                rule = ContextRule([self.coverage_set(coverage) for coverage in raw.BacktrackCoverage],
                                   input_coverages[1:],
                                   [self.coverage_set(coverage) for coverage in raw.LookAheadCoverage],
                                   self.records_of(raw), self.next_rule_id())
                subtable.rules_by_glyph = {glyph_id: (rule,) for glyph_id in subtable.coverage}
            elif raw.Format == 2:
                subtable.coverage = self.coverage_set(raw.Coverage).members
                subtable.input_classes = {self.glyph_ids[name]: value
                                          for name, value in (raw.InputClassDef.classDefs.items()
                                                              if raw.InputClassDef else ())}
                subtable.rules_by_class = {}
                for class_value, class_set in enumerate(raw.ChainSubClassSet or []):
                    if class_set is None:
                        continue
                    rules = []
                    for raw_rule in class_set.ChainSubClassRule:
                        rules.append(ContextRule(
                            [self.class_matcher(raw.BacktrackClassDef, value) for value in raw_rule.Backtrack],
                            [self.class_matcher(raw.InputClassDef, value) for value in raw_rule.Input],
                            [self.class_matcher(raw.LookAheadClassDef, value) for value in raw_rule.LookAhead],
                            self.records_of(raw_rule), self.next_rule_id()))
                    subtable.rules_by_class[class_value] = tuple(rules)
            elif raw.Format == 1:
                coverage_glyphs = raw.Coverage.glyphs
                subtable.coverage = frozenset(self.glyph_ids[name] for name in coverage_glyphs)
                subtable.rules_by_glyph = {}
                for coverage_index, rule_set in enumerate(raw.ChainSubRuleSet or []):
                    if rule_set is None:
                        continue
                    rules = []
                    for raw_rule in rule_set.ChainSubRule:
                        rules.append(ContextRule(
                            [Matcher(frozenset([self.glyph_ids[name]])) for name in raw_rule.Backtrack],
                            [Matcher(frozenset([self.glyph_ids[name]])) for name in raw_rule.Input],
                            [Matcher(frozenset([self.glyph_ids[name]])) for name in raw_rule.LookAhead],
                            self.records_of(raw_rule), self.next_rule_id()))
                    subtable.rules_by_glyph[self.glyph_ids[coverage_glyphs[coverage_index]]] = tuple(rules)
            else:
                raise NotImplementedError(f"ChainContextSubst format {raw.Format}")
            return subtable
        except Exception as error:
            raise RuntimeError(f"read_chain_context failed: {error}") from error

    def read_subtable(self, kind, raw):
        """Normalise one subtable of a supported lookup type.

        Args:
            kind: lookup type (extension already unwrapped).
            raw: fontTools subtable.
        """
        try:
            if kind not in pc.SUPPORTED_LOOKUP_TYPES:
                raise NotImplementedError(f"lookup type {kind} is not modelled")
            if kind == pc.LOOKUP_SINGLE:
                subtable = Subtable(kind)
                subtable.mapping = {self.glyph_ids[source]: self.glyph_ids[target]
                                    for source, target in raw.mapping.items()}
                return subtable
            if kind == pc.LOOKUP_MULTIPLE:
                subtable = Subtable(kind)
                subtable.mapping = {self.glyph_ids[source]: tuple(self.glyph_ids[name] for name in targets)
                                    for source, targets in raw.mapping.items()}
                return subtable
            if kind == pc.LOOKUP_ALTERNATE:
                subtable = Subtable(kind)
                subtable.mapping = {self.glyph_ids[source]: tuple(self.glyph_ids[name] for name in targets)
                                    for source, targets in raw.alternates.items()}
                return subtable
            if kind == pc.LOOKUP_CHAIN_CONTEXT:
                return self.read_chain_context(raw)
            subtable = Subtable(kind)
            coverage_glyphs = raw.Coverage.glyphs
            subtable.coverage = {self.glyph_ids[name]: index for index, name in enumerate(coverage_glyphs)}
            subtable.backtrack = [self.coverage_set(coverage) for coverage in raw.BacktrackCoverage]
            subtable.lookahead = [self.coverage_set(coverage) for coverage in raw.LookAheadCoverage]
            subtable.substitutes = [self.glyph_ids[name] for name in raw.Substitute]
            return subtable
        except Exception as error:
            raise RuntimeError(f"read_subtable(type {kind}) failed: {error}") from error

    def nested_indices_of(self, raw_lookup):
        """Return every lookup index the SubstLookupRecords of one raw lookup reference (any format).

        Args:
            raw_lookup: fontTools Lookup (Type 7 extensions are unwrapped).
        """
        try:
            raw_subtables = list(raw_lookup.SubTable)
            if raw_lookup.LookupType == pc.LOOKUP_EXTENSION:
                raw_subtables = [raw.ExtSubTable for raw in raw_subtables]
            found = set()
            for raw in raw_subtables:
                holders = [raw]
                for set_name, rule_name in pc.RULE_SET_ATTRIBUTES:
                    for rule_set in getattr(raw, set_name, None) or []:
                        if rule_set is not None:
                            holders.extend(getattr(rule_set, rule_name, None) or [])
                for holder in holders:
                    found.update(lookup_index for _sequence, lookup_index in self.records_of(holder))
            return found
        except Exception as error:
            raise RuntimeError(f"nested_indices_of failed: {error}") from error

    def reachable_lookup_indices(self, gsub, feature_tag):
        """Return the lookup indices reachable from ``feature_tag`` (any script), following nested records.

        Args:
            gsub: fontTools GSUB table.
            feature_tag: e.g. 'rlig'.
        """
        try:
            pending = set()
            for record in gsub.FeatureList.FeatureRecord:
                if record.FeatureTag == feature_tag:
                    pending.update(record.Feature.LookupListIndex)
            reachable = set()
            while pending:
                index = pending.pop()
                if index in reachable:
                    continue
                reachable.add(index)
                pending.update(self.nested_indices_of(gsub.LookupList.Lookup[index]) - reachable)
            return reachable
        except Exception as error:
            raise RuntimeError(f"reachable_lookup_indices failed: {error}") from error

    def require_reachable(self, lookup):
        """Raise if ``lookup`` is an UNREACHABLE stub: the model never applies a lookup it did not read.

        Args:
            lookup: Lookup.
        """
        try:
            if lookup.kind == pc.LOOKUP_KIND_UNREACHABLE:
                raise RuntimeError(f"lookup {lookup.index} was loaded as unreachable from rlig but is being applied")
            return lookup
        except Exception as error:
            raise RuntimeError(f"require_reachable failed: {error}") from error

    def read_lookup(self, index, raw_lookup):
        """Normalise one lookup (unwrapping Type 7 extensions).

        Args:
            index: lookup index.
            raw_lookup: fontTools Lookup.
        """
        try:
            kind = raw_lookup.LookupType
            raw_subtables = list(raw_lookup.SubTable)
            if kind == pc.LOOKUP_EXTENSION:
                kinds = {raw.ExtensionLookupType for raw in raw_subtables}
                if len(kinds) != 1:
                    raise ValueError(f"lookup {index}: mixed extension types {kinds}")
                kind = kinds.pop()
                raw_subtables = [raw.ExtSubTable for raw in raw_subtables]
            flag = raw_lookup.LookupFlag
            mark_set = None
            if flag & pc.LOOKUP_FLAG_USE_MARK_FILTERING_SET:
                mark_set = self.mark_sets[raw_lookup.MarkFilteringSet]
            subtables = [self.read_subtable(kind, raw) for raw in raw_subtables]
            return Lookup(index, kind, flag, mark_set, subtables)
        except Exception as error:
            raise RuntimeError(f"read_lookup({index}) failed: {error}") from error

    def read_feature_lookups(self, gsub, feature_tag):
        """Return the sorted lookup indices of one feature under DFLT / default language system.

        Args:
            gsub: fontTools GSUB table.
            feature_tag: e.g. 'rlig'.
        """
        try:
            indices = set()
            for script_record in gsub.ScriptList.ScriptRecord:
                if script_record.ScriptTag != pc.SCRIPT_DEFAULT:
                    continue
                for feature_index in script_record.Script.DefaultLangSys.FeatureIndex:
                    record = gsub.FeatureList.FeatureRecord[feature_index]
                    if record.FeatureTag == feature_tag:
                        indices.update(record.Feature.LookupListIndex)
            return sorted(indices)
        except Exception as error:
            raise RuntimeError(f"read_feature_lookups failed: {error}") from error

    def read_top_level_names(self, display_path):
        """Return the top-level lookup names (LookupList order) of this font.

        Args:
            display_path: display map path or None.
        """
        try:
            if display_path is not None:
                with open(display_path, "r", encoding="utf-8") as display_file:
                    names = json.load(display_file).get(pc.KEY_TOP_LEVEL_LOOKUPS)
                if names:
                    return list(names)
            return list(constants.top_level_lookups(None))
        except Exception as error:
            raise RuntimeError(f"read_top_level_names({display_path}) failed: {error}") from error

    def pipeline_names(self):
        """Return {lookup index: pipeline name} of the rlig lookups (the font's own top_level_lookups order).

        feaLib numbers the top-level lookups in the order gsub_program defines them, which is the
        pipeline order, so the k-th rlig lookup index is the k-th non-display pipeline name.
        """
        try:
            # KDIV_FORM (v3.0 division grid) is display-only too: ss02, not rlig.
            display_names = constants.DISPLAY_LOOKUPS + constants.KDIV_DISPLAY_LOOKUPS
            names = [name for name in self.top_level_names if name not in display_names]
            if len(names) != len(self.feature_lookups):
                raise ValueError(f"{len(self.feature_lookups)} rlig lookups but {len(names)} pipeline names")
            return dict(zip(self.feature_lookups, names))
        except Exception as error:
            raise RuntimeError(f"pipeline_names failed: {error}") from error

    # ------------------------------------------------------------------ semantics helpers
    def is_skipped(self, glyph_id, lookup):
        """Return True if ``lookup``'s flags skip ``glyph_id`` (HarfBuzz check_glyph_property is False).

        Args:
            glyph_id: glyph id.
            lookup: Lookup.
        """
        try:
            key = (glyph_id, lookup.index)
            cached = self.skip_cache.get(key)
            if cached is not None:
                return cached
            props = self.glyph_props[glyph_id]
            flag = lookup.flag
            skipped = False
            if props & flag & pc.LOOKUP_FLAG_IGNORE_FLAGS:
                skipped = True
            elif props & pc.GLYPH_PROPS_MARK:
                if flag & pc.LOOKUP_FLAG_USE_MARK_FILTERING_SET:
                    skipped = glyph_id not in lookup.mark_set
                elif flag & pc.LOOKUP_FLAG_MARK_ATTACHMENT_TYPE:
                    skipped = (flag & pc.LOOKUP_FLAG_MARK_ATTACHMENT_TYPE) != (props & pc.LOOKUP_FLAG_MARK_ATTACHMENT_TYPE)
            self.skip_cache[key] = skipped
            return skipped
        except Exception as error:
            raise RuntimeError(f"is_skipped failed: {error}") from error

    def match_sequence(self, manager, cells, start, step, matchers, lookup):
        """Return the guard under which ``matchers`` match the cells from ``start`` in direction ``step``.

        Glyphs the lookup flags skip are stepped over; the first non-skipped glyph must match the next
        matcher. Exact for cells whose skip status depends on the digits (a DP over matched counts).

        Args:
            manager: MddManager.
            cells: list of cells.
            start: first position.
            step: +1 (lookahead) or -1 (backtrack).
            matchers: list of Matcher, nearest first.
            lookup: Lookup (its flags decide skipping).
        """
        try:
            needed = len(matchers)
            if needed == 0:
                return TRUE
            frontier = {0: TRUE}
            result = FALSE
            position = start
            cell_count = len(cells)
            while frontier and 0 <= position < cell_count:
                cell = cells[position]
                next_frontier = {}
                for matched, guard in frontier.items():
                    matcher = matchers[matched]
                    skip_guard = FALSE
                    hit_guard = FALSE
                    for glyph_id, glyph_guard in cell.items():
                        if self.is_skipped(glyph_id, lookup):
                            skip_guard = manager.disjunction(skip_guard, glyph_guard)
                        elif (glyph_id in matcher.members) != matcher.negated:
                            hit_guard = manager.disjunction(hit_guard, glyph_guard)
                    if skip_guard != FALSE:
                        stay = manager.conjunction(guard, skip_guard)
                        if stay != FALSE:
                            next_frontier[matched] = manager.disjunction(next_frontier.get(matched, FALSE), stay)
                    if hit_guard != FALSE:
                        advance = manager.conjunction(guard, hit_guard)
                        if advance != FALSE:
                            if matched + 1 == needed:
                                result = manager.disjunction(result, advance)
                            else:
                                next_frontier[matched + 1] = manager.disjunction(
                                    next_frontier.get(matched + 1, FALSE), advance)
                frontier = next_frontier
                position += step
            return result
        except Exception as error:
            raise RuntimeError(f"match_sequence failed: {error}") from error

    def apply_nested(self, lookup_index, glyph_id):
        """Return the glyph sequence a nested lookup writes for one glyph (unchanged if none applies).

        Args:
            lookup_index: index of the nested lookup.
            glyph_id: the glyph at the record's position.
        """
        try:
            lookup = self.require_reachable(self.lookups[lookup_index])
            for subtable in lookup.subtables:
                if subtable.kind == pc.LOOKUP_SINGLE:
                    if glyph_id in subtable.mapping:
                        return (subtable.mapping[glyph_id],)
                elif subtable.kind in (pc.LOOKUP_MULTIPLE, pc.LOOKUP_ALTERNATE):
                    if glyph_id in subtable.mapping:
                        sequence = subtable.mapping[glyph_id]
                        return sequence if subtable.kind == pc.LOOKUP_MULTIPLE else sequence[:1]
                elif subtable.kind == pc.LOOKUP_REVERSE_CHAIN:
                    return (glyph_id,)
                else:
                    raise NotImplementedError(f"nested lookup {lookup_index} of type {subtable.kind}")
            return (glyph_id,)
        except Exception as error:
            raise RuntimeError(f"apply_nested({lookup_index}) failed: {error}") from error

    def apply_records(self, records, glyph_id):
        """Return the glyph sequence written by a matched rule's nested lookups (input length 1).

        Args:
            records: list of (sequence index, lookup index).
            glyph_id: the matched input glyph.
        """
        try:
            current = (glyph_id,)
            for sequence_index, lookup_index in records:
                if sequence_index != 0 or len(current) != 1:
                    raise NotImplementedError("nested record outside a single input glyph")
                current = self.apply_nested(lookup_index, current[0])
            return current
        except Exception as error:
            raise RuntimeError(f"apply_records failed: {error}") from error

    # ------------------------------------------------------------------ passes
    def reverse_pass(self, manager, path, lookup):
        """Apply a Type 8 lookup in place, right to left.

        Args:
            manager: MddManager.
            path: Path (modified).
            lookup: Lookup of type 8.
        """
        try:
            cells = path.cells
            for position in range(len(cells) - 1, -1, -1):
                cell = cells[position]
                new_cell = {}
                context_cache = {}
                for glyph_id, guard in cell.items():
                    rest = guard
                    if not self.is_skipped(glyph_id, lookup):
                        for subtable_index, subtable in enumerate(lookup.subtables):
                            coverage_index = subtable.coverage.get(glyph_id)
                            if coverage_index is None:
                                continue
                            context = context_cache.get(subtable_index)
                            if context is None:
                                context = self.match_sequence(manager, cells, position - 1, -1, subtable.backtrack,
                                                              lookup)
                                if context != FALSE:
                                    context = manager.conjunction(context, self.match_sequence(
                                        manager, cells, position + 1, 1, subtable.lookahead, lookup))
                                context_cache[subtable_index] = context
                            hit = manager.conjunction(rest, context)
                            if hit != FALSE:
                                target = subtable.substitutes[coverage_index]
                                new_cell[target] = manager.disjunction(new_cell.get(target, FALSE), hit)
                                rest = manager.difference(rest, context)
                                if rest == FALSE:
                                    break
                    if rest != FALSE:
                        new_cell[glyph_id] = manager.disjunction(new_cell.get(glyph_id, FALSE), rest)
                cells[position] = new_cell
        except Exception as error:
            raise RuntimeError(f"reverse_pass(lookup {lookup.index}) failed: {error}") from error

    def position_outcomes(self, manager, lookup, output_cells, input_cells, position):
        """Return [(guard, written glyph tuple)] for one input position of a forward pass.

        Args:
            manager: MddManager.
            lookup: Lookup (type 1, 2, 3 or 6).
            output_cells: cells already written by this pass (backtrack context).
            input_cells: the input cells of this pass (lookahead context).
            position: index into input_cells.
        """
        try:
            outcomes = []
            context_cache = {}
            for glyph_id, guard in input_cells[position].items():
                rest = guard
                if not self.is_skipped(glyph_id, lookup):
                    for subtable in lookup.subtables:
                        if rest == FALSE:
                            break
                        if subtable.kind == pc.LOOKUP_CHAIN_CONTEXT:
                            for rule in subtable.candidate_rules(glyph_id):
                                if rule.input_rest:
                                    raise NotImplementedError("context input longer than one glyph")
                                context = context_cache.get(rule.rule_id)
                                if context is None:
                                    context = self.match_sequence(manager, output_cells, len(output_cells) - 1, -1,
                                                                  rule.backtrack, lookup)
                                    if context != FALSE:
                                        context = manager.conjunction(context, self.match_sequence(
                                            manager, input_cells, position + 1, 1, rule.lookahead, lookup))
                                    context_cache[rule.rule_id] = context
                                hit = manager.conjunction(rest, context)
                                if hit != FALSE:
                                    outcomes.append((hit, self.apply_records(rule.records, glyph_id)))
                                    rest = manager.difference(rest, context)
                                    if rest == FALSE:
                                        break
                        elif glyph_id in subtable.mapping:
                            written = subtable.mapping[glyph_id]
                            if subtable.kind == pc.LOOKUP_SINGLE:
                                written = (written,)
                            elif subtable.kind == pc.LOOKUP_ALTERNATE:
                                written = written[:1]
                            outcomes.append((rest, written))
                            rest = FALSE
                if rest != FALSE:
                    outcomes.append((rest, (glyph_id,)))
            return outcomes
        except Exception as error:
            raise RuntimeError(f"position_outcomes(lookup {lookup.index}, {position}) failed: {error}") from error

    def restrict_cells(self, manager, cells, guard):
        """Return a copy of ``cells`` with every guard conjoined with ``guard``.

        Args:
            manager: MddManager.
            cells: list of cells.
            guard: MDD node.
        """
        try:
            restricted = []
            for cell in cells:
                new_cell = {}
                for glyph_id, glyph_guard in cell.items():
                    joint = manager.conjunction(glyph_guard, guard)
                    if joint != FALSE:
                        new_cell[glyph_id] = joint
                if not new_cell:
                    raise ValueError("a cell lost every glyph under a path guard (inconsistent path)")
                restricted.append(new_cell)
            return restricted
        except Exception as error:
            raise RuntimeError(f"restrict_cells failed: {error}") from error

    def forward_pass(self, manager, path, lookup):
        """Apply a forward lookup (types 1, 2, 3, 6); return the resulting paths (split on layout).

        Args:
            manager: MddManager.
            path: Path.
            lookup: Lookup.
        """
        try:
            finished = []
            work = [(path.guard, [], path.cells, 0)]
            while work:
                guard, output_cells, input_cells, position = work.pop()
                while position < len(input_cells):
                    outcomes = self.position_outcomes(manager, lookup, output_cells, input_cells, position)
                    groups = {}
                    for outcome_guard, written in outcomes:
                        groups.setdefault(len(written), []).append((outcome_guard, written))
                    if len(groups) == 1:
                        written_length, members = next(iter(groups.items()))
                        for offset in range(written_length):
                            new_cell = {}
                            for outcome_guard, written in members:
                                glyph_id = written[offset]
                                new_cell[glyph_id] = manager.disjunction(new_cell.get(glyph_id, FALSE), outcome_guard)
                            output_cells.append(new_cell)
                        position += 1
                        continue
                    for written_length, members in groups.items():
                        group_guard = manager.disjunction_all(outcome_guard for outcome_guard, _written in members)
                        branch_output = self.restrict_cells(manager, output_cells, group_guard)
                        for offset in range(written_length):
                            new_cell = {}
                            for outcome_guard, written in members:
                                glyph_id = written[offset]
                                new_cell[glyph_id] = manager.disjunction(new_cell.get(glyph_id, FALSE), outcome_guard)
                            branch_output.append(new_cell)
                        branch_input = self.restrict_cells(manager, input_cells, group_guard)
                        work.append((group_guard, branch_output, branch_input, position + 1))
                    break
                else:
                    finished.append(Path(guard, output_cells))
            return finished
        except Exception as error:
            raise RuntimeError(f"forward_pass(lookup {lookup.index}) failed: {error}") from error

    def apply_lookup(self, manager, paths, lookup_index):
        """Apply one top-level lookup to every path; return the new paths.

        Args:
            manager: MddManager.
            paths: list of Path.
            lookup_index: index of the lookup.
        """
        try:
            lookup = self.require_reachable(self.lookups[lookup_index])
            if lookup.kind == pc.LOOKUP_REVERSE_CHAIN:
                for path in paths:
                    self.reverse_pass(manager, path, lookup)
                return paths
            next_paths = []
            for path in paths:
                next_paths.extend(self.forward_pass(manager, path, lookup))
            return next_paths
        except Exception as error:
            raise RuntimeError(f"apply_lookup({lookup_index}) failed: {error}") from error

    def shape_symbolic(self, manager, items, observer=None):
        """Run every rlig lookup on a symbolic line; return the final paths.

        Args:
            manager: MddManager.
            items: list of characters (str) or digit-variable levels (int).
            observer: optional callable(lookup_index, paths) called after every top-level lookup.
        """
        try:
            cells = []
            for item in items:
                if isinstance(item, int):
                    cells.append({self.cmap[ord(pc.DIGIT_CHARS[digit])]: manager.variable_equals(item, digit)
                                  for digit in range(pc.RADIX)})
                else:
                    cells.append({self.cmap[ord(item)]: TRUE})
            paths = [Path(TRUE, cells)]
            for lookup_index in self.feature_lookups:
                paths = self.apply_lookup(manager, paths, lookup_index)
                if observer is not None:
                    observer(lookup_index, paths)
            return paths
        except Exception as error:
            raise RuntimeError(f"shape_symbolic failed: {error}") from error

    def shape_concrete(self, text, observer=None):
        """Run the model on a concrete line; return its glyph ids (one path, all guards TRUE).

        Args:
            text: the line (every character must be in the cmap).
            observer: optional callable(lookup_index, glyph id list) after every top-level lookup.
        """
        try:
            manager = mdd.MddManager(0)

            def concrete_observer(lookup_index, paths):
                """Forward the single concrete path to ``observer``.

                Args:
                    lookup_index: lookup just applied.
                    paths: list of Path.
                """
                try:
                    observer(lookup_index, self.concrete_glyphs(paths))
                except Exception as error:
                    raise RuntimeError(f"concrete_observer failed: {error}") from error

            paths = self.shape_symbolic(manager, list(text), concrete_observer if observer else None)
            return self.concrete_glyphs(paths)
        except Exception as error:
            raise RuntimeError(f"shape_concrete({text[:40]!r}) failed: {error}") from error

    def concrete_glyphs(self, paths):
        """Return the glyph ids of a single concrete path.

        Args:
            paths: list holding one Path whose cells each hold one glyph.
        """
        try:
            if len(paths) != 1:
                raise ValueError(f"a concrete line produced {len(paths)} paths")
            glyphs = []
            for cell in paths[0].cells:
                if len(cell) != 1:
                    raise ValueError("a concrete cell holds several glyphs")
                glyphs.append(next(iter(cell)))
            return glyphs
        except Exception as error:
            raise RuntimeError(f"concrete_glyphs failed: {error}") from error

    def evaluate_paths(self, manager, paths, assignment):
        """Return the glyph ids the symbolic result gives for one concrete digit assignment.

        Args:
            manager: MddManager.
            paths: final paths of shape_symbolic.
            assignment: digit value per variable level.
        """
        try:
            for path in paths:
                if not manager.evaluate(path.guard, assignment):
                    continue
                glyphs = []
                for cell in path.cells:
                    chosen = [glyph_id for glyph_id, guard in cell.items() if manager.evaluate(guard, assignment)]
                    if len(chosen) != 1:
                        raise ValueError(f"cell resolves to {len(chosen)} glyphs")
                    glyphs.append(chosen[0])
                return glyphs
            raise ValueError("no path covers the assignment")
        except Exception as error:
            raise RuntimeError(f"evaluate_paths failed: {error}") from error
