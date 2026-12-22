# RT2: Red-team attack on robustness, scale and the silent GSUB drop

Red team 2. Brief: prove the calculator font will NOT work, by attacking (1) the HarfBuzz
sanitizer "GSUB drop", (2) wrong answers, (3) performance and DoS, and (4) the scale claims.
Everything below was measured on this Mac on 2026-12-23 unless it is marked INFERRED.

## 0. Method and tools

- **Instrumented HarfBuzz, six versions.** I built HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0,
  14.2.1 and 15.2.0 from the tags (amalgamated `harfbuzz.cc` with clang++). I patched
  `hb_sanitize_context_t::sanitize_blob` to print, per table:
  - the table's byte size;
  - the sanitizer budget;
  - the ops actually used, measured once with an unlimited budget so that a failing font also
    reports its real cost;
  - the subtable count, and whether the table passed.

  A second patch records the shaping `max_ops` left when `leave()` runs.
  - Code: `/private/tmp/claude-501/s/953631655332/scratchpad/redteam-robustness/hb/`
    (`patch.py`, `shape.cc`, `shape2.cc`, `shape3.cc`, binaries `shape*-<version>`).
- **Scripts** in `/private/tmp/claude-501/s/953631655332/scratchpad/redteam-robustness/`:
  - `sanreport.py`: sanitizer margin per font and version;
  - `covstats.py`: static model of the coverage-reference cost;
  - `reorder.py` and `fragment.py`: glyph-order variants;
  - `vercmp.py`, `digits.py` and `divres.py`: cross-version output diffs;
  - `addrlig.py`: registers lookups under rlig + rclt + calt, as D17 prescribes;
  - `toext.py`: Type 7 wrapping;
  - `roundtrip.py`: WOFF2 round trip;
  - `recompile.py`: rebuilds GSUB with fontTools 4.53.1 and with 4.69.1 (installed in `ftnew/`).
- **Browsers:** headless Chrome and Firefox, driven by a copy of the browser-integration
  driver (`browser/drive.mjs`). Pages and screenshots are in `www/`.
- **Other engines and validators:**
  - CoreText: the coretext-dwrite `ctshape` binary;
  - OTS: `python3.12 -m ots`;
  - subsetters: `hb-subset` 14.2.1 and `pyftsubset` (fontTools 4.53.1).
- **Fonts:** copies of every `.ttf` in `research/artifacts/arith-design/` and `prototype/build/`.
  No project file was modified.
- **Fuzzing:** a helper fuzzed every font family with adversarial Unicode, operator and layout
  inputs. Raw results are in `fuzz/FINDINGS_ALL.json`. I re-checked every fuzz claim cited below
  myself.

### 0.1 The sanitizer budget, exactly (SOURCED)

- **HarfBuzz ≥ 2.8.0** (checked in 2.8.2, 2.9.1, 3.0.0, 3.4.0, 5.3.1 … 15.2.0):
  - Budget: `max_ops = clamp(64 × table_bytes, 16384, 0x3FFFFFFF)` (`hb-sanitize.hh:236-241` in 14.2.1).
  - Cost: every `check_range` / `check_array` charges **the bytes it covers**
    (`(this->max_ops -= len) > 0`, `hb-sanitize.hh:284`). `check_struct` is free on 64-bit.
  - Sharing: shared offsets are re-sanitized once **per reference**. There is no memoisation.
  - Subtable cap: `HB_SANITIZE_MAX_SUBTABLES = 0x4000` is counted per LookupList entry.
- **HarfBuzz ≤ 2.7.x** (2.6.4 and 2.7.4 checked):
  - Budget: `max(8 × table_bytes, 16384)`.
  - Cost: **one op per `check_range` call**, whatever its size (`this->max_ops-- > 0`).
  - There is no subtable cap.
  - This is a different failure model. Byte padding buys only 8 ops per byte here, against 64 in
    newer versions.
- **What fails, and how:** if the budget runs out, the GSUB blob is replaced by the empty blob.
  No feature runs, not even Type 8, and no error is reported.
- **Who still runs ≤ 2.7 (INFERRED, check with the distribution package lists):**
  - Ubuntu 22.04 LTS, Debian 11 and RHEL 9 ship system HarfBuzz 2.7.4. LibreOffice, GTK/Pango
    and Qt applications use it there.
  - Android ≤ 11/12 native text also uses an old HarfBuzz.

## 1. GSUB-drop margin, the numbers first

`used/budget` is the sanitizer ops the GSUB really needs divided by the ops it is allowed.
Above 1.000 the GSUB is silently dropped. Margin = 1 / (used/budget).

