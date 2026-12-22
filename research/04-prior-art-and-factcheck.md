# 04 - Prior art and fact-check

Track A (prior art survey) and Track B (fact-check of the pasted memo). Researched 2026-12-23.
Evidence levels: **[P]** = verified from a primary source (repo, source code, the font binary itself, spec);
**[S]** = secondary source only (news article, forum); **[U]** = could not verify.

---

## 0. Most decision-relevant findings (read this first)

1. **Nobody has shipped stock-browser arbitrary-precision arithmetic in GSUB.** The only true
   "addition font" found (Myles C. Maxfield, "Addition Font", March 2019) needed a *patched
   HarfBuzz* (nesting limit raised from 6 to 2^32, all buffer limits x10, and a `break` in
   `apply_lookup()` commented out). It relies on unbounded recursion of Type 5 lookups and **does
   not work in any shipping browser**. Our iterative, fixed-pass-count design is a different
   (and, as far as we can find, novel) approach. [P]
2. **The design pattern we need has been validated at scale by Geist Mono Highlight
   (Vercel / Shu Ding, released 2026-12-21).** I downloaded and dissected the TTF: one `rlig` feature
   of **222 top-level lookups**, 3,603 lookups total (all wrapped in Type 7 Extension), **4,488,860
   rules**, 49,563 glyphs, GSUB = 5.2 MB of a 6.6 MB file, 27 Type 8 lookups, 55 GDEF mark-filtering
   sets, a chain rule with a **backtrack of 8,160 glyphs**. It reportedly renders in Chromium and
   Firefox. This is strong evidence that our ~1,700-glyph / ~25-pass budget is far inside what
   browsers accept. It does fixed-depth arithmetic on a unary "number line" of 7,177 blank glyphs,
   not positional arithmetic, so it does not solve digit alignment for us. [P binary; S for browser behavior]
3. **Numderline (Tristan Hume, 2019) already proves the baseline's key Type 8 assumption in
   browsers**: its digit-position counter is a single `reversesub` lookup whose *lookahead matches
   glyphs substituted earlier in the same right-to-left pass* (`reversesub @nd0' @nd1 by @nd2;` ...),
   with no limit on digit count. This is exactly the "Type 8 = one R->L finite-state transducer"
   claim in `00-baseline-design.md`. [P source]
3b. **glyph-machine (2026-10)** has a GSUB "calculator" font, but it handles only values 0..99 via a
   value-glyph lookup table (no positional carry). Its GSUB Game of Life (up to ~360 passes) runs in
   Chromium, Firefox **and WebKit**, and its MD5 runs on Safari via 2,690 AAT `morx` state machines:
   evidence that long GSUB pipelines work on CoreText, and that `morx` is a Safari fallback. [P README]
4. **Memo fact-check**: claim (1) numbers were TRUE for the model card from 2026-09-09 to 2026-11-14 but are
   **stale** (current card: 50,969 params / 50,681 int5 weights); claim (2) TRUE in substance but
   the `MODEL_CARD.md` citation does not support it (the gpu-lexer repo never mentions the font);
   claim (3) TRUE (line-by-line shaping, 8,192-char cross-line hack); claim (4) list correct but
   **incomplete** (Type 7 omitted, and we need it); claim (5) TRUE. See section 3.
5. **Theory**: any fixed cascade of GSUB passes (no recursion) computes a *rational function*;
   copying an unbounded operand past another unbounded operand is not rational, so `A+B=` display
   needs a pass count that grows with N (or rule/context size that grows exponentially).
   The baseline's N+1 transport passes are the right order of growth. See section 2.4.

---

## 1. Annotated bibliography: fonts that compute

### 1.1 Geist Mono Highlight (Vercel, Shu Ding), 2026-12-21
- Demo and downloads: https://geist-mono-highlight.vercel.app/ (TTF 6,601,704 bytes, WOFF2 857,216 bytes;
  `last-modified: Tue, 22 Dec 2026 15:17:13 GMT`). Expo port: https://github.com/EvanBacon/geist-mono-highlight-expo
- Secondary write-up: JP Caparas, "Geist Mono Highlight, the font that colours your code", Sulat, 2026-12-22,
  https://news.sulat.com/2026/12/22/geist-mono-highlight/ [S]
