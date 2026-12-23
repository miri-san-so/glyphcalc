# GlyphCalc changelog

What changed between versions, and why. Each version has its own page in `docs/versions/`.
Every change points to its entry in `research/DECISION-LOG.md` (D-numbers), where the evidence is.

| Version | Status | Page | Git |
|---|---|---|---|
| v1.0 | released 2026-12-23 | [versions/v1.md](versions/v1.md) | tag `v1.0` |
| v2.0 | in progress | [versions/v2.md](versions/v2.md) | `main` |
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

### Smaller font
- 1,524 glyphs instead of 2,074. The WOFF2 is 15 KB instead of 19 KB (D36).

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

### Unchanged
- × and ÷ still take one digit after the operator and up to 20 digits before it.
- Syntax, the three fonts, the host rules, and every invariant in HANDOFF.md §2.

---

## v2.0 → v3 (planned)

See [versions/v3.md](versions/v3.md): long division, precedence and brackets, formal verification,
and the multi-board fallback.