| font | GSUB bytes | 2.6.4 (old model) | 3.4.0 | 14.2.1 | 15.2.0 | modern margin |
|---|---|---|---|---|---|---|
| addmul8 / 20 / 50 | 15 K / 31 K / 94 K | 0.060 / 0.046 / 0.028 | 0.067 / 0.070 / 0.056 | 0.058 / 0.063 / 0.052 | same | 16–19× |
| mulnn10 | 126 K | 0.065 | 0.134 | 0.125 | 0.125 | 8× |
| **mulnn20** | 210 K | 0.135 | **0.273** | **0.253** | 0.252 | **3.7–4.0×** |
| **mulnn30** | 343 K | 0.176 | **0.357** | **0.330** | 0.330 | **2.8–3.0×** |
| div20 / div120 | 20 K / 195 K | 0.039 / 0.011 | 0.022 / 0.018 | 0.016 / 0.016 | same | 55–62× |
| transport N20 | 12 K | 0.403 | 0.217 | 0.142 | 0.189 | 5.3× |
| transport N50 | 13 K | **0.950** | 0.514 | — | 0.450 | 1.9× (1.05× on 2.6.4) |
| **transport N100 (no padding)** | 13 K | **1.816 DROPPED** | **0.984** | 0.640 | **0.865** | **1.02× on 3.4.0** |
| transport N200 / N400 (padded) | 34 K / 76 K | **1.382 / 1.234 DROPPED** | 0.759 / 0.682 | 0.497 / 0.448 | 0.670 / 0.603 | 1.3–1.5× |

Sources:
- `sanreport1.txt`;
- the hb-shape-style check `shape-2.6.4 GlyphCalc-N100.ttf -t 129+871=`, which returns the plain
  input `one two nine plus eight seven one equal`.

---

## 2. Objections

### O1. Under D17 (rlig + rclt + calt), the font computes TWICE in Arabic-script text, and Chrome shows wrong numbers even with the D18 isolation fix. **FATAL**

- **Claim:**
  - HarfBuzz's Arabic shaper adds a GSUB pause after `rlig`, for script Arabic only
    (`hb-ot-shaper-arabic.cc:228-236` in 14.2.1). `rlig` and `calt`/`rclt` then fall in
    **different stages**.
  - HarfBuzz removes duplicate lookups only within a stage, so a lookup registered under rlig and
    calt runs twice and the result is inserted twice.
  - D17's test ("a lookup listed under several features still runs only once") was done only with
    the default shaper.
- **Evidence (hb-shape 14.2.1, `--script=arab --direction=ltr`):**
  - prototype `GlyphCalc-N20.ttf` (calt + rlig): `129+871=` gives `… res.1 res.0 res.0 res.0 res.1 res.0 res.0 res.0`, displayed as **`129+871=10001000`**;
  - `5-9=` gives `-4-4`;
  - `100-1=` gives `9999`.
  - The fixed-frame fonts re-registered per D17 (`addrlig.py`):
    - addmul20: `129+871=` gives **`10001000`**;
    - mulnn20: `12*34=` gives **`408408`**;
    - div20: `129/7=` gives **`18r318r3r3`**.
  - Every other script tried (latn, hebr, deva, thai, mymr, khmr, hang, syrc, mong) gives one
    result.
- **Evidence (browser):** `www/arab.html` and `www/arab2.html`, Chrome 159:
  - `<p dir=rtl>المجموع <span dir=ltr style="unicode-bidi:isolate">129+871=</span>` renders
    `129+871=10001000` (screenshot `www/arab-chrome.png`, rows 3–4; the LRI…PDI form fails the
    same way).
  - Measured widths: addmul20-rlig is 384 px against 288 px in Latin text; mulnn20-rlig is
    288 px against 216 px.
  - Firefox renders the same rows correctly (`www/arab-firefox.png`).
  - With no isolation, both browsers give no result.
- **Who is exposed:** Arabic, Persian, Urdu, Pashto, Sorani, Sindhi and Uyghur pages, and any
  digits that inherit Arabic script from nearby text.
- **To refute:**
  - register every lookup under **exactly one** feature that survives in every shaper and CSS
    setting, or prove that no shaper splits the stages;
  - pass a test matrix of `--script` over every HarfBuzz shaper (arab, hebr, indic, USE, khmr,
    mymr, thai, hang, syrc) × {rlig, rclt, calt} × Chrome/Firefox/Safari, with Arabic-script
    paragraphs.
  - If calt-only is chosen, show that D7's letter-spacing and `font-variant-ligatures` cases still
    work.

