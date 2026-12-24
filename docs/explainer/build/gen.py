#!/usr/bin/env python3
"""Generate data.json for the GlyphCalc explainer (read-only use of the repo)."""
import json
import os

import part_abort
import part_pipeline
import part_rest
import part_tiers
import proof_figs
from common import DISPLAY_ONLY, FONT, FONT_ROOT, LOOKUPS, WORK, constants
from fontTools.ttLib import TTFont

OUT = os.path.join(WORK, "data.json")
EXPLAINER_FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
STYLES = ("Regular", "Strict")
FLAG_NAMES = ((0x2, "IgnoreBaseGlyphs"), (0x4, "IgnoreLigatures"), (0x8, "IgnoreMarks"),
              (0x10, "UseMarkFilteringSet"))
STATS_KEYS = ("glyph_count", "lookup_count_total", "lookup_count_top_level", "subtable_count", "gsub_bytes",
              "woff2_bytes", "worst_growth_ratio_addsub", "growth_ratio_div_shortest", "tier1_digits",
              "addsub_digits", "max_digits", "div_digits", "fraction_digits", "rule_count_total",
              "lookup_types_inside_extension", "longest_context")


def lookup_info():
    """Return {lookup name: [type, flags, rules]} for every rlig lookup of the Regular font, read from the
    compiled GSUB (type behind the Extension wrapper, LookupFlag) and the build's stats.json (rule counts).
    """
    try:
        font = TTFont(FONT)
        table = font["GSUB"].table
        rlig = [record.Feature.LookupListIndex for record in table.FeatureList.FeatureRecord
                if record.FeatureTag == "rlig"][0]
        with open(os.path.join(FONT_ROOT, "build", "GlyphCalc-Regular.stats.json"), encoding="utf-8") as handle:
            rules = json.load(handle)["rule_counts_top_level"]
        info = {}
        for name, index in zip(LOOKUPS, rlig):
            lookup = table.LookupList.Lookup[index]
            kind = lookup.LookupType
            if kind == 7:
                kind = lookup.SubTable[0].ExtensionLookupType
            flags = " ".join(label for bit, label in FLAG_NAMES if lookup.LookupFlag & bit)
            info[name] = [str(kind), flags, rules.get(name, 0)]
        return info
    except Exception as error:
        raise RuntimeError(f"lookup_info failed: {error}") from error


def font_facts():
    """Return, per style, the font version and the sizes of the WOFF2 copies the page loads, plus the build
    stats (glyphs, lookups, GSUB bytes, growth ratios) of the shipped fonts.
    """
    try:
        facts = {}
        for style in STYLES:
            font = TTFont(os.path.join(FONT_ROOT, "fonts", f"GlyphCalc-{style}.ttf"))
            version = font["name"].getDebugName(5).replace("Version ", "")
            woff2 = os.path.join(EXPLAINER_FONTS, f"GlyphCalc-{style}.woff2")
            with open(os.path.join(FONT_ROOT, "build", f"GlyphCalc-{style}.stats.json"), encoding="utf-8") as handle:
                stats = json.load(handle)
            facts[style.lower()] = {"version": version, "page_woff2_bytes": os.path.getsize(woff2),
                                    "rlig": len(LOOKUPS), "display_lookups": sorted(DISPLAY_ONLY),
                                    **{key: stats.get(key) for key in STATS_KEYS}}
            if facts[style.lower()]["page_woff2_bytes"] != stats.get("woff2_bytes"):
                raise RuntimeError(f"{style}: fonts/ copy is not the built WOFF2 (run copy_fonts.py)")
        return facts
    except Exception as error:
        raise RuntimeError(f"font_facts failed: {error}") from error


def main():
    """Build every section, run the sanity checks, write data.json."""
    try:
        pipeline, problems = part_pipeline.build_pipeline()
        names = sorted({run[0] for example in pipeline.values() for stage in example["stages"] for run in stage})
        glossary, glossary_problems, unused = part_rest.build_glossary(names)
        problems += [f"glossary: {item}" for item in glossary_problems]
        gallery, gallery_v1 = part_rest.build_gallery()
        grid = part_rest.build_grid()
        abort, abort_problems = part_abort.build_abort()
        problems += abort_problems
        data = {
            "meta": {"pending_block_char": constants.DISPLAY_PENDING, "unfinished_marker_removed": constants.DISPLAY_UNFINISHED,
                     "abort_seen_note": "seen = visible_text(decode_glyphs(...)) from the display map; sealed unrevealed "
                                        "glyphs (hs*) decode to the pending block character; internal glyphs decode to "
                                        "nothing; outline decoder cross-check not run",
                     "sanity_problems": problems},
            "lookups": LOOKUPS,
            "lookup_info": lookup_info(),
            "fonts": font_facts(),
            "tiers": part_tiers.build_tiers(),
            "proof": proof_figs.build_proof_figures(),
            "pipeline": pipeline,
            "abort": abort,
            "gallery": gallery,
            "gallery_v1": gallery_v1,
            "glossary": glossary,
            "grid": grid,
        }
        with open(OUT, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
        print("size", os.path.getsize(OUT), "problems", problems, "unused glossary", unused)
        for key, value in data.items():
            print(key, len(json.dumps(value, ensure_ascii=False, separators=(",", ":"))))
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
