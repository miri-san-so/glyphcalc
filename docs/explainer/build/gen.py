#!/usr/bin/env python3
"""Generate data.json for the GlyphCalc explainer (read-only use of the repo)."""
import json
import os

import part_abort
import part_pipeline
import part_rest
from common import LOOKUPS, WORK, constants

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")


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
