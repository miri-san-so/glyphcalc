"""Shared helpers of the independent review of the v3 + / - proof (research/v3-proof-review.md).

The review never edits research/artifacts/v3/proof. It imports that package from a directory given
on the command line (so the same code can run against the v2.0 branch or a v2.1 checkout) and
adds, in this file only:

- ReachableFontModel: the author's FontModel, but it reads only the lookups reachable from the
  rlig feature (directly or through SubstLookupRecords). v2.1 added a Type 4 (ligature) lookup
  under the off-by-default ss02 feature, which the author's eager loader refuses to read. A lookup
  outside that set is replaced by a sentinel that raises if anything ever applies it, so the
  change cannot hide an unmodelled lookup that rlig actually uses.
- check_cell_partitions: the invariant the author's comparison relies on but never checks: in
  every final path, the guards of each cell are pairwise disjoint and their union is the path guard.
"""

import importlib
import os
import sys

REVIEW_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROOF_DIR = os.path.join(os.path.dirname(REVIEW_DIR), "proof")
LOOKUP_EXTENSION = 7
FEATURE_RLIG = "rlig"
UNREACHABLE_KIND = "unreachable"


def load_proof_package(proof_dir):
    """Put ``proof_dir`` first on sys.path and return the (gsub_model, mdd, spec, prove_addsub) modules.

    Args:
        proof_dir: directory holding the author's proof code.
    """
    try:
        absolute = os.path.abspath(proof_dir)
        if not os.path.isfile(os.path.join(absolute, "gsub_model.py")):
            raise FileNotFoundError(f"no gsub_model.py in {absolute}")
        if absolute in sys.path:
            sys.path.remove(absolute)
        sys.path.insert(0, absolute)
        modules = [importlib.import_module(name) for name in ("gsub_model", "mdd", "spec", "prove_addsub")]
        for module in modules:
            if not os.path.abspath(module.__file__).startswith(absolute):
                raise ImportError(f"{module.__name__} came from {module.__file__}, not {absolute}")
        return tuple(modules)
    except Exception as error:
        raise RuntimeError(f"load_proof_package({proof_dir}) failed: {error}") from error


def raw_subtables(raw_lookup):
    """Return the subtables of a fontTools lookup with Type 7 extensions unwrapped.

    Args:
        raw_lookup: fontTools Lookup.
    """
    try:
        if raw_lookup.LookupType == LOOKUP_EXTENSION:
            return [raw.ExtSubTable for raw in raw_lookup.SubTable]
        return list(raw_lookup.SubTable)
    except Exception as error:
        raise RuntimeError(f"raw_subtables failed: {error}") from error


def nested_lookup_indices(subtable):
    """Return every LookupListIndex a (chain) context subtable references, in any format.

    Args:
        subtable: fontTools subtable.
    """
    try:
        found = set()
        holders = [subtable]
        for set_name, rule_name in (("ChainSubClassSet", "ChainSubClassRule"), ("ChainSubRuleSet", "ChainSubRule"),
                                    ("SubClassSet", "SubClassRule"), ("SubRuleSet", "SubRule")):
            for rule_set in getattr(subtable, set_name, None) or []:
                if rule_set is not None:
                    holders.extend(getattr(rule_set, rule_name, None) or [])
        for holder in holders:
            for record in getattr(holder, "SubstLookupRecord", None) or []:
                found.add(record.LookupListIndex)
        return found
    except Exception as error:
        raise RuntimeError(f"nested_lookup_indices failed: {error}") from error


def reachable_lookups(ttf_path, feature_tag=FEATURE_RLIG):
    """Return the set of lookup indices reachable from ``feature_tag`` in any script / language.

    Args:
        ttf_path: font path.
        feature_tag: feature tag.
    """
    try:
        from fontTools.ttLib import TTFont

        gsub = TTFont(ttf_path)["GSUB"].table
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
            for subtable in raw_subtables(gsub.LookupList.Lookup[index]):
                pending.update(nested_lookup_indices(subtable) - reachable)
        return reachable
    except Exception as error:
        raise RuntimeError(f"reachable_lookups({ttf_path}) failed: {error}") from error


class UnreachableSubtables:
    """A sentinel subtable list: any attempt to use it raises."""

    def __init__(self, index):
        """Remember which lookup this stands for.

        Args:
            index: lookup index.
        """
        try:
            self.index = index
        except Exception as error:
            raise RuntimeError(f"UnreachableSubtables init failed: {error}") from error

    def __iter__(self):
        """Raise: an unreachable lookup was applied after all."""
        try:
            raise RuntimeError(f"lookup {self.index} was treated as unreachable but is being applied")
        except Exception as error:
            raise RuntimeError(f"UnreachableSubtables.__iter__ failed: {error}") from error

    def __len__(self):
        """Raise: an unreachable lookup was inspected."""
        try:
            raise RuntimeError(f"lookup {self.index} was treated as unreachable but is being inspected")
        except Exception as error:
            raise RuntimeError(f"UnreachableSubtables.__len__ failed: {error}") from error


def reachable_model_class(gsub_model):
    """Return a FontModel subclass that reads only the lookups reachable from rlig.

    Args:
        gsub_model: the author's gsub_model module.
    """
    try:
        class ReachableFontModel(gsub_model.FontModel):
            """The author's model, loading only rlig-reachable lookups (others raise if applied)."""

            def __init__(self, ttf_path):
                """Compute the reachable set, then load as the author does.

                Args:
                    ttf_path: font path.
                """
                try:
                    self.reachable = reachable_lookups(ttf_path)
                    super().__init__(ttf_path)
                    if set(self.feature_lookups) - self.reachable:
                        raise ValueError("an rlig lookup is missing from the reachable set")
                except Exception as error:
                    raise RuntimeError(f"ReachableFontModel({ttf_path}) failed: {error}") from error

            def read_lookup(self, index, raw_lookup):
                """Read a reachable lookup normally; replace any other by a raising sentinel.

                Args:
                    index: lookup index.
                    raw_lookup: fontTools Lookup.
                """
                try:
                    if index in self.reachable:
                        return super().read_lookup(index, raw_lookup)
                    return gsub_model.Lookup(index, UNREACHABLE_KIND, raw_lookup.LookupFlag, None,
                                             UnreachableSubtables(index))
                except Exception as error:
                    raise RuntimeError(f"ReachableFontModel.read_lookup({index}) failed: {error}") from error

        return ReachableFontModel
    except Exception as error:
        raise RuntimeError(f"reachable_model_class failed: {error}") from error


def check_cell_partitions(manager, paths, false_node):
    """Return the number of cells whose guards are not a partition of their path guard.

    Args:
        manager: MddManager.
        paths: final paths of one shape.
        false_node: the FALSE node id.
    """
    try:
        broken = 0
        for path in paths:
            for cell in path.cells:
                union = false_node
                for guard in cell.values():
                    if manager.conjunction(union, guard) != false_node:
                        broken += 1
                        break
                    union = manager.disjunction(union, guard)
                else:
                    if manager.conjunction(union, path.guard) != path.guard:
                        broken += 1
        return broken
    except Exception as error:
        raise RuntimeError(f"check_cell_partitions failed: {error}") from error