- Underlying model: https://github.com/vercel-labs/gpu-lexer (created 2026-09-09; model card
  https://github.com/vercel-labs/gpu-lexer/blob/main/MODEL_CARD.md).

**What I measured from the TTF with fontTools 4.53.1** [P]:

| Property | Value |
|---|---|
| Glyphs (`maxp.numGlyphs`) | 49,563 |
| Tables | GSUB, GPOS, GDEF (v1.2), COLR **v1**, CPAL, fvar (`THME` 0-6, `DPTH` 0-100), gvar, STAT, glyf, hinting |
| GSUB size | 5,235,570 bytes (~79% of file) |
| Features | `rlig` (222 lookups), `ss01` (3 lookups) |
| Lookups total | 3,603, **every one wrapped in Type 7 Extension** |
| Lookup types (unwrapped) | Type 1: 3,090; Type 6: 330; Type 5: 125; Type 8: 27; Type 2: 18; Type 4: 13 |
| Subtable formats | 6/3: 2,081; 8/1: 927; 5/2: 129; 5/3: 127; 6/2: 72 |
| Total rules | 4,488,860 (Type 1 mappings 4,437,946; Type 5 24,788; Type 2 13,508; Type 4 9,104; Type 6 2,587; Type 8 927) |
| Max context | input 6, lookahead 17, **backtrack 8,160** (a class-based Type 6 rule, nested lookup 3138) |
| LookupFlags on `rlig` lookups | 0 (166), 0x12 = IgnoreBaseGlyphs + UseMarkFilteringSet (55), 0x08 IgnoreMarks (1) |
| GDEF | 15,457 base, 8,446 ligature, 10,244 mark glyphs; 55 mark-filtering sets (sizes up to 5,050) |

`rlig` lookup type sequence (top level, in order):
`666626666661426666268145255555555554555555555555555555144224851555551425568555568555568...5568555685514155555555555551814444156`
The repeating `5568`/`568` block is the per-layer "multiply-accumulate" pass family.

**Mechanism** (from Sulat [S], consistent with the binary [P]): Type 2 inserts invisible "feature"
glyphs after each letter; arithmetic is done on a unary number line of 7,177 blank glyphs (values
-3,588..3,588), where "add 9" is a Type 1 substitution to the glyph nine places along; weights are
quantized to -4..4 so each multiply is a 9-entry lookup table; nine score slots per word, then
argmax by elimination; finally each letter becomes a COLR-coloured copy and the blanks are deleted.
`const x = 1;` grows from 12 to 217 glyphs mid-shaping and returns to 12. Theme switching is one
rule set out of 223 driven by the `THME` variation axis (verified: GSUB v1.1 FeatureVariations
with 6 records conditioned on `THME`).

**Reported performance** (Sulat, Chromium, 4 cores): 20 lines 32.6 ms, 100 lines 148 ms,
1,000 lines 1,572 ms (Prism: 16.8 ms). [S]

**Lessons for us**
- Use **`rlig`** (required ligatures), not `calt`/`liga`: it is on by default, cannot be turned
  off via `font-variant-ligatures`, and survives letter-spacing (browsers disable optional
  ligatures when `letter-spacing` is non-zero). The demo also sets `font-kerning: none`.
- **Wrap every lookup in Type 7 Extension** so 16-bit offsets never overflow.
- **LookupFlag + GDEF mark-filtering sets as a "view filter"**: by classifying already-processed
  glyphs as base/marks and setting IgnoreBaseGlyphs + a mark set, a context rule can match two
  glyphs that are arbitrarily far apart in the buffer as if adjacent. This is the most important
  technique to borrow: our "transport" pass can match `A_unprocessed ... B_unprocessed` directly by
  making processed digits ignorable, instead of shuttling the value through every glyph.
  (It still needs one pass per column; it reduces rule count and glyph-state blowup.)
- Very long contexts are accepted (backtrack 8,160) and 4.5M rules load in Chrome and Firefox,
  so OTS and HarfBuzz will not be the binding constraint for a ~1,700-glyph font.
