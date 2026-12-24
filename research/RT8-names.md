# RT8-N: red team of the v3.1 "shared" post glyph names

Branch `rt8-names` from `origin/v3-size` (5492519). Report only; scripts and evidence are in `research/artifacts/rt8n/`.

Labels: **MEASURED** means run on this machine. **SIMULATED** means real tool output, interpreted by a script
because no interpreter for that format is installed. **ESTIMATE** means argued, not run.

## 0. Verdict

**DON'T SHIP shared names as built. SHIP WITH CHANGES: unique short names.** A repeated post name breaks two real
consumers, and the default font breaks neither:

1. **Apple FontValidator rejects the font** (TOOL-REJECT). Font Book runs this validator for "Validate Font" and on
   *Install Font*, which is the install path the README gives. Result: `failures: ['post' table usability]`, i.e.
   "Serious problems found". **One** duplicated name is enough. Default font: no failures, no warnings.
2. **PostScript output draws wrong digits** (WRONG). This covers macOS print to a PostScript printer (CUPS
   `cgpdftops`) and the print dialog's "Save as PostScript". Quartz turns each embedded subset into a Type 42 font
   whose `/CharStrings` dictionary is keyed **by glyph name**. With shared names it holds `/uni0020 10 def /uni0020 22
   def ...` (287 overwritten keys on the Regular test page). In PostScript the last `def` wins, so every result, rod
   and pad glyph draws one single glyph. Depending on the subset:
   - results vanish;
   - results turn into `=?` tails;
   - `129+871=1000` prints as `129+871=` followed by a row of underlined `1`s (the TextEdit/Pages path).

   The default font draws all of them correctly.

Unique names fix both. Every unique variant tried passes FontValidator, the PostScript check and the repo's PDF test
on all legs. Examples: `u0020.17`, `space.17`, `uni0020.17`, `uni0020.g1234`. The catch is size: unique names keep
only **about 1.4 to 2.1 KB of the about 4.1 KB** WOFF2 saving. v3-size estimated the suffix cost at +1.5 KB; it is
+2.2 to +2.7 KB (section 4).

Recommended:
- Use `uXXXX.<n>` names: the AGL `u` form plus a decimal counter per base, e.g. `u0020.1` ... `u0020.2536`,
  `u0031.1` ... Keep the glyph-ID map.
- Add two guards:
  - `test_invariants`: post names unique, and every hidden glyph's name AGL-parses to its intended code point;
  - `test_pdf_text`: a PostScript leg, `cupsfilter -m application/postscript` plus `ps_type42_sim.py`.

  No existing test catches either bug: `test_pdf_text.py` **passes** on the shared font.

Everything else tested shows no difference between shared and default.

## 1. Findings table