### O2. The modern margin of the N×N multiplier rests on one undocumented glyph-ID property. A glyph-order change drops the whole GSUB in Chrome and Firefox. **MAJOR (silent and all-or-nothing)**

- **Claim:** almost all of mulnn's sanitizer cost comes from one wildcard Coverage (`@LAYOUT`,
  3,834 glyphs):
  - it is referenced **82,620 times** in mulnn30 (37,080 in mulnn20) by the long Format-3
    backtracks;
  - it costs only 82 bytes per reference because its glyph IDs happen to form 13 ranges;
  - anything that fragments the class multiplies the cost.
- **Evidence:**
  - **Cost model:** `covstats.py` predicts 7.22 M ops for mulnn30. The instrumented sanitizer
    measures 7.24 M.
  - **Fragmentation:** `fragment.py` moves K glyphs that are not in the class into its ID range.
    This is a pure permutation, so the semantics are identical.

    | variant | used/budget (14.2.1) |
    |---|---|
    | mulnn20, K=20 / 40 / 60 / 100 | 0.374 / 0.693 / **1.011 DROPPED** / 1.652 |
    | mulnn30, K=20 / 40 / 60 / 100 | 0.501 / **0.941** / **1.379 DROPPED** / 2.254 |
  - **Random glyph order** (`reorder.py random`): mulnn20 reaches **10.8× the budget, DROPPED** in
    14.2.1 and 15.2.0.
  - **The drop, confirmed:**
    - `hb-shape variants/mulnn20-frag60.ttf --text='12*34='` returns `[one|two|asterisk|three|four|equal]`;
    - headless **Chrome and Firefox** both report the font `loaded` but render 144 px (input only)
      against 216 px (`www/drop.html`).
  - **What does not catch it:** OTS passes every dropped variant (`ots/`), and **CoreText still
    computes them** (`ctshape … glyphs=82`).
  - **Format-1 worst case:** if the class were stored as Format 1, mulnn30 would cost
    82,620 × 7,672 B ≈ 634 M ops against a 22 M budget (29× over).
- **Why it is plausible:** the v2 roadmap (D20) merges the operators into one font of about
  7,500 glyphs. D19 requires per-operator `@LAYOUT_<op>` classes that exclude other operators'
  glyphs. Overlapping classes cannot all be contiguous unless the glyph order is designed for it.
  The order the build tool emits is unspecified.
- **To refute:**
  - a build-time assertion (CI) that recomputes `Σ refs × coverage bytes / (64 × GSUB bytes)` and
    fails above, say, 0.25;
  - a v2 merged font measured with this instrumented sanitizer, with margin ≥ 4× in 2.8+ and in
    the 2.6/2.7 model;
  - or a structure that cuts the 82 k references, such as Format-2 class-based chains or a shared
    "ANY" class.

### O3. The transport fallback is at the edge of the budget even below the N>100 padding threshold, and newer HarfBuzz spends MORE ops. **MAJOR**

- **Claim:**
  - Padding is switched on only for N > 100 (`prototype/README.md`), yet N=100 already uses
    **98.4%** of the budget in HarfBuzz 3.4.0 and **86.5%** in 15.2.0.
  - HarfBuzz 15.2.0 spends 35% more sanitizer ops than 14.2.1 on the same bytes (0.865 against
    0.640). The margin shrinks as HarfBuzz is upgraded.
  - Under the ≤ 2.7 model, padding barely helps: N=200 and N=400 with padding are still dropped
    (1.38× and 1.23×), and N=50 is at 95%.
- **Evidence:** the table in §1 and `sanreport1.txt`; `shape-2.6.4 GlyphCalc-N100.ttf` returns
  the plain input.
- **To refute:** pad from a measured margin, not from N, checking it against all three cost
  models, or retire the transport design (D22 already demotes it).

### O4. The fixed frame makes `max_ops` headroom inversely proportional to expression length. Packed short expressions exhaust it and render garbage. **MAJOR**

- **Claim:**
  - `max_ops` = 4096 × input characters in 12.0–15.1.
  - A fixed-frame expression costs ops in proportion to the frame (about N or N²), however short
    it is. `1/7=` in div120 costs about 15.9 k ops, against a budget of 20 k for its 5 characters.