- **Shaping boundaries**: browsers shape one line at a time; the demo works around it with
  JS that replaces newlines with U+240A and relies on the font to reflow (limit 8,192 chars,
  160 rows, 252 chars/line). Safari is special-cased (`CSS.supports('-webkit-nbsp-mode','space')`),
  and the site recommends the non-blending WOFF2 for Safari. Expressions must stay on one line.
- Cost: ~1.5 ms per line for 222 passes on short lines. Our ~25-pass design should be cheap.

### 1.2 Addition Font (Myles C. Maxfield, "Litherum" blog), March 2019
- https://litherum.blogspot.com/2019/03/addition-font.html [P]
- Input `=1234+5678=` -> `6912`. 14 glyphs, 75 shaping rules, 32 KB. Custom DSL compiled to
  **recursive Type 5 lookups** (a lookup that calls itself = tail recursion = loops).
- Algorithm: parse/validate via recursion with a flag glyph; **pair digits by interleaving**
  (`1234+5678` -> `15263748+`) using a swap primitive (Type 5 with n^2 rules each calling a Type 1);
  pad the shorter operand with 0; add pairs with a carry table (`addPair { 1 1 1: 1 1; ...}`);
  strip leading zeros.
- **Did not work on stock engines**: needed HarfBuzz with `HB_MAX_NESTING_LEVEL` raised from 6 to
  4,294,967,294, all limits in `hb-buffer.hh`/`hb-machinery.hh`/`hb-ot-layout-common.hh` x10, and a
  `break` in `apply_lookup()` removed. DirectWrite is not Turing complete in this sense because a
  nested match must lie inside the outer match.
- Lessons: (a) interleaving operands is the classic way to solve alignment, but it needs O(N)
  swap steps, which is the same O(N) pass cost we pay with transport; (b) recursion is a dead end
  for stock browsers; (c) the n^2-space swap and 16-bit offset concerns are real (use Extension).

### 1.3 Numderline (Tristan Hume), 2019-10
- https://thume.ca/numderline/ ; source https://github.com/trishume/numderline (patcher.py) [P];
  write-ups https://thume.ca/2019/11/02/numderline-grouping-digits-using-opentype-shaping/ and
  https://blog.janestreet.com/commas-in-big-numbers-everywhere/ (2019-10-14). Note: FontForge cannot
  compile `reversesub` (use fontTools feaLib).
- Mechanism (from `patcher.py` `gen_feature`, all in `calt`):
  ```
  sub @digits' @digits @digits @digits by @nd0;   # mark digits of numbers with >= 4 digits
  sub @nd0 @digits' by @nd0;                       # L->R propagation: backtrack sees output
  reversesub @nd0' @nd0 by @nd1;                   # R->L counter mod 6, lookahead sees output
  reversesub @nd0' @nd1 by @nd2;
  ... reversesub @nd0' @nd6 by @nd1;
  ```
  70 glyph copies (`nd{0..6}.{0..9}`); group position = count mod 6 gives underline every 3 digits.
  No digit-count limit. Works in browsers, many native apps, Kitty; not in Sublime Text 3 or iTerm2.
- Lessons: direct, shipping evidence that (a) Type 6 forward rules see their own earlier output
  in backtrack and (b) Type 8 lookahead sees its own earlier output. Position-mod-k counting from
  the right is a solved one-pass problem. Note it uses `calt`, which some apps disable.

### 1.4 Font with built-in syntax highlighting (GlyphDrawing.Club blog, c. 2024)
- https://blog.glyphdrawing.club/font-with-built-in-syntax-highlighting/ [P]
- COLR colour copies of each letter + `calt` find-and-replace of keywords (Monaspace Krypton based);
  behdad suggested chaining contextual substitutions into a single "colour this letter" Type 1 lookup.
  Notes that multi-line constructs fail because lines are shaped separately.
- Related: KV Rajeesh and CV Radhakrishnan, "An OpenType font with built-in TeX syntax highlighting",
  TUGboat 46:2 (2025), https://www.tug.org/TUGboat/tb46-2/tb143rajeesh-colorfont-syntax.pdf,
  doi:10.47397/tb/46-2/tb143rajeesh-colorfont-syntax (COLRv0/v1, works in browsers and LuaHBTeX). [P listing]
