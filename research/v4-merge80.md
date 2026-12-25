# v4-merge80: two more subtable merges (80 subtables freed, no change in what the fonts draw)

Branch `v4-merge80`, from main `ba4c645` (v3.4). v4 work in progress, not a release. Labels: MEASURED (run on this machine), ESTIMATE (argued).
Source of the idea: the budget survey (`budget.md` section 3, ranks 1 and 2), which verified both merges as a post-process of the shipped TTFs.
This branch moves them into the builder (`glyphcalc/src/gsub_compact.py`).

## What was merged

1. **Nested single helpers (`merge_nested_singles`, kind `nested_single_union`).** A nested helper is a lookup that no feature runs and
   that a chain rule calls. A helper with one Type 1 or Type 2 subtable and lookup flag 0 is a candidate. Candidates of the same type are
   grouped greedily (largest domain first) so that the input domains in a group are pairwise disjoint; each group's mappings are unioned
   into its lowest-index lookup, the others are removed, and every call record (Type 5 / 6, all formats) and feature entry is repointed.
   Why it is exact: a nested call acts at one glyph position, and at every call site that glyph is inside the helper's own domain
   (budget survey: checked on all 92 sites; the one partial site, REM_INSERT, has 90 glyphs outside its domain that sit in no other
   domain). **56 lookups, 56 subtables** removed (165 -> 109 lookups). MEASURED.
2. **One-position Type 8 unions (`merge_reverse_union`, kind `reverse_chain_union`).** Two Type 8 subtables with the same mapping and
   contexts equal except at one position become one subtable whose coverage at that position is the union, provided every subtable between
   them has an input coverage that does not meet theirs (so no glyph changes its first matching subtable). Applied to Type 8 lookups with
   at least 5 subtables, after the v3 merges. **24 subtables** removed, in KDIV_QREAD and TAG (the budget survey's 20 + 4). MEASURED.
   The KDIV_QREAD part belongs to the division grid that v4 will remove later; it is clean and was kept.

## Counts (MEASURED, `SOURCE_DATE_EPOCH=1798000000`)

| | v3.4 (committed) | v4-merge80 |
|---|---|---|
| Regular subtables | 2,001 | **1,921** |
| Strict subtables | 2,002 | **1,922** |
| LCD subtables | 2,001 | 1,921 |
| Lookups (all styles) | 165 | 109 |
| GSUB bytes Regular / Strict | 326,302 / 329,308 | 325,850 / 328,832 (-452 / -476) |
| WOFF2 bytes Regular / Strict / LCD | 60,192 / 60,104 / 60,228 | 59,984 / 59,756 / 59,624 (-208 / -348 / -604) |
| Room under the 2,048 subtable budget | 47 / 46 | **127 / 126** |

(WOFF2 is Brotli of the whole file, so it moves with the table layout, not only the GSUB size.) Glyph count unchanged (3,970).
Stats: `build/*.stats.json` has `subtables_saved_by_compaction` with all four kinds.

## The flag

`build_font.py --compact-gsub {off,reverse,v3,all}` (default `all`). `v3` is the v3.1 to v3.4 layout (the two old merges only), so
`python3 src/build_font.py --compact-gsub v3 --variant-name V3Layout --output-dir DIR` rebuilds the 2,001 / 2,002 subtable layout for
comparison (MEASURED: 2,001 / 2,002 / 2,001, 165 lookups). As for every non-default build, a variant name is required.

## Verification

- **Same output (MEASURED):** `research/artifacts/v4-merge80/check80.py` compares glyph ID and advance streams of the committed v3.4 fonts
  against the new fonts, uharfbuzz (HarfBuzz 15.0), plain and `ss02`: **120,000 lines per style (Regular, Strict), 480,000 shapings
  in total, 0 differences** (`check80-120k.log`). The lines cover add / subtract (`+ - U+2212`), multiplication (`* U+00D7`, 1 to 20 digits),
  division (`/ U+00F7`, 1 to 4 digit divisors, decimals, `=?`), decimals and leading zeros, chains of 2 to 5 operands, 50 hand-written
  guard / malformed lines, packed lines of 2 to 4 expressions, prose prefix and suffix, NBSP, and for Strict the `=` sentinel. Seeded, repeatable.
- **Top-level program as the coverage model sees it (MEASURED):** `test_coverage.extract_program` gives the same lookup names, the same
  defined (glyph, output) sets for all 54 top-level lookups, and the same glyph order on the v3-layout and the new build, both styles.
  So `test_coverage` needs no name remap: it names top-level lookups only and reaches helpers by lookup index, filtering the helper's
  mappings by the caller's position predicate, which is what makes the union invisible. It was not run (hours), as instructed. The abort-safety
  and abort-engine tests also name only top-level lookups; no test needed a change and none was weakened.
- `test_invariants`: **402/402 pass** (`invariants.log`; includes the sanitizer-budget check, 12.50%).
- `test_harfbuzz --exhaustive`: Regular **471,988/471,988**, Strict **472,033/472,033**, 0 aborts.
- Abort safety, Regular (`test_abort_safety.py --style Regular`): **17,365 aborted shapings, WRONG 0, FAIL-CLOSED**; correct 304, no result 16,999,
  partial 62, pending 0, the same counts as the v3.4 log (`research/artifacts/v3.4/step-abort-safety-Regular.log`).
- Sanitizer budget (`measure_sanitizer_budget.py`, Regular): 1,921 subtables per full walk, **8 extra full walks fit** (as in v3.4), 12.5% of the
  binding limit (the 16,384 subtable cap), 11.72% of the cap used by one walk; GSUB dropped at 17,289 subtables visited.
- HarfBuzz versions 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 (`test_hb_versions.py`): **12/12 version-font runs pass**, worst sanitizer budget
  10.65% (Regular) and 10.56% (Strict), both on 2.6.4 (limit 25.0%).
- Not run: `run_all.sh`, `test_coverage`, the Strict abort sweep, CoreText, browsers.