- **Evidence** (`vercmp/divpack.txt`: 2,000 copies of `1/7=` joined with `x`, one shaping run):

  | font | 14.2.1 max_ops use | result |
  |---|---|---|
  | div120 | 77% | correct |
  | div160 (built with the project's `build_divider.py`) | **100%, exhausted** | every one of the 2,000 expressions shows **no digits**, and the buffer holds 246,401 `sa0` + 72,050 `slot` + 1,549 `sa1` glyphs with 600-unit advance and display "?" (`divres.py`) |
  | div160 in 15.2.0 (budget 16× larger) | — | all 2,000 correct (`0r1`) |
  | div200 | **100%** | same failure |

  - So D19's claim that "the longest window is 2N+3 (403 glyphs at N=200), well under the
    verified 1,000" is not the binding limit: `max_ops` is.
- **Related on older engines:**
  - HarfBuzz 2.6.4: `max_len` = 32× input, so the same packed line in div120 produces **no
    results at all** (9,999 glyphs out).
  - mulnn30 exhausts 2.6.4's `max(64·len, 1024)` budget even for a single `12*34=` (1024/1024
    used). Nested calls are then silently skipped, ZEROS never runs, and the result displays as
    **`12*34=000000000000000000000000000000000000000000000000000000000408`**: 121 of 300 test lines
    differ (`vercmp/result.txt`). Values were still numerically right in every case I tried, but a
    pass skipped earlier in the pipeline would give wrong digits.
- **To refute:**
  - per-engine headroom ≥ 10× (as research/01 §11.2 itself requires) for the worst case of
    minimal expressions packed into one run, at the shipped N, in HarfBuzz 2.6, 3.4–11, 12–15.1
    and 15.2;
  - or a design whose per-expression cost scales with the actual operand length, not with N.

### O5. Performance DoS: every expression pays for the full frame, and ordinary digits pay too. **MAJOR**

- **Evidence**, browser layout time (`www/dos.html`, distinct expressions separated by spaces, so
  the word cache does not help):

  | content | Chrome | Firefox |
  |---|---|---|
  | 1,000 × `ddd*dd=`, mulnn20 | **11.8 s** main-thread block | 10.2 s |
  | 1,000 × `ddd*dd=`, mulnn30 | **37.8 s** | 32.3 s |
  | 200 × 20×20, mulnn20 | 1.6 s | 1.5 s |
  | 100 × 400-digit add, transport N400 | 5.9 s | 5.6 s |

  - **CoreText** is 2.5× slower than HarfBuzz: 100 × `9*9=` takes 2.5 s (mulnn20) and 8.0 s
    (mulnn30). 10,000 expressions would freeze a tab for minutes.
  - **HarfBuzz 14.2.1, single runs** (`vercmp/dos.txt`):
    - `1*1=` costs 12–14 ms in mulnn20 and 31–38 ms in mulnn30, the same as a 20×20 multiply.
    - **100,000 plain digits with no operator** take 577 ms (mulnn20), 936 ms (mulnn30), 184 ms
      (addmul50) and 146 ms (div120), against 8 ms for the transport font. Digit-heavy pages (tables,
      logs) become 20–120× slower to shape.
    - One 100 k-character `A+B=` line in transport N400 takes **7.4 s**.
  - **Memory and glyph blow-up:**
    - `1/7=` becomes 245 glyphs (div120);
    - 2,000 of them become 492 k glyphs;
    - mulnn30 turns each `9*9=` into 122 glyphs.
- **To refute:**
  - a measured per-expression budget, for example < 1 ms at the shipped N in every engine
    including CoreText;
  - a documented hard cap on expressions per run;
  - a 100 k-digit plain-text benchmark within 2× of a normal font.

### O6. Standard subsetting (`hb-subset`) silently breaks the fixed-frame fonts. **MAJOR**

- **Evidence:**
  - Command: `hb-subset <font> --glyph-names --text='0123456789+-*/=.,'` (HarfBuzz 14.2.1), then
    comparing glyph names line by line (`cmpshape.py`).
  - The GSUB shrinks:
    - div120: 195 K → 42 K, subtables 229 → 118;
    - addmul50: 94 K → 52 K.
  - **Results are lost:** 53 of 60 div120 cases and 48 of 60 addmul50 cases render plain input.
    Operands up to about 16 digits still work and longer ones don't, so a short smoke test passes.
  - `pyftsubset` gives correct output (0/60 diffs) but needed minutes per mulnn font (mulnn30:
    more than 6.5 CPU-minutes and about 20% of RAM when sampled).
- **Why it matters:** web-font services, build pipelines and document-embedding tools subset
  fonts.
- **To refute:** ship with `--no-subset` guidance and a self-test, or show which hb-subset option
  keeps the closure intact. Then test every N at full length after subsetting.