- Lesson: COLR-based display of computed state (our LCD-style result glyphs) is well trodden.

### 1.4b glyph-machine (agustingianni), created 2026-10-17
- https://github.com/agustingianni/glyph-machine (README verified [P]; 0 stars; numbers not reproduced).
- **Calculator** (`docs/calc/`, `src/build_calc.py`): seven-segment GSUB font that evaluates
  `12+34-5` left to right with `+ - *`, but **only on values 0..99** (value glyphs `v0..v99`,
  digits joined by `sub v{x} v{d} by v{10x+d}`; out-of-range result shows `E`; up to 8 operators,
  fixed 8 passes; leftmost-only firing via `ignore sub @NUM @OP @NUM' @OP' @NUM'`). It is a lookup
  table over a bounded value set, with no positional carry, so it **does not solve alignment or
  arbitrary precision**. It deletes the `=` instead of keeping it.
- **Game of Life** (48x20, 3 GSUB lookups per generation, up to 120 generations selected by a `TIME`
  axis via FeatureVariations): runs in Chromium, Firefox **and WebKit** (Playwright builds). This is
  evidence that a multi-hundred-pass GSUB pipeline runs on CoreText too. Author notes CoreText is
  slow at glyph replacement, so passes only replace a glyph when its value changes.
- **MD5**: Firefox via Graphite (integers in slot attributes); **Safari via AAT `morx` with 2,690
  state machines** (a bit-tape); Chrome runs neither. So morx is a viable Safari-only path if GSUB
  semantics on CoreText disappoint.
- Lessons: `ignore sub` guards for "act once per pass"; avoid no-op replacements for CoreText speed;
  test via Playwright Chromium/Firefox/WebKit and cross-check against a reference (they checked
  1,334 MD5 messages).

### 1.5 Fontemon (Michael Mulet / coderelay.io), 2021
- https://www.coderelay.io/fontemon.html ; write-up https://github.com/mmulet/code-relay/blob/main/markdown/HowIDidIt.md [P]
- A choose-your-own-adventure game: 4,696 frames, 314 sprites, 43 choices. Each keystroke advances
  the state by a **Type 4 ligature** `frame_k + key -> frame_k+1`; whole screens are single CFF
  glyphs built from charstring subroutines. The author states it is a finite-state machine, not a
  Turing machine: everything is precomputed.
- **Limit worth knowing**: the LookupList uses 16-bit offsets to Lookup tables. Even with every
  lookup reduced to ~18 bytes via Extension, Mulet computes a cap of **~3,277 lookups**
  (`n*20 - 16 <= 65536`). (Geist Mono Highlight's 3,603 lookups shows the exact ceiling depends on
  lookup record size, but it is in the low thousands.) For us, pass count is bounded by this.
- Pitfalls reported: OTS (Chrome) strips embedded bitmaps; CFF charstring arithmetic/storage
  operators are disabled by OTS; feaLib's `@class` expansion inside ligature rules silently
  collapses branches (order of ligature sets is not what the .fea suggests).
- Lesson: state-in-glyph-identity is the standard encoding; budget lookups, not rules.

### 1.6 llama.ttf (Søren Fuglede Jørgensen), 2024-06 and the HarfBuzz WASM shaper
- https://fuglede.github.io/llama.ttf/ ; repo https://github.com/fuglede/llama.ttf (moved to
  https://codeberg.org/fuglede/llama.ttf), created 2024-06-21. [P]
- A Llama inference engine compiled to WebAssembly inside the font's `Wasm` table, run by HarfBuzz's
  WASM shaper. Requires HarfBuzz built with `-Dwasm=enabled` plus wasm-micro-runtime, injected via
  `LD_PRELOAD` into gedit/GIMP.
