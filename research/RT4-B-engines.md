# RT4-B: engines, budgets and resource limits (red team, final round 1, attacker B)

Target: `main` at `80d0e45` (D43, N×N multiplication). The promise attacked: **every font is correct or
shows no result, never wrong, on every engine, under every resource limit** (D33, D37, `docs/invariants.md`).

Branch `rt4-engine`. Every finding is reproduced by `research/artifacts/rt4/attack_b.py <id>`
(`python3 attack_b.py list`). Raw outputs are in `research/artifacts/rt4/reports/`, screenshots in
`research/artifacts/rt4/screens/`.

## Summary

| id | finding | engine | class | severity |
|---|---|---|---|---|
| F1 | From HarfBuzz 15.2 no lookup runs after an abort, Type 8 included. An abort inside SEAL or REVEAL then leaves **truncated numbers**: `129+871=000`, `3-5=2`, `17/5=2`, `512*512=62144`. It happens with 15.2.0's own default budget on a 656,700-character line | HarfBuzz ≥ 15.2 | **WRONG** | high |
| F2 | Firefox shapes a run in pieces of 32,760 characters and cuts mid-number. Regular then computes the operand's tail: `123456+1=57`, `1000-1=-1`, `1234×5=170`, `100/7=0` | Firefox 144 | **WRONG** (known run-split class RT1-1, new trigger with no markup) | medium |
| F3 | Vertical text with upright orientation: every "zero-width" internal glyph advances 1 em vertically. Results land ~165 em below their `=`, and the B operand of `×` is torn apart (`512*5`, gap, `1`, gap, `2=`) | Chrome 159, Firefox 144 | PARTIAL-MISLEADING | medium-low |
| F4 | 100,000-character lines: 10.1 s layout in Chrome (20×20 products), 2.3 s per keystroke in Firefox (`9×` 11-digit products) | Chrome, Firefox | DOS | medium |
| F5 | HarfBuzz 2.x enforces `max_len` only when the buffer grows. The D38 pattern (48–51 and 71–77 sums fail) holds only for a fresh buffer; after a larger shaping in the same buffer, every n computes | HarfBuzz 2.6.4 | INCONSISTENT | low |
| F6 | CoreText (`CTLine`) applies no GSUB at all to a line longer than 10,240 UTF-16 units | CoreText, macOS 14.6 | INCONSISTENT (fail-closed) | low |
| F7 | `ss01` with an abort after SEAL: finished results are drawn as 7-segment digits, not beads | HarfBuzz 12–15.x | COSMETIC | low |
| F8 | One trailing unfinished expression blanks **every** result of a chained line (`1+1= 2+2= … 1+2`) | all | NOT-A-BUG (usability; amplifies F2) | info |
| F9 | `max_ops` integer overflow at 524,288 characters (12–15.1: wraps, computes) and 2,097,152 characters (3.x–11.x: negative, no result) | HarfBuzz | NOT-A-BUG (engine UB, never wrong) | info |
| C1 | Control: an abort at **every op** on 2.6.4, 3.4.0, 8.0.0, 11.0.0 and 14.2.1 gives 0 WRONG (17 lines incl. grids). A `max_len` sweep on all six versions also gives 0 WRONG | HarfBuzz ≤ 15.1 | NOT-A-BUG | — |
| C2 | CSS switches: `"rlig" 0` gives no result. `font-variant-ligatures: none`, `optimizeSpeed`, `letter-spacing`, `word-spacing`, synthetic bold/italic, small caps and `inter-character` justify all compute correctly | Chrome, Firefox | NOT-A-BUG / COSMETIC | — |

F1 breaks the fail-closed invariant on a real, released engine. Its root cause is a change in
HarfBuzz, not in the font, but every claim in D32/D33/D36/D37 and the README section "Abort safety"
("Type 8 lookups still run") is false from 15.2 on. F2 is a new and easy trigger for the documented
Regular run-split weakness.

## New tool: a per-op, per-version abort harness

The project's abort test (`tests/test_abort_safety.py`) runs only on uharfbuzz 15.0 (12.x–15.1
semantics). It moves the abort with burner passes, in about 600 coarse steps of ~2×(line length)
ops each. I replaced that with a direct budget override in the six real engines:

- `research/artifacts/rt4/rt4_patch_budget.py` patches each HarfBuzz release tarball right after the
  engine computes its own budget (`hb_buffer_t::enter`, or `hb_ot_shape_internal` in 2.6.4).
  `RT4_MAX_OPS` / `RT4_MAX_LEN` (or a `!ops ~len` prefix per case) replace `max_ops` / `max_len`. The
  probe reports the budget and the ops left. Nothing else in the engine changes, so an abort lands
  exactly where that version's own accounting puts it.