### O7. Wrong answers from the reader's point of view: grouping separators, times and exponents. **MAJOR**

- **Evidence** (Chrome, `www/sem-chrome.png`; the fuzz results show the same in hb-shape for every
  family):

  | input | renders | reader means |
  |---|---|---|
  | `1 000+2=` | `=2` | 1002 |
  | `1` U+202F `000+2=` (French grouping) | `=2` | 1002 |
  | `1:30+2=` | `=32` | |
  | `1e3+2=` | `=5` | |
  | `√9+2=` | `=11` | |
  | `10^2+2=` | `=4` | |
  | `1_000+2=` | `=2` | |
  | `log10*2=` (mulnn20) | `=20` | |

  - In the fixed-frame fonts, `,` is not in the cmap. Font fallback splits the run, so
    `1,000+2=` gives `=2` (addmul20) and `1,000*2=` gives `=0` (mulnn20). The transport font
    treats `,` as BAD and is safe here.
  - Any character that falls back to another font (U+202F, `:`, `^`, `√`, letters) cuts the
    expression, and the font then computes the fragment.
- **To refute:** a defined "operand start" rule that refuses to compute when the preceding
  character is a digit-group separator, a letter, or any glyph not in the font, which needs those
  characters mapped in the cmap. Then a browser test for each separator in CLDR.

### O8. Neither the cross-engine checks nor OTS stand in for HarfBuzz's own budget. Versions disagree. **MAJOR**

- **Evidence:**
  - Fonts that HarfBuzz drops (O2) pass OTS and still compute in CoreText.
  - A CI on Homebrew hb-shape 14.2.1 passes fonts that drop on 2.6/2.7 (O3) and fonts that
    exhaust `max_ops` only in 12.0–15.1 (O4).
  - Outputs differ across HarfBuzz versions for the same font:
    - mulnn30 on 2.6.4 shows leading zeros;
    - GlyphCalc-N100 on 2.6.4 shows no result;
    - div160 on 14.2.1 shows garbage, while 15.2.0 is correct.
- **To refute:** CI must run the instrumented-sanitizer margin check plus a shaping test on at
  least HarfBuzz 2.7.4, 3.4/8.x, 14.x and 15.2+, CoreText and DirectWrite.

### O9. The scale claims are right in lookup count but understate cost. **MINOR to MAJOR**

- **Lookup counts hold:**
  - 3N+5: mulnn20 has 65 feature lookups;
  - add/mul shared font: 11 lookups;
  - div: 7 lookups.
- **"N³ time":** measured 14.3 → 38.5 ms for 20 → 30 in 15.2.0, about N^2.5, so the claim
  roughly holds.
- **"50-digit add ≈ 0.9 ms" holds:** 0.66 ms measured.
- **Overstated:**
  - D21's "~172 ns per glyph per pass, a ~17-pass calculator costs ~3 µs per glyph" predicts
    about 0.9 ms for mulnn20's `1*1=` (82 glyphs × 65 passes). The measurement is **12 ms, 13×
    higher**. Long Format-3 backtracks with thousands of rules per pass are far costlier than the
    synthetic benchmark.
  - "Lookups with no matching glyph are almost free" (research/01 §10.2) is false for
    digit-heavy text (O5).
  - The fixed frame makes **every** expression cost as much as the largest (O4, O5). That fact is
    missing from D19.
- **To refute:** restate the costs as per-expression worst and best cases at the shipped N, plus
  the plain-digit overhead.

### O10. Smaller robustness defects. **MINOR**

- **RTL paragraphs:**
  - Latin-script expressions with direction RTL give no result (fuzz `RTL-visual-order`).
  - In Chrome without isolation the expression is visually scrambled (`=871+ 129`,
    `www/arab-chrome.png` row 2).
- **Leftover glyphs:** a reverted or exhausted expression leaves zero-width or "?" state glyphs
  behind (O4; research/07 bug 5).
- **Shaping budgets that are not near any limit:**
  - the nesting limit of 6 in HarfBuzz ≤ 2.x (the designs use one level);
  - the 16,384-subtable cap (the largest font uses 2,150).
- **Long backtracks on old HarfBuzz:** backtracks of up to 123 glyphs work in 2.6.4 (0 diffs for
  mulnn20, addmul50 and div120).

### O11. Build changes I tried that did NOT cause a problem (logged so the defenders can cite them)

- **WOFF2 round trip:** the GSUB bytes are identical (`roundtrip.py`). WOFF2 does not transform
  GSUB.
