"""Test 6b: sanitizer limits that silently drop the whole GSUB.

(a) HB_SANITIZE_MAX_SUBTABLES (0x4000): total lookup subtables visited across the LookupList.
(b) HB_SANITIZE_MAX_OPS_FACTOR (64 x table bytes): aliasing one big subtable many times.
"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from hbtest import (shape_cli, glyph_string, make_single_subtable, make_lookup, build_font_programmatic)

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"


def subtable_count_case(lookup_count, subtables_per_lookup):
    """Build lookups with several distinct tiny subtables each; report whether GSUB still applies.

    Args:
        lookup_count: number of lookups in the feature.
        subtables_per_lookup: subtables in each lookup.

    Returns:
        shaped glyph string for 'a'.
    """
    try:
        glyph_names = ["a", "b"] + [f"z{index}" for index in range(subtables_per_lookup)]
        cmap = {ord("a"): "a"}
        lookups = []
        for lookup_number in range(lookup_count):
            subtables = [make_single_subtable({f"z{index}": f"z{(index + lookup_number) % subtables_per_lookup}"})
                         for index in range(subtables_per_lookup - 1)]
            subtables.append(make_single_subtable({"a": "b"} if lookup_number == lookup_count - 1 else {"b": "b"}))
            lookups.append(make_lookup(1, subtables, use_extension=False))
        path = f"{FONT_DIR}/t6b_subtables_{lookup_count}x{subtables_per_lookup}.ttf"
        build_font_programmatic(glyph_names, cmap, lookups, list(range(lookup_count)), path)
        return glyph_string(shape_cli(path, "a"))
    except Exception as error:
        return f"build error {error}"


def alias_budget_case(alias_count, mapping_size):
    """Alias one big Type 1 lookup alias_count times; report whether GSUB still applies.

    Args:
        alias_count: how many LookupList entries point at the same Lookup body.
        mapping_size: glyph count in the single-substitution mapping (controls subtable bytes).

    Returns:
        (shaped glyph string, GSUB bytes)
    """
    try:
        filler = [f"g{index}" for index in range(mapping_size)]
        glyph_names = ["a", "b"] + filler
        cmap = {ord("a"): "a"}
        # Non-constant delta forces SingleSubst Format 2 (substitute array) so bytes ~ 2*mapping_size.
        mapping = {name: filler[(index * 7 + 3) % mapping_size] for index, name in enumerate(filler)}
        mapping["a"] = "b"
        mapping["b"] = "a"
        shared = make_lookup(1, [make_single_subtable(mapping)], use_extension=False)
        path = f"{FONT_DIR}/t6b_alias_{alias_count}x{mapping_size}.ttf"
        stats = build_font_programmatic(glyph_names, cmap, [shared] * alias_count, list(range(alias_count)), path)
        return glyph_string(shape_cli(path, "a")), stats["file_size"]
    except Exception as error:
        return f"build error {error}", 0


print("(a) total subtable count")
for lookup_count, per_lookup in [(1000, 16), (1023, 16), (1024, 16), (1100, 16), (16383, 1), (16384, 1)]:
    print(f"  {lookup_count} lookups x {per_lookup} subtables = {lookup_count * per_lookup}: 'a' -> "
          f"{subtable_count_case(lookup_count, per_lookup)}")
print("(b) aliasing one Lookup body (alias count odd -> a should end as b)")
for alias_count, mapping_size in [(63, 1000), (65, 1000), (129, 1000), (255, 1000), (1001, 10), (4001, 10), (12001, 10)]:
    shaped, size = alias_budget_case(alias_count, mapping_size)
    print(f"  {alias_count} aliases of a ~{2 * mapping_size}-byte subtable (font {size} B): 'a' -> {shaped}")