- `rt4probe.cc` is the batch shaper. It accepts features (`ss01`) and an optional fresh buffer per case
  (`RT4_FRESH`, see F5). Its status is `hb_shape_full && hb_buffer_allocation_successful`, because
  12.x–15.x report a `max_ops` abort only through the latter.
- `build_rt4probes.sh` builds all six (≤ 2 parallel compiles, about 2 minutes).
- `sweep_budget.py` takes the line's total cost C and shapes it again with **every** budget C−1 … 0
  (lines over 3,000–6,000 ops: a dense tail plus a stride). It classifies each output with the
  project's own `test_abort_safety.classify`.

## F1. HarfBuzz ≥ 15.2: after an abort NOTHING runs, so REVEAL leaves truncated numbers (WRONG)

**Engine change (source).** In HarfBuzz 15.2.0, `hb_ot_map_t::apply` loops
`for (; i < stage->last_lookup && buffer->successful; i++)`, and `apply_backward` (Type 8) loops
`while ((int) buffer->idx >= 0 && buffer->successful)`. The 14.2.1 equivalents have no `successful`
test. So from 15.2, an abort stops the current Type 8 pass in mid-buffer, and no later lookup of any
type runs. The design relies on the opposite: D32 ("Type 8 lookups still run") and D33/D36 (REVEAL is
Type 8 so that it finishes after an abort). 15.2 also charges every pass `len/16` up front
(`apply_string`), so an abort can land exactly between SEAL and REVEAL.

**Mechanism.** SEAL makes only the last glyph of each result visible. REVEAL uncovers the rest, right
to left.
- Abort inside REVEAL: the expression being revealed shows only its low digits, and the expressions
  left of it show only their last digit.
- Abort inside SEAL: every expression already sealed shows only its last digit.
- A `-` sign or a quotient is the first glyph, so it disappears: `3-5=2`, `17/5=r2` or `17/5=2`.

**Forced, every op (`attack_b.py f1`, `reports/sweep-15.2.0-quick.json`, `-strict.json`), Regular, HarfBuzz 15.2.0:**

| line | cost (ops) | WRONG budgets | example of a WRONG output |
|---|---|---|---|
| `129+871=` | 2,218 | 15 | `129+871=000` |
| `3-5=` | 1,486 | 10 | `3-5=2` |
| `17/5=` | 788 | 4 | `17/5=r2` |
| `12×9=` | 2,631 | 7 | `12×9=08` |
| `512*512=` | 7,210 | 16 | `512*512=62144` |
| 20 nines + 20 nines | 8,835 | 51 | `…=99999999999999999998` (leading 1 lost) |
| `1-` 20 nines | 5,108 | 50 | `…=99999999999999999998` (sign lost: true −99999999999999999998) |
| 20 nines × 20 nines | 23,681 | 107 | 39 of the 40 digits |
| `9×99999999999=` | 24,581 | 39 | `=99999999991` (true 899999999991) |
| `129+871= 3-5= 12×9= 17/5=` | 7,337 | 310 | `129+871=0 3-5=2 12×9=8 17/5=2` |
| `45×67= 891×234= 5678*9012= 1+1=` | 23,215 | 370 | `45×67=015 …` |
| 20×20 next to `17/5=` | 24,567 | 146 | product missing its top digit |

Only `1+1=` and `7÷0=` are immune: their result is one glyph. Strict lines with several expressions are
WRONG in the same way (e.g. 296 WRONG budgets on the 4-grid line). Walking the abort back one op at a
time on the mixed line (`attack_b.py f1`):

```
14.2.1: 1000/-2/108/3r2 → partial (right ones blank) → … → no result          (never wrong)
15.2.0: 3 ops short  129+871=000 3-5=-2 12×9=108 17/5=3r2
        9 ops short  129+871=0 3-5=2 12×9=108 17/5=3r2
       17 ops short  129+871=0 3-5=2 12×9=8 17/5=2
      131 ops short  129+871=0 3-5= 12×9= 17/5=
      313 ops short  no result
```

The WRONG window is the last ~4% of a line's ops (SEAL + REVEAL).