- **WASM shaper status (2026-12)**: still `option('wasm', type: 'feature', value: 'disabled',
  description: 'Enable WebAssembly shaper backend (experimental)')` in HarfBuzz `meson_options.txt`
  (https://github.com/harfbuzz/harfbuzz/blob/main/meson_options.txt; docs
  https://github.com/harfbuzz/harfbuzz/blob/main/docs/wasm-shaper.md). Introduced in HarfBuzz 8.0
  (2023). No browser enables it; I found no evidence of Chrome, Firefox or Safari shipping it.
  A 2026 out-of-bounds write in it (CVE-2026-113679, HarfBuzz 8.0.0-14.6.0, NVD published
  2026-10-20) makes browser adoption less likely, not more. [P]
- Lesson: WASM is not an option for a browser-portable calculator font; pure GSUB is the only route.

### 1.7 "Fonts are Turing complete" claims and their bounds
- Source of the claim: Maxfield 2019 (section 1.2): recursive Type 5/6 lookups give tail recursion
  and loops; HarfBuzz and CoreText allow it, DirectWrite restricts nested matches to the outer span.
  Malte Ubl's 2026 tweet ("Thanks PostScript for deciding that turing complete fonts were fine") is a
  joke; Sulat checked that Geist Mono Highlight uses no PostScript/CFF computation. [S]
- AAT `morx`: contextual/insertion/ligature subtables are explicit finite-state machines over glyph
  classes (https://en.wikipedia.org/wiki/Apple_Advanced_Typography). I found **no published proof**
  that `morx` is Turing complete; each subtable is an FSM pass, so a fixed chain is a fixed cascade
  of transducers, same as GSUB. [U for any stronger claim]
- **Practical bounds today** (HarfBuzz `src/hb-limits.hh`, main, release 15.2.0 of 2026-11-19) [P]:
  `HB_MAX_NESTING_LEVEL 64` (was 6 in 2019), `HB_MAX_CONTEXT_LENGTH 64` (a rule whose *input*
  sequence is longer never applies; backtrack/lookahead are not capped by this, cf. Geist's 8,160),
  `HB_BUFFER_MAX_LEN_FACTOR 512` with `HB_BUFFER_MAX_LEN_MIN 65536` (buffer may grow to 512x input),
  `HB_BUFFER_MAX_OPS_FACTOR 65536` with `HB_BUFFER_MAX_OPS_MIN 524288` (operations per input char;
  the comment cites Duployan fonts at ~4.3K ops/char), `HB_MAX_LOOKUP_VISIT_COUNT 35000`.
  So "Turing complete" is true only in the sense of bounded-space, bounded-time computation.
- **Graphite** (SIL): a rule-based smart-font language with its own passes; supported in Firefox
  since v11, enabled by default from v22, briefly disabled in 45.0.1 after security issues and
  re-enabled in 49 (https://en.wikipedia.org/wiki/Graphite_(smart_font_technology),
  https://wiki.mozilla.org/Security/Reviews/Firefox/Graphite). Chrome and Safari do not support it;
  Tor Browser disables it. Firefox's current `StaticPrefList.yaml` still has
  `gfx.font_rendering.graphite.enabled: true` (reported by a sub-agent; not re-checked by me). Not portable, so irrelevant except as a
  Firefox-only fallback.
- Other "computing font" claims (Tetris in a font, etc.) found only via forum posts and all relied on
  the WASM shaper; not verified. A GSUB Game of Life exists (glyph-machine, 1.4b); no sorting or
  Brainfuck GSUB font found. [U]

---

## 2. Theory and security

### 2.1 Academic literature on the computational power of shaping
- I found **no peer-reviewed paper** that formally analyses the computational power of OpenType
  GSUB/GPOS, AAT `morx` or Graphite. The relevant literature is (a) practitioner write-ups (Maxfield
  2019, Mulet 2021, Hume 2019, the Geist demo) and (b) a TUGboat applied article (Rajeesh and
  Radhakrishnan 2025, section 1.4). A formal treatment of "a lookup list is a cascade of sequential
  transducers" would itself be a publishable contribution of this project. [searched; U for absence]

### 2.2 Formal-language results we rely on (canonical citations, DOIs checked via Crossref)
- C. C. Elgot and J. E. Mezei, "On Relations Defined by Generalized Finite Automata",
  IBM J. Res. Dev. 9(1), 1965, doi:10.1147/rd.91.0047. Rational functions are closed under
  composition, and every rational function = a left-to-right sequential function composed with a
  right-to-left one.
- M.-P. Schützenberger, "A remark on finite transducers", Information and Control 4, 1961,
  doi:10.1016/S0019-9958(61)80006-5. Origin of bimachines (a left and a right automaton read the word
  and a combined output function emits each letter), the natural model of "one Type 6 L->R pass +
  one Type 8 R->L pass".
- C. Choffrut, "Une caractérisation des fonctions séquentielles et des fonctions sous-séquentielles
  en tant que relations rationnelles", TCS 5, 1977, doi:10.1016/0304-3975(77)90049-4. Twinning
  property: decides when a rational function is sequential.
- M. Mohri, "On the Use of Sequential Transducers in Natural Language Processing", in Roche and
  Schabes (eds.), *Finite-State Language Processing*, MIT Press 1997, doi:10.7551/mitpress/3007.003.0014.
- Standard facts used: addition of two aligned numbers written LSB-first is sequential (carry is
  the state); written MSB-first it is rational but not sequential (needs a R->L pass, i.e. our Type 8
  carry pass); multiplication is not rational; the copy relation {(w, ww)} is not rational.

### 2.3 Security and sanitizer constraints
- **OTS** (OpenType Sanitizer, used by Chrome and Firefox for web fonts; https://github.com/khaledhosny/ots,
  v9.3.0, 2026-08-04) [P source]: rejects WOFF2 whose decompressed size exceeds 300 MB or any table
  over 150 MB (`OTS_MAX_DECOMPRESSED_FILE_SIZE`, `..._TABLE_SIZE` in `src/ots.h`); validates every
  glyph ID in GSUB against `maxp.numGlyphs`, every offset and count, class values, feature indices.
  It has no cap on lookup count or rule count that I could find. A past OTS bug rejected a valid
  13-component ligature (Firefox 77 fix, https://bugzilla.mozilla.org/show_bug.cgi?id=1634834): OTS
  bugs can silently drop our GSUB, so test the WOFF2 in every browser and check the console.
- OTS also strips/neuters some features (embedded bitmaps, CFF arithmetic operators; Mulet 2021).
  COLRv0/v1 and CPAL pass (Geist Mono Highlight ships COLRv1).
- **HarfBuzz CVEs relevant to heavy GSUB**: CVE-2023-25193 (NVD 2023-02-04): "O(n^2) growth via
  consecutive marks during the process of looking back for base glyphs when attaching marks" in
  `hb-ot-layout-gsubgpos.hh` through 6.0.0 (I did not trace the exact fix commit).
  Lesson: long skip-over-ignored-glyph scans are a known DoS vector, and HarfBuzz charges them
  against `max_ops` (see `buffer->max_ops -= ...` sites in `hb-ot-layout-gsubgpos.hh`); keep runs short.
  CVE-2026-113679 (WASM shaper OOB write, above). CVE-2024-56732 (heap overflow in
  `hb_cairo_glyphs_from_buffer`, not GSUB). Older OSS-Fuzz GSUB ligature heap overflows (2022).
- **Fonts as attack surface**: Mateusz Jurczyk, "One font vulnerability to rule them all",
  Google Project Zero, 2015-07 (https://googleprojectzero.blogspot.com/2015/07/one-font-vulnerability-to-rule-them-all.html)
  and "A year of Windows kernel font fuzzing" (2016,
  https://googleprojectzero.blogspot.com/2016/06/a-year-of-windows-kernel-font-fuzzing-1_27.html).
  This history is why browsers sanitize web fonts with OTS and shape in a hardened, op-metered engine.
- Blink word-cache pitfall (historical, 2015 design doc
  https://www.chromium.org/teams/layout-team/eliminating-simple-text/ and
  https://codereview.chromium.org/1192223002): Blink shapes word-by-word between spaces
  *unless* the font references the space glyph in GSUB/GPOS. If we ever allow spaces inside
  expressions, the space glyph must appear in our lookups (or Blink may cut the run at spaces).
  Current Blink code not re-checked [S]; hb-semantics/coretext-dwrite tracks should confirm.

### 2.4 What a fixed number of passes can compute (synthesis)
- A GSUB lookup without recursion, with bounded context, applied L->R (Types 1,2,4,5,6) or R->L
  (Type 8), with LookupFlag skipping, is a sequential / co-sequential finite-state transduction of
  the glyph string; a feature is a composition of such passes. Rational functions are closed under
  composition (Elgot and Mezei 1965), and every rational function is a left-sequential function
  followed by a right-sequential one (Elgot-Mezei / bimachine decomposition). So **any fixed lookup
  list computes a rational function**.
- The map `A+B=` -> `A+B=C` is not rational when |A|, |B| are unbounded: restricted to B = 0^n it
  contains the copy map w -> w...w, and the range of a rational function on a regular domain is
  regular, while {w#w} is not. Hence **the pass count must grow with N** (or the rule count must
  grow exponentially, using long contexts to memorize operand prefixes). For a fixed N=20 target,
  O(N) passes is the right design; LSB-first carry itself costs only one Type 8 pass.
- Bounded N lets us trade passes for rules: e.g., 2-column or 3-column transport per pass multiplies
  rule count by ~10-100x per extra column. Geist's 4.5M rules show the rule budget is large.

---

## 3. Fact-check of the pasted memo

| # | Claim | Verdict | Evidence |
|---|---|---|---|
| 1 | gpu-lexer model card describes a "hierarchical tree classifier" with 41,609 training parameters, 41,321 reachable quantized weights in its browser projection, nine output categories | **TRUE but STALE** | Exact wording existed in `MODEL_CARD.md` from the first commit 3bf1085 (2026-09-09) through ba433b9 (2026-11-14): "a format-9 hierarchical tree classifier. It has 41,609 training parameters; the browser projection retains 41,321 reachable int6 weights". Since c881f57 (2026-11-17) and in the current card (cdf125f, 2026-12-02) it reads "32 hidden channels and a 176-unit classifier. It has **50,969** training parameters; the browser projection retains **50,681** reachable **int5** weights (31,676 packed bytes)". Nine labels (plain, comment, string, number, keyword, type, function, constant, operator) are TRUE in all versions. The font itself embeds a "compressed version" with weights quantized to -4..4 (Sulat [S]; demo page [P]), so neither parameter count describes the font. Sources: https://github.com/vercel-labs/gpu-lexer/blob/main/MODEL_CARD.md , https://github.com/vercel-labs/gpu-lexer/commits/main/MODEL_CARD.md |
| 2 | "Geist Mono Highlight" translates the classifier into a very large collection of substitution rules (citing MODEL_CARD.md and the Sulat article) | **TRUE (substance); MISATTRIBUTED (first citation)** | The font binary has 4,488,860 GSUB rules in 3,603 lookups (measured, section 1.1). Sulat says "about 4.7 million glyph replacement rules" (my count differs by ~5%, likely counting method or font revision). The demo page says "We built a compressed version of gpu-lexer into Geist Mono. The browser runs this model on the CPU ... as it shapes text with OpenType." However the gpu-lexer repo (README, architecture.md, MODEL_CARD.md, file tree) contains **no mention** of the font, GSUB, or OpenType; the only font files there are video assets. The MODEL_CARD citation supports claim 1 only. The Sulat URL is real and supports claim 2. |
| 3 | "Geist's own implementation has demonstrated that browser shaping boundaries matter considerably" | **TRUE** | Demo page "Limitations": "While you edit, the browser can split the text at each visible line, which changes the colors"; the cross-line preview is a JS workaround limited to 8,192 characters, 160 rows, 252 chars/line (https://geist-mono-highlight.vercel.app/ , `demo.js` uses U+240A as a newline stand-in). Sulat measured 99% comment agreement on the opening line vs 49% on later lines. |
| 4 | GSUB lookup types: 1 single, 2 multiple, 3 alternate, 4 ligature, 5 context, 6 chained context, 8 reverse chaining (7 omitted) | **CORRECT BUT INCOMPLETE** | OpenType 1.9.1 GSUB enumeration: 1 Single, 2 Multiple, 3 Alternate, 4 Ligature, 5 Contextual, 6 Chained contexts, **7 Substitution extension**, 8 Reverse chaining context single ("Applied in reverse order, replace single glyph in chained contexts"). https://learn.microsoft.com/en-us/typography/opentype/spec/gsub . Omitting 7 matters for us: it is the only way past 16-bit offset limits, and Geist wraps all 3,603 lookups in it. Also worth noting: Type 8 can only do single substitutions and cannot call nested lookups; Type 3 is a no-op unless the app selects an alternate. |
| 5 | "We cannot assume that substitutions will automatically repeat until the expression is solved." | **TRUE** | Spec: "During text processing, a client applies a lookup to each glyph in the string before moving to the next lookup ... To move to the 'next' glyph, the client will skip all the glyphs that participated in the lookup operation" (GSUB spec, same URL). There is no fixpoint iteration; each lookup is one pass. Repetition only via nested (recursive) lookups, which HarfBuzz caps with `HB_MAX_NESTING_LEVEL` = 64 today (was 6 in 2019; https://github.com/harfbuzz/harfbuzz/blob/main/src/hb-limits.hh) and which DirectWrite restricts to the outer match span (Maxfield 2019). Note the baseline's nuance: within one pass, Type 6 backtrack and Type 8 lookahead *do* see earlier output, so a single pass is a full transducer, not a single local rewrite. |

**Note on claim 1 provenance**: the memo's numbers match the card as it stood before 2026-11-17, so
the memo was likely written from an older snapshot or a secondary source quoting one. Nothing
fabricated, but the memo's implicit link "41K-parameter classifier -> font" is wrong: the font holds
a separately compressed model whose size Vercel has not published (Sulat: "The company hasn't
published a score for the smaller one in the font").

---

## 4. Consolidated lessons for our design

1. **Novelty**: no prior work does stock-browser arbitrary-length positional arithmetic in GSUB.
   Maxfield's addition font needed a patched HarfBuzz; Geist does fixed-depth unary arithmetic.
   Our N+1-pass transport design has no direct precedent; claim it carefully as new.
2. **Type 8 lookahead sees same-pass output; Type 6 backtrack sees same-pass output** -- Numderline's
   correctness depends on both, and it works in browsers (Geist also uses 27 Type 8 lookups, though I
   did not check whether it depends on this). Baseline assumption supported by prior art;
   still verify per engine (HarfBuzz, CoreText, DirectWrite) in the spike.
3. **Use `rlig`** for the whole pipeline (Geist does): required, on by default, not disabled by
   `letter-spacing` (CSS Text 3: UAs "should not apply optional ligatures" when spacing is non-zero,
   https://www.w3.org/TR/css-text-3/) or `font-variant-ligatures: none`. Also recommend
   `font-kerning: none` in demo CSS as Geist does. Register the feature under DFLT and latn.
4. **Wrap all lookups in Extension (Type 7)**; budget the lookup count (low thousands max, see 1.5).
5. **Mark-filtering-set "view filters"** (LookupFlag 0x10 + IgnoreBaseGlyphs 0x02, GDEF classes):
   let a transport rule see `A_next ... B_next` across processed glyphs. Candidate simplification of
   the baseline transport step (fewer rule copies per carried digit), but watch HarfBuzz's op budget
   on long skips (CVE-2023-25193 history).
6. **Alignment strategy options from prior art**: (a) Maxfield interleaving (pair digits by O(N)
   swaps); (b) Numderline-style R->L position labelling (one Type 8 pass gives each digit its position
   mod k, or exact position up to a bound N with N glyph copies per digit) so that column-matching
   becomes "same position label", which could let one pass match `A_p ... B_p` for a *fixed p* via
   skipping; still O(N) passes overall, consistent with the rationality argument in 2.4.
7. **Single line only**: browsers shape per line (and Blink may split runs further). Document that the
   expression must not wrap; consider `white-space: nowrap` in the demo.
8. **Size is not the bottleneck**: Geist's 49,563 glyphs / 5.2 MB GSUB / 4.5M rules load in Chrome
   and Firefox; our ~1,700 glyphs is tiny. Glyph-ID ceiling is 65,535.
9. **Performance**: Geist's 222 passes cost ~1.5 ms per short line in Chromium; our ~25 passes over
   ~60 glyphs should be well under 1 ms.
10. **Do not rely on recursion** (nesting 64 in HarfBuzz, restricted in DirectWrite) or on WASM
    (disabled everywhere) or on Graphite (Firefox only).
11. **Safari is the unknown**: Geist's site special-cases WebKit and was not tested in Safari by Sulat.
    CoreText behaviour must come from the coretext-dwrite track and the spike.