| # | Finding | Tool / engine, version | Severity | Default (unique names) font |
|---|---|---|---|---|
| F1 | PostScript output: CharStrings keyed by duplicate names, so result, rod and pad glyphs collapse to one glyph. Results vanish, turn to `=?` tails, or print as `1111111`; over-limit operand digits turn to `=?` | macOS 14.6.1 Quartz PS Context via `cupsfilter` / `cgpdftops` (CUPS), on PDFs from WebKit `createPDF`, Firefox 151 print and TextKit `dataWithPDF`. The PS text is MEASURED; what a PS RIP draws is SIMULATED (PostScript `def` semantics) | **WRONG** | correct (0 of 142 runs differ) |
| F2 | Apple FontValidator: `'post' table usability` failure, exit 255, "Validation failed" | FontValidator 2.7 (ATS.framework, the engine of Font Book's Validate Font and install check), macOS 14.6.1 | **TOOL-REJECT** | passes, 0 failures, 0 warnings |
| F3 | Our own pipeline: name readers v3-size did not convert. `docs/explainer/build/part_abort.py` (missing from v3-size's survey), `test_abort_engines.internal_name`, `test_hb_versions`, `measure_sanitizer_budget.canary_computes`. On a shared font they read `uni0020` for every hidden glyph | repo code (static reading) | COSMETIC (fails loudly: `<uni0020>` in decoded text, or "unmodified font does not compute the canary"; the explainer page could embed `<uni0020>`) | n/a |
| F4 | CoreText name-to-glyph APIs now resolve shared names to an arbitrary hidden glyph: `CTFontGetGlyphWithName("uni0020")` gives 573, `uni0031` gives 617. Default gives 0 (.notdef) for those, and gid 574 for `uni0020.underbar` | CoreText, macOS 14.6.1 (`ct_names.swift`) | COSMETIC (no app in the test set looks glyphs up by these names; F1 is this hazard made real) | different but harmless |
| F5 | v3-size's size estimate for the fallback is off. Unique suffix names cost +2.2 to +2.7 KB WOFF2, not +1.5 KB | fontTools 4.53.1 WOFF2 | info | n/a |

No finding (MEASURED identical between default and shared):

- **PDF text and search:**
  - Chrome 159 (Skia, tagged, CID font);
  - WebKit `createPDF` (Quartz);
  - Firefox 151 BiDi print (Quartz);
  - read with PDFKit `string` and `findString`, plain pdfminer, the ActualText extractor of `test_pdf_text.py`,
    PDFium 161 (pypdfium2 5.16), pypdf 7.4.2 and pdf.js 4.10.38.

  Lines: results, bars, `…`, `=?`, signs, 50-digit and 20x20-digit numbers, prose, ss01, ss02, Strict. Every
  extracted line is identical, and the PDFKit / PDFium hit counts for "1000" are identical. pdfminer's layout order
  differs between any two prints, default against default too, so that is noise.
- **PDF rendering:** CoreGraphics, PDFium and pdf.js page renders are pixel-identical (SHA-256), shared against
  default.
- **Quartz PDF internals:** WebKit and Firefox embed simple symbolic TrueType subsets with a (1,0) cmap, so drawing is
  by code to GID and never by name.
- **Repo PDF guard:** `test_pdf_text.py --font-dir` gives PASS on all legs: Regular 31/31, Strict 21/21.
- **Tools:**
  - OTS 9.2.0 (`opentype-sanitizer`): TTF and WOFF2 accepted;
  - MS Font Validator (HinTak fork source, `val_post.cs`) has **no** duplicate-name check;
  - `ttx` round trip, fontTools load+save, `pyftsubset --glyph-names`, `pyftsubset` (post 3), `hb-subset` 14.2.1
    (post 3) and the fontTools WOFF2 round trip: shaping identical to the input on 75 probe shapings (25 lines × none /
    ss01 / ss02; outlines, advances, offsets);
  - fontTools writes the original repeated names back (no `#` names leak into saved fonts);
  - our WOFF2s keep the post table byte-for-byte.
- **Accessibility and TextKit:**
  - `NSTextView` accessibility value: identical;
  - TextKit `dataWithPDF` text (the TextEdit/Pages "Export as PDF" path): identical;
  - the laid-out glyph IDs: identical;
  - CTFontManager process-scope registration succeeds.

Not done, and why:

- **Real Safari print:** not scripted, because it needs the print dialog on a shared machine. WKWebView `createPDF`,
  Firefox and TextKit cover the same Quartz PDF context.
- **Font Book GUI:** not driven. The validator binary is the engine (F2). That the install dialog shows the font
  unchecked or with a red mark is ESTIMATE.
- **Pasteboard copy:** the copy probe got no pasteboard data from a CLI process, so it was not exercised. TextKit copies
  the character storage, not glyphs (ESTIMATE).
- **`ftxvalidator`:** not installed. FontValidator is its successor and has the same CLI flags.
- **Ghostscript / a real PostScript RIP:** not installed, so F1's last step is simulated (see section 2).
- **Windows PostScript driver:** not tested. It can also send TrueType as Type 42 with name-keyed CharStrings (ESTIMATE).
- **Playwright:** the RT4 venv at `agent-abfdcd1a…` has no venv in it. The repo's harness drives the installed Chrome
  and Firefox and the system WebKit directly; system Playwright is 1.55.

## 2. F1 in detail: PostScript (WRONG)

Reproduction (`research/artifacts/rt8n/`; S is a scratch dir):

```
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --output-dir $S/default
SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --post-format shared --variant-name Shared --output-dir $S/shared
python3 research/artifacts/rt8n/make_pure_shared.py $S/default $S/shared $S/pure   # default font + shared post only
python3 research/artifacts/rt8n/pdf_attack.py --default-dir $S/default --shared-dir $S/pure --out-dir $S/pdf
cupsfilter -m application/postscript $S/pdf/shared-Regular-webkit.pdf > shared.ps    # same for default
python3 research/artifacts/rt8n/ps_type42_sim.py default.ps shared.ps $S/default/GlyphCalc-Regular.display.json
python3 research/artifacts/rt8n/ps_type42_sim.py render default.ps shared.ps sim     # SVG of what each PS draws
```

What the PS contains (MEASURED, `evidence/ps-shared-charstrings-uni0020-uni0031.txt`):

- the Encoding maps byte 33 to `/uni0020`, byte 46 to `/uni0037`, and so on;
- CharStrings repeats `/uni0020 N def` for many N.

What a PostScript interpreter draws (SIMULATED: last `def` wins, Type 42 looks up CharStrings by the Encoding name;
the Type 1 fallback in the same file is keyed by name too):

| PDF source | Runs drawn wrong | Example (intended, then drawn) |
|---|---|---|
| WebKit createPDF, Regular (31 lines) | 91 of 142 runs, 551 glyphs | `129+871=1000` → `129+871=` (result invisible); ss01 beads → `=?=?=?`; `3×777…7=?` → operand digits drawn as `=?` tails |
| Firefox print, Regular | 91 of 142, 551 glyphs | same |
| WebKit / Firefox, Strict (14 lines) | 12 of 17, 64 glyphs | `=129+871=1000` → `=129+871=` |
| TextKit `dataWithPDF` (TextEdit / Pages path) | 48 glyphs | `The bill was 129+871=1000 dollars.` → `The bill was 129+871=` followed by a run of underlined `1`s, then `dollars.` |

Why the drawn glyph changes: every result, rod, pad and grid glyph is named `uni0020`. In each ≤256-glyph Quartz
subset, the last glyph with that name decides what all of them draw:

- the empty `kdptF` makes every result invisible;
- `qmarkTail` turns every result into `=?` tails;
- a result `1` turns every result into `1`s.

Pictures: `evidence/ps-sim-webkit-{default,shared}.png` and `evidence/ps-sim-textkit-{default,shared}.png`.

Exposure:

- printing from Safari, Firefox, Preview, TextEdit, Pages or Keynote to a PostScript (PPD) printer;
- "Save as PostScript";
- any PS workflow fed by these PDFs.

AirPrint (PDF or raster) printing renders by glyph ID and is not affected (ESTIMATE). Chrome's PDFs are safe: CID font,
CharStrings holds only `.notdef`.

Default font: unique names, 0 overwritten keys, 0 of 142 runs differ. Unique-name variants (`udec`, `agldec`, `dec`,
`gid`): 0 differ.

## 3. F2 in detail: Apple FontValidator (TOOL-REJECT)

```
FV=/System/Library/Frameworks/ApplicationServices.framework/Versions/A/Frameworks/ATS.framework/Versions/A/Support/FontValidator
$FV -local -showWarnings -dynamic -report_output out.json FONT.ttf
```

| Font | Result |
|---|---|
| default Regular / Strict / LCD | exit 0, `failures: []`, `warnings: []` |
| shared Regular / Strict / LCD (default font, shared post) | exit 255, `failures: ['‘post’ table usability']` |
| `--variant-name Shared` build | same failure |
| `pyftsubset --glyph-names` copy of shared | same failure |
| **default font with ONE name duplicated** (`onedup`) | same failure, so duplicates are the cause |
| unique variants `dec`, `b36`, `b62`, `gid`, `udec`, `agldec` | exit 0, no failures |

The test is `com.apple.TrueType.post.usability`, with severity list Fatal, Major, Minor and Technical
(`FontValidationBuiltinTests.plist`). It is reported under `failures`, which Font Book shows as "Serious problems
found" (`Validation.loctable`, `validation-statusError`).

Spec status:
- The OpenType 1.9.1 `post` chapter does not state that names must be unique (quoted rules: ASCII `A-Z a-z 0-9 . _`, at
  most 63 characters).
- The AGL specification tells designers to differentiate glyphs of the same character "by using the same base name
  with different suffixes".
- The open-source MS Font Validator has no duplicate check: only index range, string offset and length errors, and
  Info-level name-versus-cmap notes.

So Windows tooling does not object. Apple's does, and Apple's is the one our README sends users through.

## 4. Size of the fix (MEASURED, SOURCE_DATE_EPOCH=1798000000; WOFF2 noise is about ±500 B, v3-size 1.3)

Every variant is the default font with only `post` replaced. The WOFF2s come from the same fontTools writer, so they
compare to each other (`evidence/variant-sizes.txt`).

| Names | Example | Regular TTF | Regular WOFF2 | Strict WOFF2 | FontValidator | PS | Quartz PDF text |
|---|---|---:|---:|---:|---|---|---|
| default (unique `uniXXXX.<internal>`) | `uni0020.padH` | 491,608 | 58,632 | 58,836 | pass | ok | ok |
| **shared** | `uni0020` | 439,412 | 54,500 | 54,656 | **fail** | **WRONG** | ok |
| `udec` (recommended) | `u0020.17` | 473,964 | 56,784 | 57,192 | pass | ok | ok (31/31, 21/21) |
| `agldec` | `space.17`, `one.3` | 473,180 | 57,080 | 57,132 | pass | ok | ok |
| `gid` | `uni0020.g1234` | 486,768 | 56,716 | 56,784 | pass | ok | ok |
| `dec` | `uni0020.17` | 480,776 | 56,972 | 57,236 | pass | ok | ok |
| `b36` / `b62` | `uni0020.1z` | 477,736 / 476,208 | 57,760 / 57,884 | 57,392 / 57,952 | pass | not run | not run |

So the unique variants save 1.4 to 2.1 KB WOFF2 against default (3 to 3.5 %), and shared saves 4.1 KB. Base-36 and
base-62 suffixes are shorter but compress worse.

`udec` and `agldec` also avoid a trap in `dec`. `constants.internal_glyph_name("uni0020.17")` returns `"17"`
(`EXPORT_NAME_PATTERN` strips `uniXXXX.`), so a tool run without the ID map would quietly get numeric names.
`u0020.17` does not match that pattern, and such a tool fails loudly.

Cost of the recommended change:
- `apply_shared_names` emits `u{cp:04X}.{n}`;
- cmap glyphs and `.notdef` keep their names;
- the ID map stays;
- the harness already reads IDs;
- the readers in F3 still need converting.

## 5. Other checks (MEASURED unless marked)

### 5.1 PDF text, search and rendering

All in `evidence/pdf-compare.json`, `pdfium-pypdf.json` and `pdfjs.json`.

- 31 Regular lines and 14 Strict lines. Embedded fonts:
  - Chrome: Type0 / CIDFontType2, `CIDToGIDMap /Identity`;
  - WebKit and Firefox: three simple TrueType subsets each, Flags 5 (symbolic) for the hidden glyphs, a (1,0) format
    6 cmap, and a post 2.0 table that copies the **shared names** into the subset (the source of F1).
- PDFKit text, ActualText-extractor text, PDFium text, pypdf text and pdf.js text: equal for 6 of 6 engine × style
  pairs.
- PDFKit `findString("1000")`: 3 and 3. PDFium search: 3 and 3 for Regular, 2 and 2 for Strict.
  - All hits are typed text (`1000/37=`, `hello world 1000`). The result `1000` of `129+871=` is not searchable in
    either font, by D49 design: results are never text.
- Renders: CoreGraphics 2x, PDFium 2x and pdf.js 2x pixel hashes equal for 6 of 6.
  - Visually checked: bars, the `…` cut marker, `=?`, ss01 beads and ss02 `r` forms all drawn.
- Preview copy uses PDFKit's selection text, which equals `string` here (ESTIMATE that Preview adds nothing).

### 5.2 Tools that key on names

All in `evidence/tools.json`, on Regular.

| Output | Post | Distinct names | Shaping vs input |
|---|---|---|---|
| ttx round trip (shared) | 2.0 | 593 (unchanged) | identical |
| fontTools load + save | 2.0 | 593 | identical |
| pyftsubset `--glyph-names` | 2.0 | 593 (fails FontValidator, F2) | identical |
| pyftsubset default | 3.0 | – | identical |
| hb-subset 14.2.1 | 3.0 | – | identical |
| WOFF2 round trip | 2.0 | 593 | identical |

The default font behaves the same in every row. Subsets with post 3.0 lose the names in **both** fonts, which brings
back the D49 C-1 PDF problem for such subsets regardless of this change.

- OTS 9.2.0: shared TTF and WOFF2 pass, Strict too.
- fontTools renames duplicates on load (`uni0020#1`), so `TTFont.getGlyphOrder()` and `ttx` XML show `#` names.
  Compiling restores the shared names. No `#` names reach a saved file.

### 5.3 CoreText, TextKit, accessibility

`evidence/coretext-*.json`.

- `CGFont.name(for:)` gives 593 distinct names in shared against 4,005 in default.
- Glyph IDs laid out by TextKit are identical. The accessibility value and the TextKit PDF text are identical.
- By-name lookups differ (F4). Example: `CTFontGetGlyphWithName("uni0031")` gives 617 (some hidden state glyph) in
  shared and .notdef in default.

### 5.4 Duplicate names in our pipeline

- Converted by v3-size and correct with the map:
  - `testlib.open_font`, `HarfBuzzShaper`, `shape_with_cli`;
  - `docs/explainer/build/common.py`;
  - the outline decoder, CoreText harness and invariants.
- Without the map (e.g. a copy of the font elsewhere), `open_font` keeps fontTools' `uni0020#N` names.
  `decode_glyphs` then prints `<uni0020#N>`, so it fails loudly, not silently.
- Not converted (F3):
  - `docs/explainer/build/part_abort.py:56` (not in v3-size's list) runs the abort probe on the shipped TTF and
    decodes `internal_glyph_name(name)`. On shared names it would build the explainer's abort section from
    `<uni0020>` pieces;
  - `test_abort_engines.py:333`, `test_hb_versions.py:270`, `measure_sanitizer_budget.py:90` (the last raises
    "unmodified font does not compute the canary").

  Each is a one-line `glyph_name_for_id` change, as v3-size says.
- `display.json` is keyed by internal names and unaffected.

## 6. Files

- `research/artifacts/rt8n/`:
  - `name_census.py`;
  - `make_pure_shared.py`;
  - `make_post_variants.py`;
  - `pdf_attack.py` (print with three engines; PDFKit, pdfminer, ActualText; CG render);
  - `second_readers.py` (PDFium, pypdf);
  - `pdfjs_read.mjs` (pdf.js text and render);
  - `ct_names.swift` (CoreText, TextKit, AX);
  - `tools_attack.py` (ttx, fontTools, pyftsubset, hb-subset, WOFF2);
  - `ps_type42_sim.py` (PostScript Type 42 evaluation and SVG render).
- `research/artifacts/rt8n/evidence/`:
  - FontValidator reports;
  - PS simulation outputs and PNGs;
  - the PDF / PDFium / pdf.js comparisons;
  - CoreText JSON;
  - tool results;
  - variant sizes.
- Third-party readers were installed only in the scratch dir: pypdfium2 5.16.0, pypdf 7.4.2, opentype-sanitizer
  9.2.0 and pdfjs-dist 4.10.38. Nothing was installed system-wide.