- **fontTools version:** recompiling mulnn20 from `.fea` with 4.53.1 and with 4.69.1 costs
  3,390,986 against 3,390,976 sanitizer ops (identical).
- **Type 7 wrapping (D8):** about 1% lower cost (0.253 → 0.249). Harmless.
- **pyftsubset:** sanitizer cost and output unchanged.
- **OTS** keeps the GSUB byte-for-byte in every font. Its context checks are only
  `glyph_count ≤ num_glyphs`.
- **The padded transport fonts N200 and N400** pass in 2.8+.
- **Plain-text fuzzing (helper, uharfbuzz, forced LTR/Latn):** about 1.9 M strings over the
  17 fonts, compared against each harness's oracle regex, gave **0** WRONG-NUMBER, SPURIOUS,
  MISSING or GARBAGE results.
  - The strings were random, token-level, Unicode (ZWJ/ZWNJ/SHY/BOM/LRM/VS16, fullwidth and
    Arabic-Indic digits) and long lines (2,000 expressions; 100 k-digit lines).
  - So the wrong answers in this report come from the environment (script context, run packing,
    engine version, subsetting, font fallback), not from the arithmetic logic itself.
  - Source: `fuzz/FINDINGS_ALL.json`.

---

## 3. Canary self-test: design, and what it would catch

**Proposed canary (browser):** on load, render off-screen, in the calculator font:
- `1+1=`, the maximum-length `9…9*9…9=`, and `1/7=`×K packed into one run;
- each inside the same `dir`/`lang`/script context as the real content, so a probe sits next to
  an Arabic word when the page is Arabic.

Measure each span's width with `getBoundingClientRect`. The expected width is known exactly,
because pads are zero-width and digits are 600 units. On mismatch:
- swap in a fallback (compute in JS, or show the plain input with a marker);
- log which probe failed.

**For non-JS hosts:** include a PUA "status" glyph whose default outline reads "CALC OFF". A
single GSUB rule replaces it with "CALC ON", so a dropped GSUB is visible in the document itself.

| failure | caught by width canary? |
|---|---|
| whole-GSUB drop (O2, O3) | **Yes**: it is all-or-nothing per font file, so any probe detects it (verified: 216 against 144 px). The PUA glyph also catches it in LibreOffice and similar hosts |
| Arabic double execution (O1) | **Only if the probe is in the same script context.** A Latin-context probe passes while Arabic content shows `10001000` |
| `max_ops`/`max_len` exhaustion (O4) | **Only for the probed run shape.** It depends on the real run's length and packing; a short probe passes. It cannot protect arbitrary user text |
| hb-subset truncation (O6) | Only with a full-length probe. A `1+1=` probe passes |
| leading zeros on 2.6/2.7 (O4) | Yes: width differs |
| Chrome line-break reshaping (research/07 bug 3) | No: it depends on the real line breaks |
| semantic misparse (O7) | No: the font is "working as designed" |
| native apps, PDF viewers, editors with no JS | Only the PUA status glyph, and only for a whole-GSUB drop |

**Verdict:** a canary reliably catches the GSUB drop, which is the failure the user asked
about. It does **not** catch the context-dependent wrong answers (O1, O4, O7), which are the
dangerous ones, because there the font is working on the probe and failing on the content.

---

## 4. What would change my mind

1. **Against O1:** a one-feature registration, with an every-shaper × every-browser matrix showing
   exactly one result.
2. **Against O2 and O3:** a CI gate on sanitizer margin (instrumented, all three cost models)
   with margin ≥ 4× for the shipped merged font.
3. **Against O4 and O5:** headroom ≥ 10× in the worst case of packed minimal expressions on every
   HarfBuzz era. Also a per-expression cost < 1 ms and plain-digit overhead < 2× at the shipped N,
   in Chrome, Firefox and Safari.
4. **Against O6 and O7:** documented distribution rules (no hb-subset) and a refusal rule for
   digit-group separators, letters and fallback characters, tested in browsers.

Reproduction: every command above runs from
`/private/tmp/claude-501/s/953631655332/scratchpad/redteam-robustness/`. The scratch folder may be
cleared; the scripts are short and are listed in §0.

---

## RT2 follow-up: v1 fonts

**What I tested.** `glyphcalc/fonts/GlyphCalc-Regular.ttf` and `GlyphCalc-Strict.ttf` as of
**2026-12-23 03:07:13**. I re-checked the mtimes at 03:10.
- An earlier snapshot (02:59:59) had byte-identical GSUB, glyph order and display maps. Only `head`
  differed. Every table below was re-run on the 03:07 files.
