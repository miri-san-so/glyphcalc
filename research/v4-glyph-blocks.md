# v4 shared glyph-ID layout (`glyph_blocks.py`; v4 work in progress)

Branch `v4-layout`, from `v4-merge80` (19596c7). Shared by the two v4 lanes: the × register (D67, branch `v4-mul`) and
the serial division (D68, branch `v4-div`). Labels: **MEASURED**, **ESTIMATE**, **INFERRED** (read from source).

## 1. Why

HarfBuzz walks a lookup over the buffer only when the lookup's coverage digest may intersect the buffer's digest
(`hb-ot-layout.cc`, `hb_ot_map_t::apply`: otherwise "skipped lookup ... because no glyph matches"). The digest
(`hb-set-digest.hh`, the same in HarfBuzz 11.0, 14.2.1 and 15.2.0, INFERRED from their sources) is three 64-bit
masks of the glyph ID shifted by 4, 0 and 6; one mask that misses is enough to skip. The buffer digest is the union
of every glyph the buffer has held so far (`_set_glyph_class` adds each new glyph). The shift-6 mask keys on the
**residue** (ID >> 6) & 63: the 64-ID block number modulo 64, which repeats every 4,096 IDs (a **lap**).

On v4-mul (03e763a) the register's 62 lookups were not skipped on non-× lines (MEASURED, message callback): its
`mC` cells at IDs 3,735 .. 4,734 alias IDs 0 .. 639 (the digits, `+`, `=`) in the shift-6 mask, and the grid
division's glyphs share residues with the ACC cells. 19 lookups walked every `+` line and 61 every grid division.

## 2. The layout

Each lane tags its glyphs: **F** (front end and ordinary, the default), **M** (the × register) or **D**
(division). `glyph_blocks.arrange` gives every residue to exactly one category, over all laps:

    lap 0: [F residues 0 .. f-1][M residues f .. f+m-1][D residues f+m .. 63]
    lap 1: [F ...              ][M ...                ][D ...                 ]

- Each category keeps its natural order and fills its residues lap by lap; F comes first, so `.notdef` stays ID 0
  and the first 64·f F glyphs keep their IDs.
- **Fillers** `gbf{n}` (empty, zero advance) pad a category's interval where its stream is shorter, or where a cut
  would split a protected span. The planner tries every lap count, every residue split (from the fewest residues that
  fit up to one lap's worth) and every order of the non-F categories, and keeps the fewest IDs, then the fewest
  fillers.
- **Protected spans** (never cut): the + − frame (`eqC` .. operand M), `pad aV*`, the one-digit division block
  (`dV*` .. `eqD0`), the back end (hidden .. visible final results) and the division grid. These are the wildcard
  classes test_invariants check 5 bounds (one or two ID ranges each).
- **Junctions** keep one wildcard class in a single range across a category boundary: the left run ends the left
  category's segment in some lap and the right run starts the right category's segment in the same lap (adjacent
  residues, so adjacent IDs). v4-mul uses one: MUL_LOAD_A's wildcard `pad aV* | opV_x mBL mBLT eqX` (F | M).
- With no M or D glyph the natural order is returned unchanged: a v4-merge80 build (and `--mul-grid ripple`
  with the grid division) is byte for byte the same (MEASURED with `cmp`: Regular and Strict TTF and FEA, and the
  Regular WOFF2, against v4-merge80, `SOURCE_DATE_EPOCH=1798000000`).
- **Sub-categories** (`"M/P"`: category M, sub-block P) get residues of their own inside the category's share
  (`glyph_blocks.top_category("M/P") == "M"`). F | M | D apart is enough for the lookup-level skip, but inside a
  lookup that does walk HarfBuzz checks each buffer glyph against the lookup's digest, then each subtable's,
  before the coverage search. A big family packed into all of a category's residues lets every other glyph of
  that category pass those checks. On v4-mul, MUL_ACC's 2,000 product cells (`mP*`, `mL*`; 10 subtables)
  filled all 28 M residues: 9,777 subtable checks of non-covered glyphs on `7*5=` (`mZ` most of them) against
  968 in the natural order (emulated), and `7*5=` went from 46 to 88 us (MEASURED). Tagging those cells `M/P`
  brings it back to 935 (emulated) for +120 fillers. A lane should split off any family of more than about
  one lap's block of residues whose lookups walk with other glyphs of the same category in the buffer.
- The division glyphs of the one-digit division and of the grid are tagged D whenever the layout is active
  (`glyph_inventory.division_layout_categories`): without that, the ÷ front-end lookups would share residues with
  `+` lines after the reorder (§4).

## 3. API

```python
import glyph_blocks
order = glyph_blocks.arrange(names, categories, protected=spans, junctions=junctions)
plan = glyph_blocks.plan_layout(names, categories, protected, junctions)   # .order .laps .counts .fillers
glyph_blocks.check_partition(order, categories)                             # raises on a shared residue
```

- `names`: the inventory's glyph names in natural order; `categories`: `{name: "M" | "D" | "M/<sub>" |
  "D/<sub>"}` (untagged = `F`);
  `protected`: name tuples (consecutive in `names`); `junctions`: `(left category, left run, right category,
  right run)` with the right category directly after the left in residue order.
- Lanes plug in through `glyph_inventory.layout_lane_modules()`: a lane module has
  `layout_categories(names) -> {name: category}` and optionally `layout_junctions(names)` and
  `layout_protected(names)`. `build_inventory` calls `layout_inventory` once, after every lane has added its glyphs;
  `build_font` and `gsub_program` both call `build_inventory`, so both see the same order.
- `build_font.py --glyph-layout {blocks,natural}` (default `blocks`): `natural` keeps the inventory order (a test
  baseline; needs `--output-dir`). A build with tagged glyphs writes `<font>.layout.json` beside its stats (every
  tagged glyph's category, laps, residues per category, fillers) and the stats keys `layout_laps`,
  `layout_residues`, `layout_fillers`.

## 4. Tests (`tests/test_glyph_blocks.py`)

1. Synthetic plans (8 random inventories): partition, `.notdef` at 0, natural order per category, protected spans
   and junction runs consecutive, fillers bounded; no M or D glyph: the order unchanged.
2. A synthetic font with three lookups (F, M, D coverage): HarfBuzz's message callback reports the M and D lookups
   skipped on an F line in the arranged order, and not both in the aliasing natural order (the check can fail).
3. The built fonts: the partition on the font's own glyph IDs, the filler count of the plan; no layout file and no
   filler in a build without tags.
4. With `--natural-dir`: the same glyph names and clusters as the `--glyph-layout natural` build on a corpus
   (exhaustive 0..39 for each of the seven operators, random lines, chains, decimals, prose), plain, ss01, ss02.

Results (MEASURED):
- v4-layout (no lane): 14 / 14 (checks 1 to 3); Regular, Strict and LCD TTF, WOFF2 and FEA byte for byte
  v4-merge80's (19596c7, `SOURCE_DATE_EPOCH=1798000000`).
- v4-mul with the register lane: see research/v4-mul-register.md (the lane, the gate and the timings).
