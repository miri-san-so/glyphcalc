# GlyphCalc changelog

What changed between versions, and why. Each version has its own page in `docs/versions/`.
Every change points to its entry in `research/DECISION-LOG.md` (D-numbers), where the evidence is.

| Version | Status | Page | Git |
|---|---|---|---|
| v1.0 | released 2026-12-23 | [versions/v1.md](versions/v1.md) | tag `v1.0` |
| v2.0 | in progress (`main` at `80d0e45`) | [versions/v2.md](versions/v2.md) | `main` |
| v3 | planned (research) | [versions/v3.md](versions/v3.md) | — |

---

## v1.0 → v2.0 (in progress)

### Bigger numbers for + and −
- **Before:** + and − took up to 20 digits per number.
- **After:** up to **169 digits** per number. A longer number shows no result (as before).
- **How:** the font no longer pads both numbers to a fixed width. It puts 170 answer rods after `=`.
  Each rod reads its digit of B, then its digit of A, from a fixed distance. B is made invisible to
  the A-read (GDEF ligature class + `IgnoreLigatures`). The width now costs no glyphs (D36).
- **Cost:** a short sum takes about 75 µs instead of 35 µs, because every sum now carries 170 rods.
  A 169+169-digit sum takes about 4 ms, inside one screen frame.

### Smaller font (until the multiplication grid)
- At `90c18a4`: 1,537 glyphs instead of 2,074. The Regular WOFF2 was 15.5 KB instead of 19.2 KB
  (D36 gave 1,524 and 15.3 KB before `ss01` was added). The multiplication grid (below, D43) made the font
  larger again: now 2,239 glyphs, 97 lookups (20 top-level), GSUB 127,548 B and Regular WOFF2 20,776 B
  (`build/GlyphCalc-Regular.stats.json`). It is still smaller than v1 in lookups (v1: 117) but not in glyphs.

### Faster, still fail-closed reveal
- **Before:** REVEAL tried one rule per distance from `=`, so its cost grew with the square of the
  result length per glyph.
- **After:** SEAL (the last forward pass) seals the whole result and makes only its last glyph
  visible. REVEAL then uncovers the result from right to left. The cost is fixed per glyph. An
  aborted shaping still shows no result, never a wrong one (D36, D33).

### Guard rule for `= ` followed by another sum
- **Before:** in `2+2=  1-<170 digits>=`, the second sum was too long, so the first `=` was guarded
  and nothing computed.
- **After:** any well-formed + or − sum after `= ` releases the guard, even one too long to compute
  itself. So `2+2=` shows `4` there. `2+2= 5` is unchanged: no result (D36).

### Cost per sum no longer grows with the width (D38)
- **Before:** on HarfBuzz 2.6.4, `1+1= 1+1= 1+1=` showed results for the first two sums only. Each
  sum made about 350 internal calls (550 for −), and that old version allows 64 per character.
  v1 computed 60 packed sums on the same build.
- **After:** a rod above both numbers is blanked as soon as the carry is known, and the sealing pass
  skips blank rods. The calls now grow with the number of result digits, not with the width.
  Packed lines are correct on all six HarfBuzz versions tested (2.6.4 to 15.2.0), both fonts.
- **Still true:** HarfBuzz 2.x also limits the output size. On 2.6.4, a line of many one-digit sums
  can show no result at all (measured: 48 to 51 and 71 to 77 sums of `1+1= `). Never a wrong
  digit.
- **Minus sign:** it now sits on the blank rod just before the first digit.

### `ss01`: results drawn as soroban rods (D39)
- **Before:** results were always underlined 7-segment digits.
- **After:** with `font-feature-settings: "ss01"` each result digit is a soroban rod (one heaven
  bead worth 5, four earth beads worth 1). `−`, `r` and `E` stay as they were. It is display
  only: the lookup that draws the beads only reads finished digits. The calculating lookups are
  still `rlig` only.
- **Cost:** 10 glyphs, about 70 bytes of GSUB.

### Spaces of any number (D40)
- **Before:** the checks that stop `1 000+1=` and `2+2= 5` from computing looked back at most 8
  spaces. `1` + 9 no-break spaces + `000+2=` gave `2`.
- **After:** two glyphs that look like a space pass the answer along any run of spaces. 100 spaces
  work. No new lookup, same cost per glyph.

### Right-to-left scripts (D41)
- **Before:** on HarfBuzz 2.7 and older (old Linux apps, not browsers), text in Arabic, Hebrew and
  other right-to-left scripts reaches the font reversed. An expression typed backwards after such
  text computed a false line (`=99+21` showed `111=99+21`).
- **After:** Strict does not calculate in any right-to-left script, on any engine. Regular still
  does, which is correct from HarfBuzz 2.8 and documented as a limit before that.

### A signed or decimal answer after `=` is left alone (D42)
- **Before:** `3-5=-2` showed `3-5=-2-2`, `7-9= -2` showed `7-9=-2 -2`, `2+2=.5` showed `2+2=4.5` and
  `1+1=+2` showed `1+1=2+2`. The font treated the written answer as a new number to guard against.
- **After:** `=` followed, directly or across spaces, by `+ - − .` and a digit is not computed. The line
  stays as typed. `2+2=-` and `1+1=-x` still compute, and `2+2= 3+5=` still computes both.
- **Why it was missed:** the test oracle had the same gap, so no test could fail. Found by the v2 syntax study.

### N×N multiplication (D43)
- **Before:** `×` took a one-digit B and A up to 20 digits. `12×34=` and `512*512=` stayed as typed.
- **After:** A and B of 1 to 20 digits each, with `*` or `×`. `512*512=262144`, and 20 nines times 20 nines
  shows all 40 digits. An operand over 20 digits shows no result, as before.
- **How:** the font builds a soroban-style grid after the `=`, one row of cells per digit of B, filled and
  added up by five new Type 8 lookups (MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_CARRY, MUL_READ). GDEF ligature
  and mark views keep every read at a fixed distance. The v1 one-digit path is removed (its 10 nested MB_*
  lookups, the multiplier broadcast and the `×` rules in COPY_A, LOCAL and RIPPLE).
- **Cost:** 2,239 glyphs (was 1,537), 97 lookups (was 102), GSUB 127,548 B (was 53,932 B), Regular WOFF2
  20.8 KB (was 15.5 KB). HarfBuzz 2.6.4 nested calls per character: `1×1=` 19.5% of the budget, `512*512=`
  12.3%, 20 × 20 digits 6.1%; the worst line in the font is now `÷` `17/5=` at 23.1%. Sanitizer 6.38% (was
  11.6%). Chrome layout: `512*512=` 0.33 ms, 20 × 20 digits 3.8 ms. Growth at most 21.9×.
- **Side effect:** `2+2= 3*12=` now computes (36; in Regular also the 4).
- **Not checked:** DirectWrite.

### Unchanged
- `÷` still takes one digit after the operator and up to 20 digits before it.
- Syntax, the three fonts, the host rules, and every invariant in HANDOFF.md §2.

### Still in progress
- Syntax extensions (decimals, a negative first number, chains), being integrated, and a coverage
  reachability analysis. Not on `main` yet. See [versions/v2.md](versions/v2.md) section 12.

---

## v2.0 → v3 (planned)

See [versions/v3.md](versions/v3.md): long division, precedence and brackets, formal verification,
and the multi-board fallback.