- SHA-1: Regular `97409988…`, Strict `5d72ed0a…`.
- The build is **rlig-only**, with DFLT and latn: 13 lookups in one `rlig` feature.
- Fonts: 2,074 glyphs each; GSUB 59 KB.
- Tools: the same six instrumented HarfBuzz builds, plus a new batch shaper (`hb/shape4.cc`) that
  outputs code-point clusters. The project's own decoder and oracle (`tests/testlib.py`) were run
  from a scratch copy.
- Scripts are in `/private/tmp/claude-501/s/953631655332/scratchpad/redteam-robustness/v1/`:
  - `v1test.py`: correctness;
  - `pack.py`: packed runs;
  - `dec1.py`: decoder for single cases;
  - plus `../www/v1dos.*` and `../www/v1arab.*` for the browser checks.

### F1. Sanitizer budget used

| | 2.6.4 (old model) | 3.4.0 | 8.0.0 | 11.0.0 | 14.2.1 | 15.2.0 |
|---|---|---|---|---|---|---|
| Regular | 4.8% | 3.0% | 2.2% | 2.2% | 2.2% | 2.2% |
| Strict | 4.8% | 3.0% | 2.2% | 2.2% | 2.2% | 2.2% |

**Glyph-order perturbation** (worst result over 2.6.4, 3.4.0, 14.2.1 and 15.2.0):

| perturbation | Regular | Strict |
|---|---|---|
| random order | 7.1% | 7.1% |
| alphabetical | 5.3% | 5.3% |
| fragmenting the most-referenced class with 50, 200 or 1,000 foreign glyphs | ≤ 6.6% | ≤ 6.6% |

So the margin is **≥ 14× even under adversarial glyph order** and ≥ 21× as shipped.
- Why it holds: the longest backtrack is only 43 glyphs, and coverage references total 2,594
  (against 82,620 in mulnn30).
- Subtables: 407/408, against the 16,384 cap.
- **O2 and O3 do not apply to v1.**

### F2. Correctness

- **Cases per font and version:** 13,090 (Regular) and 13,130 (Strict).
  - Random: 750 each of `+`, `−`/`-`, `×`/`*`, `÷`/`/`, lengths 1–20, all-9s and zeros.
  - Plus the project's lengths, maxlen, edge, RT1, multi, text and noise suites, and the RT2 O7
    misread cases.
  - Expected output comes from the project's oracle.
- **Result:** **100% correct, 0 no-result, 0 WRONG, 0 `hb_shape_full` failures, in all six
  versions, for both fonts.**
- **RT2 O7 misread cases (14.2.1):** `1 000+2=`, U+202F, `1,000+2=`, `1:30+2=`, `1e3+2=`,
  `10^2+2=`, `log10*2=` and `$10+2=` are all left untouched now.
- **Residuals:**
  - Regular `√9+2=` shows `11`. This is consistent with the documented "loose" policy: an
    uncovered character starts a new run. Strict leaves it alone.
  - Both fonts: `1` + 9×NBSP + `000+2=` shows `2`. The guard looks back only 8 spaces
    (`MAX_GUARD_SPACES`). This input is contrived. MINOR.

### F3. Arabic context

- **Script=Arab, direction RTL:** correct in all six versions. The 18 "WRONG" rows were my
  decoder seeing bracket mirroring (`(1+1=)` shown as `)1+1=(`), not arithmetic.
- **No double execution in any version**, because the font is rlig-only. **O1 is fixed.**
- **Script=Arab, direction LTR, HarfBuzz ≥ 2.8 (3.4.0 … 15.2.0):**
  - Every run of digits and operators is correct.
  - HarfBuzz still reverses an LTR run in an Arabic-script buffer **if the run contains a letter**
    (`hb_ensure_native_direction`, `hb-ot-shape.cc:610-628` in 14.2.1).
  - Strict then computes the reversed text: `x=12+3=` gives `x42=…`, and `=5÷7= ok` gives `2r1=…`
    (27 of 10,296 lines).
  - The harness forces script=Arab on lines that contain *Latin* letters, which a real
    script-itemizer never does.
  - **Chrome and Firefox render all of these correctly** (`www/v1arab-*.png`; for example
    `x=12+3=15`, `=5÷7=0r5` and `r=10÷4=2r2` in an Arabic RTL paragraph with an LTR isolate).
    Not a browser issue.