**Natural, with the default 15.2.0 budget (`attack_b.py f1n`, `reports/natural-15.2.0.txt`).**
- 15.2 clamps `max_ops` to `0x3FFFFFFF` (≈ 1.07e9) for every buffer over 16,384 characters.
- A periodic line of `9×99999999999= ` costs a constant 1,639.5 ops per character.
- The window calibrated on a 40-unit line (`natural_reach.py --calibrate`) predicts WRONG output for
  43,673–43,869 repetitions (655,095–658,035 characters). Measured:
  - **656,700 characters:** `status 0` (`hb_buffer_allocation_successful` false; `hb_shape_full`
    returned true), ops left −22. **29,595 of 43,780 products show `9×99999999999=1`** (true
    899999999991). 14,185 show nothing, 0 are complete. About 600 MB, 25 s.
  - **654,000 characters (control):** all 43,600 correct.

  Browsers ignore the failure flag, so the page would show 29,595 false products.

**Reach today.** No browser I can name ships 15.2 yet. Chrome and Firefox follow HarfBuzz releases
closely, though, and Linux distributions will ship 15.2+. Natural triggers need lines of about
650,000 characters or more (F4: such a line takes seconds anyway). The forced sweep shows that the
design property itself is gone: D33's three-class taxonomy no longer covers this engine.

**Suggested fix (font).** Make a sealed-but-unrevealed glyph *visibly unfinished*:
- Give `hs0…hs9`, `hsMinus`, `hsRem`, `hsErr` a non-zero advance and a "pending" outline (hatched box
  or `?`), but keep the pre-SEAL hidden states blank.
- An abort inside REVEAL then shows `129+871=■000`. An abort inside SEAL shows `■■■0` or `■■` and no
  number.
- On 12–15.1 a partly sealed expression already shows `hs` glyphs only together with no END glyph, so
  it becomes a row of boxes instead of a blank. That is still never a number.

This revises the D33 rule "internal glyphs zero-width" for the sealed class only. Alternatives that keep
everything invisible need the last pass that makes digits visible to be atomic per expression. GSUB
cannot do that: one rule application covers at most 64 input glyphs, and a nested call can fail
part-way.

**Suggested fix (tests).**
- Run the forced-abort sweep on the version matrix with the budget-override probes, at least on
  14.2.1 and 15.2.0.
- Classify per expression as now.
- Make "abort test runs on ≥ 15.2 semantics" a HANDOFF invariant. Update README "Abort safety".
- Touches: D32, D33, D36, D37; invariant "every font is abort-exact or fail-closed".

## F2. Firefox cuts long runs at 32,760 characters, mid-number (WRONG in Regular)

**Engine behaviour.** gfxFont shapes a text run in pieces of at most `MAX_SHAPING_LENGTH` = 32,760
characters. It backs off only to a cluster start, never to a space, so the cut can fall inside an
operand. The piece after the cut starts with the operand's tail at the start of a run, and that is a
valid loose boundary for Regular.

**Input.** `"a" * (32760 - k - 1) + " " + expression`, where the cut leaves k expression characters
before it. Box scrolled to the end; widths in monospaced cells; screenshots
`screens/split-firefox-*.png` (`attack_b.py f2`, `reports/long-run-split.json`).

| expression (cut) | Firefox 144.0.2, Regular | correct | Strict | Chrome 159 |
|---|---|---|---|---|
| `1234│56+1=` | `123456+1=57` | `123457` | no result | correct |
| `1│000-1=` | `1000-1=-1` | `999` | — | correct |
| `12│34×5=` | `1234×5=170` | `6170` | — | correct |
| `1│00/7=` | `100/7=0` | `14r2` | — | correct |
| `1+12│3456=` (cut in B) | no result | `123457` | no result | correct |

**Periodic long lines (`browser_dos.py`, per-expression positions).**
- In a 100,000-character line, only the expressions in the last piece show results:
  - 169+169 sums: 5 of 293 show a result
  - 20×20 products: 153 of 2,439 show a result
- The cut leaves a digit fragment after `= ` at the end of each earlier piece. That fragment trips the
  RT1-3 guard, and the guard cascades left through the whole chain (F8). Every shown result was
  complete.
- Units whose length divides 32,760 (`1+1= `, `17/5= `, `9×99999999999= `) happen to be cut on a unit
  boundary, so they compute in full.

**Severity.** WRONG, but only in Regular and only for lines over 32,760 characters. It is the known
run-split class (README "Run splits", RT1-1), so Strict stays safe (tested). The new part: no markup,
NBSP or style change is needed, only a long line, for example a long CSV or a log line in a
`<textarea wrap=off>`.