- **Script=Arab, direction LTR, HarfBuzz ≤ 2.7.x:**
  - The digit-run exception does not exist yet. It appears first in 2.8.2.
  - **Every** Arabic-script LTR run is reversed:
    - Strict `=12+3=` displays **`42=12+3=`**, and `=2690592+471=` displays `6311592=…`;
    - 4,481 of 10,296 Strict lines are **WRONG**;
    - Regular shows no result instead (5,059 lines), which is safe.
  - **Exposure (INFERRED):** native apps on Ubuntu 22.04, Debian 11 and RHEL 9 (system HarfBuzz
    2.7.4, through Pango or LibreOffice) with Arabic-language text.
  - **Severity MAJOR for Strict on those hosts, MINOR overall.**
  - **Defenders must** either make Strict's TAG reject a reversed buffer, or document
    "HarfBuzz ≥ 2.8 required" and test Pango on Ubuntu 22.04.

### F4. Packed runs: no abort found

- **Setup:** K expressions in **one** shaping run, K up to 20,000.
  - Separator: 9×NBSP. It is space-like and covered, so browsers keep one run, and it is one past
    the 8-space guard.
  - Strict was also tried with an `x=` separator.
  - In Regular, any covered non-space separator makes only the first expression valid, so a run
    can never pack tighter than this.
- **Result:** **all 20,000 expressions correct in every version, for both `1+1=` and `9/7=`, in
  both fonts.** `hb_shape_full` was true, and up to 1.44 M glyphs came out.

| run (K = 20,000) | max_ops used | headroom |
|---|---|---|
| 14.2.1, 9×NBSP | 2.9% | 34× |
| 14.2.1, Strict `x=` | 6.3% | 16× |
| 2.6.4 (recurse-only count), 9×NBSP | 9.4% | 10.6× |
| 2.6.4, Strict `x=` | 18.5% | 5.4× |

- Shaping time: about 0.4–0.65 s for 20,000 expressions.
- The 15.2.0 ops column overflows my 32-bit counter for K ≥ 5,000. Ignore it.
- **What an abort would look like:** I could not trigger one. Extrapolating from RT2 O4, it would
  be leftover zero-width pads and slots with no digits.
- **O4 does not apply at N=20.**

### F5. Chrome main-thread time (headless Chrome 159; Firefox 151 for comparison)

| content (distinct expressions, 12 px) | Chrome | Firefox |
|---|---|---|
| 1,000 short (`ddd op d=`), normal wrapping | **95 ms** | 3–5 ms |
| 3,000 short, wrapping | 0.9 s | 11 ms |
| **10,000 short, wrapping** | **3.5–4.2 s** | 31–36 ms |
| 10,000 short, `white-space: nowrap` | 31 ms | 32 ms |
| 1,000 × 20+20-digit, wrapping | **3.4 s** | 27 ms |
| 1,000 × 20+20-digit, nowrap | 29 ms | 29 ms |
| 1,000 × 20+20-digit, one `<div>` each | 105 ms | 92 ms |
| 1,000 short packed with 9×NBSP in one run | 32 ms | 29 ms |
| 100 k plain digits (no operator) | 64 ms | 66 ms |
| 10,000 short in a system sans font (control) | 3 ms | 6 ms |

- **This is a 100× improvement on RT2 O5:** 1,000 short multiplications took 11.8 s with mulnn20
  and take 95 ms now, and plain digits are no longer slow.
- **New finding: in Chrome only, layout cost is super-linear when a paragraph of expressions
  wraps.** 3,000 expressions take 10× as long as 1,000, and the same content with `nowrap` is
  100× faster.
  - Likely cause (INFERRED): the shaping marks each expression's whole span unsafe-to-break, and
    Chrome's line breaker re-shapes around every candidate break.
  - **Severity MINOR:** a few seconds of freeze needs about 10,000 expressions in one wrapping
    block. The README already recommends `nowrap`.
  - **Defenders should** either make the demo and docs apply `nowrap` per expression (an inline
    element) rather than per paragraph, or measure a wrapping paragraph of 10,000 expressions on
    resize.

### Verdict on v1

- **Fixed or retired by v1:** RT2 O1 (double execution), O2 and O3 (sanitizer margin and glyph
  order), O4 (packed-run aborts at N=20), and most of O5 and O7.
- **What remains:**
  - **Strict on HarfBuzz ≤ 2.7 in Arabic context** gives WRONG numbers (MAJOR on those legacy
    hosts);
  - Chrome's super-linear relayout of wrapping paragraphs (MINOR);
  - the loose policy's `√9+2=11` (by design);
  - the 9-space guard horizon (MINOR);
  - O6 (hb-subset) and O8 (no DirectWrite run) were not re-tested here.