**Fix.** The font cannot see the cut. Document it as a host rule ("keep each line under 32,760
characters, or use Strict") and add it to the README run-split list and the PLAN §6 table.

## F3. Vertical upright text: internal glyphs advance 1 em (PARTIAL-MISLEADING)

**Input.** `129+871= 3-5= 512*512=` with `writing-mode: vertical-rl; text-orientation: upright`
(`attack_b.py f3`, `screens/css-{chrome,firefox}.png`, `reports/css-matrix.json`).

**Observed (Chrome 159 and Firefox 144):** the 22-character line is **8,860 px tall at 20 px**, about
443 em, one em per glyph in the buffer.
- The font has no `vhea`/`vmtx`, so every glyph, including the ~400 hidden internal ones with zero
  horizontal advance, gets the default vertical advance.
- `1000` appears ~165 em below `129+871=`.
- The typed `512*512` is torn apart by the grid cells that PAD inserted after each B digit: `512*5`,
  a gap, `1`, a gap, `2=`, then `262144` ~35 em further down.
- In a scrolled or clipped box the reader sees an expression with no result, or numbers far from
  their operands.

`text-orientation: mixed` (the default; Latin is rotated sideways) is correct.

**Fix.**
- Add `vhea`/`vmtx` with vertical advance 0 for every internal glyph (and the font's em for visible
  ones). Check it in CoreText and DirectWrite.
- Or add the host rule "horizontal writing mode only".
- Touches the invariant "internal glyphs have zero advance" (D33). It holds only horizontally today.

## F4. Long lines: seconds of layout per line, per keystroke in Firefox (DOS)

Medians of 3 runs; the machine was shared and loaded, so treat these as ±30%. In each line the
results were verified as drawn (`attack_b.py f4`, `reports/dos-layout.json`).

| 100,000 characters of | Chrome 159 layout | Firefox 144 layout | Firefox keystroke (append to textarea) |
|---|---|---|---|
| plain text | 8 ms | 12 ms | 14 ms |
| `1+1= ` | 0.97 s | 0.87 s | 0.83 s |
| 169+169-digit sums | 1.06 s | (cut, F2) | — |
| `9×99999999999= ` | 2.9 s | 2.3 s | **2.3 s** |
| 20×20 products | **10.1 s** | (cut, F2) | — |
| `17/5= ` | 0.28 s | 0.29 s | 0.28 s |

Chrome re-shapes only the tail on an append (28–43 ms per keystroke). Firefox re-shapes the whole run
on every keystroke. Cost per character is ~100× plain text, and ~1,000× for 20×20 grids (D43's
O(q·N²) MUL_CSA). A page or a pasted document can freeze a tab for ~10 s per layout.

**Fix.**
- Document a host rule capping line length.
- The cheaper MUL_CSA (v2-multiply §7) and the FETCH optimisation (D38) are the real remedies.

## F5. HarfBuzz 2.x output cap depends on the buffer's history (INCONSISTENT)

`hb_buffer_t::enlarge` compares the requested size with `max_len` only when the buffer must grow. A
buffer that already holds a large allocation from an earlier shaping never re-checks. On 2.6.4,
`1+1= ` × n (`attack_b.py f5`, `reports/f5-f8.txt`):

```
n           40 … 47 48 49 50 51 52 … 70 71 … 77 78 … 81
fresh        c … c  n  n  n  n  c  … c  n  … n  c  … c
reuse-up     c … c  n  n  n  n  c  … c  n  … n  c  … c
reuse-down   c …                 every n computes                  (c)
```

The D38/README pattern ("48–51 and 71–77 fail, not monotonic") is the fresh-buffer allocation-step
artifact. The same line shows results or not depending on what the host shaped before in that buffer.
Hosts that keep one buffer per thread do this. Never wrong: `max_len` swept from the output length
down to the input length, fresh buffer, all six versions, 17 lines: 0 WRONG
(`reports/sweep-maxlen-fresh.*`).

**Fix.** Correct the README/D38 wording ("depends on the buffer's earlier allocations"). No font change.

## F6. CoreText runs no GSUB on lines over 10,240 UTF-16 units (INCONSISTENT, fail-closed)

`ctlong.swift` (own probe; a `CTLine` per case) gives these results (`attack_b.py f6`):
- `129+871= ` padded to 10,240 units is shaped (10,410 glyphs, result `1000`).
- At 10,241 units it gets exactly one glyph per character and no result.
- Periodic 100,000-character lines (`1+1=`, 169+169, 20×20, 9×11) show no result at all, and the
  Firefox cut lines show none either.

System WebKit (off-screen WKWebView) computed `1+1= ` × 2,049 (10,245 characters) and 20×20 × 400
(17,200 characters) in full, so Safari is not limited this way. Its range-measurement APIs return 0
beyond ~10k characters, so I could not check the 32,760-character cut in WebKit (inconclusive).
Native apps that lay out a long paragraph with CTLine/CTTypesetter (TextEdit-class) show no result.
Fail-closed; document it next to the CoreText growth cap (D29).

## F7. `ss01` and an abort: results drawn as digits instead of beads (COSMETIC)

BEADS is a forward Type 1 lookup and runs last. `sweep_beads.py` (`reports/sweep-beads.txt`):
- **12–15.1 (14.2.1):** an abort after SEAL skips BEADS, so the line shows correct 7-segment results
  although `ss01` is on (16 "digits-only correct" and 260 "digits-only partial" budgets on the mixed
  line).
- **15.2:** the same, plus F1.
- **≤ 11.x:** BEADS makes no nested call, so it always runs.

Never mixed within a line, and never a wrong digit from BEADS. Tell `ss01` users that a very long
line may fall back to digits.

## F8. A trailing unfinished expression blanks the whole chained line (NOT-A-BUG, usability)

`1+1= 2+2= 3+3= 4+4=` shows every result. `… 4+4= 5` or `… 4+4= 1+2` shows **none**: the RT1-3/D35
guard of the last `=` holds and makes the expression before it invalid, all the way left (TAG is
Type 8, so it cascades). This is the oracle's rule, so it is never wrong. But:
- when you type the next expression at the end of a line, every earlier result disappears until you
  type its `=`;
- in F2 one cut fragment blanks a whole 32,760-character piece.

Document it in the README syntax table ("an unfinished expression after `= ` hides every result
before it on the line").

## F9. `max_ops` int overflow at huge lengths (NOT-A-BUG)

`max_ops = max(len × factor, min)` is computed unsigned and stored in an `int`:
- **12–15.1 at 524,288 characters:** it is `INT_MIN`, the first decrement wraps it to a huge budget,
  and the line computes (14.2.1: `1000` shown).
- **3.x–11.x at 2,097,152 characters:** it stays negative, every nested call is refused, and there is
  no result (11.0.0).
- **15.2** clamps the budget and computes.

This is undefined behaviour in the engine, and the font is never wrong in either direction
(`attack_b.py f9`).

## C1. Controls: every op on ≤ 15.1 and every `max_len` on all versions, 0 WRONG (NOT-A-BUG)

`sweep_budget.py --lines all` covers 17 lines. They include every operator at maximum length,
20×20, `9×` 11-digit (the 14.2.1 ops peak), a 20×20 grid next to a 170-digit overflowing sum and
`17/5=`, and four grids on one line.
- **2.6.4, 3.4.0, 8.0.0 and 11.0.0:** silent refusal of nested calls; the cost counts nested calls
  only, 9–759 per line, every value tried. Results were only correct, partial or no result.
- **14.2.1:** 0 WRONG on 17 lines, up to 6,541 budgets each, the last 3,000 ops dense
  (`reports/sweep-14-11.json`, `sweep-old.json`).

This confirms D37 on more engines and at finer resolution than the burner test, and it validates the
harness: the same code finds F1 on 15.2. Natural `max_ops` peak on 14.2.1: 1,612 ops/char for packed
`9×` 11-digit products (39% of 4,096), so 12–15.1 never abort naturally below the F9 length. The
CoreText growth cap (D29) is unreachable: the worst growth is 35–43.5×, and F6 stops CoreText first.

## C2. CSS switches (NOT-A-BUG / COSMETIC)

Line `129+871= 3-5= 512*512=` (`browser_css_matrix.py`; Chrome 159.0.8154.113, Firefox 144.0.2).
Results are judged by width in cells plus a screenshot.

- **No result (expected):** `font-feature-settings: "rlig" 0` in both browsers.
  `text-transform: full-width` in Firefox (it maps the digits to full width); Chrome ignores it and
  computes.
- **Correct:**
  - `font-variant-ligatures: none` and `no-contextual`
  - `text-rendering: optimizeSpeed` and `geometricPrecision`
  - `font-kerning: none`, `tabular-nums`, `small-caps`
  - synthetic bold and italic
  - `ss01` alone or with ligatures off
- **Correct, but cosmetic:**
  - `letter-spacing` (positive or negative) spaces the typed text but not the result digits, which
    share the `=` cluster. Same with `text-justify: inter-character`.
  - `all-small-caps` (Chrome) and `font-variant-position: super` (Firefox) shrink the whole line.
  - `word-spacing` behaves normally.
- **WebKit:** the Playwright WebKit launch hung, so these switches were not checked in WebKit.

## Not attacked / open

- DirectWrite: there is no Windows machine.
- Mark-filtering interplay with other fonts' lookups: GSUB never mixes lookups of two fonts, so no
  case exists to test.
- Safari proper (only off-screen WKWebView, F6).
- Which HarfBuzz version each browser bundles today.
- Memory: the F1n line peaked at 580 MB RSS in the probe.
