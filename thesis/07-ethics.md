# Chapter 7. Ethics and dual use

Source convention: `[PLAN §8]`, `[RT1-5]`, `[RT1-7]`, `[RT3-13]`, `[RT3-14]` and `[Dn]` as in the other
chapters. Details of RT1 objections come from `research/RT1-platforms-attack.md` and are cited as
`[RT1 objection n]`.

The font draws numbers that are not in the text. That has two consequences. People who cannot see the page
lose information. And anyone can be shown a number that differs from the data underneath. This chapter
states both plainly. The calculator is the vehicle for a research question about deployed text engines. It is
not a product for financial or safety-critical documents [PLAN §8; RT3-14].

---

## 7.1 Accessibility

### 7.1.1 The facts

The result is a set of glyphs inside the cluster of `=`. It is not text. Measured in Chrome, Firefox and
Safari [RT1 objection 5; research/03 §2.4]:

| Surface | What it sees |
|---|---|
| Accessibility tree (Chrome, CDP `Accessibility.getFullAXTree`) | static text `129+871=`. No node contains `1000` |
| Screen readers (VoiceOver, NVDA, JAWS, TalkBack read the tree) | "129 plus 871 equals" and nothing more (inferred from the tree result) |
| Find-in-page | `window.find('1000')` is false in all three browsers; `window.find('871=')` is true |
| Copy and `innerText` | `129+871=` |
| PDF produced by print | `pdfminer` extracts `129+871=` followed by a NUL for the result glyphs. Printing also freezes the result: it does not recompute |
| Search engines and crawlers | index the DOM text, so pages are indexed without the answers (INFERRED from the copy result) |
| Caret and selection | treat `=` plus its result as one character |

A sighted reader sees the answer. A blind reader hears an unanswered question. This is information conveyed
by presentation only, which fails **WCAG 2.2 Success Criterion 1.3.1, Info and Relationships (Level A)**
[RT1 objection 5; RT1-5, verdict CONCEDED]. RT1 also notes that SC 1.4.5 (Images of Text) is arguably engaged,
and that a committee will ask about the legal angle (it names the European Accessibility Act 2025, ADA and
Section 508). This thesis does not give a legal analysis [RT1 objection 5].

### 7.1.2 What the thesis says

- The failure is **inherent**. There is no setting inside the font that puts the answer into the
  accessibility tree. The answer is drawn by the renderer, after shaping [RT1-5, defence: none].
- The font **must not be used** where the number must be read by assistive technology, found by search,
  copied, or relied on as data [RT1-5, plan change; PLAN §7].
- A text mirror would repair accessibility. Research/03 suggests an `aria-live` region whose text is
  computed in JavaScript [research/03 §4.2 item 5]. RT1 points out the consequence: with a mirror the claim
  "no JavaScript, only the font" is false for any accessible deployment [RT1 objection 5]. The thesis
  accepts that consequence and states it, and does not hide it.
- The README and the thesis state the scope plainly: copy, search, screen readers and the PDF text layer see
  only the typed expression [PLAN §8].

### 7.1.3 Related accessibility effects

- **Forced-colours (high-contrast) mode.** In Chrome, a colour font loses all its digits to a fallback
  because digits are emoji-capable. The same font without COLR computes normally. Windows High Contrast users
  are exactly the people affected. The default fonts therefore carry **no COLR**; result digits get a
  built-in underline bar instead, and a COLR "LCD" variant is optional and separate [RT1-6, CONCEDED;
  RT1 objection 6; PLAN §6].
- **Reach.** Many surfaces cannot load the font at all: Gmail web strips `@font-face`, Google Docs accepts no
  custom fonts, Lockdown Mode and Tor Browser safer levels block or restrict web fonts, and reader modes drop
  author fonts. In all of these the result vanishes quietly [RT1-9, CONCEDED as scope; PLAN §6].

---

## 7.2 Deception and dual use

### 7.2.1 The risk

The displayed digits differ from the data. The human reader, the DOM, the accessibility tree, the clipboard,
search indexes and the PDF text layer disagree about which number is on the page [RT1 objection 7].

Font-based deception has precedent:

- In 2019 Proofpoint described a phishing kit that used a web font with a substitution cipher: ciphertext in
  the source rendered as a bank's branding, to defeat filters that scan the page source
  [Proofpoint 2019, cited in RT1 objection 7 and RT3 §13].
- Xiong et al., "Invisible Prompts, Visible Threats: Malicious Font Injection ...", Findings of EMNLP 2025
  (arXiv:2505.16957), cited in RT3 §13, shows the same primitive used against automated readers.

**What GlyphCalc adds.** Any font can already draw any glyph for any code point. The new thing is that the
shown digits are a **computed function of other digits** in the text. The same machinery that adds can
conditionally alter amounts, account numbers or dates, for example "add 1 to the 7th digit of any 12-digit
run", invisibly to text-based fraud and moderation checks, to screen readers and to agents that read the DOM.
A compromised font CDN would be a way to change what users see on invoices or banking pages without touching
the HTML. The red team did not build such a font, and the point stands on the existing calculator, which
already shows numbers absent from the DOM [RT1 objection 7].

**Engine divergence makes it worse.** Engines disagree about run splitting, abort behaviour and growth caps
(Chapter 6). A font can therefore show different numbers to different renderers: for example, humans in
Safari and automated reviewers in headless Chrome [RT3 §13]. In this project that is not a goal; it follows
from D21 (silent drops) and D29 (Safari's cap).

**The calculator can be wrong in its own right.** In common conditions, such as a bold digit, a link or a
Safari colour span inside operand A, the Regular font shows a plausible **wrong** answer [RT1-1]. The user
chose the loose syntax as the default knowing this, and Strict ships beside it for cases where a wrong answer
is unacceptable [D-log RT1-1 plan change]. This chapter records that a calculator that sometimes shows a
confident wrong answer is a deception risk in itself, not only a usability bug [RT3 §13].

### 7.2.2 Position

The ethical position of the project [PLAN §8; RT1-7, CONCEDED]:

1. **Visible by design.** Computed digits are always drawn differently from typed ones (underlined). A reader
   can tell that a digit was computed. This reduces, and does not remove, the risk [PLAN §8; RT1-6 plan
   change].
2. **Honest scope.** The README and the thesis say that the answer is not text [PLAN §8].
3. **Dual-use description.** A data-dependent display is a new capability compared with ordinary "lying
   glyph" fonts, and the thesis describes it [PLAN §8].
4. **No "lying" demos.** RT1 asked for a statement that the published compiler and fonts will not include
   demonstrations that alter amounts, account numbers or dates [RT1 objection 7, "what the defenders must
   show"]. The thesis adopts that statement as the project's policy. `[[author: confirm before publication]]`
5. **A heads-up to browser security teams.** RT1 also suggests a short note to the Chromium, Mozilla and
   WebKit security teams. It would not be a vulnerability report, because the behaviour is per spec, but a
   notice of GSUB-as-computation [RT1 objection 7]. No source records that this note was sent.
   `[[author: decide whether to send and record the outcome]]`
6. **A recommendation for applications that render money.** Use a whitelist of fonts, or render money in
   system fonts [RT1 objection 7].

### 7.2.3 Existing defences outside the font

RT1 lists mitigations that exist and are rarely deployed [RT1 objection 7]:

- Subresource Integrity for fonts loaded through `<link>` (not for CSS `url()`).
- A Content Security Policy `font-src` directive.
- Lockdown Mode style blocking of web fonts, which also removes the calculator (Section 7.1.3).

### 7.2.4 What v3 adds: the printed page, and a mark for honesty

Two parts of the v3 work bear on this chapter. Both are short; neither changes the position of Section 7.2.2.

**A font can mislead a printed document through its glyph names.** In the red team of the planned v3.1 glyph names
(RT8-N), a font whose hidden glyphs shared post names produced wrong PostScript output. Quartz turns each embedded subset
into a Type 42 PostScript font keyed by glyph name, and the last definition of a repeated name wins. With repeated names,
`129+871=1000` would print as `129+871=` followed by a row of underlined `1`s (91 of 142 PostScript runs wrong), and
results would vanish or turn into `=?` tails in other runs. The PostScript files were generated and measured; what a
printer would draw was simulated from PostScript's `def` rule, because no PostScript interpreter or printer was used. The same font drew correctly on screen and in PDF text [research/RT8-names.md §0, F1;
D62]. Apple FontValidator, which Font Book runs on install, also rejected that font [research/RT8-names.md F2].

This bears on the chapter in two ways. First, it is an instance of the deception primitive of Section 7.2.1 that arose by
accident: the text layer and the drawn page disagree, and which one a reader sees depends on the output path (screen,
PDF, PostScript printer). Nobody intended it. A font built to mislead could aim at the print path on purpose, and a
reviewer who inspects only the screen or the PDF would not see it. Second, no existing test caught it. `test_pdf_text`
passed on the faulty font until a PostScript leg was added, and the unique-name fix was checked against the bad font
[research/RT8-names.md §0; D62]. For the proposal of Section 7.3 the lesson is that a validator should look at the
drawn result on more than one output path, which this thesis states as an inference and did not test beyond the cases
above. The shipped fonts use unique names, and the build guards them (invariants 4c and 12 and the PostScript leg)
[D62].

**The `=?` mark is a design for honesty.** From v3.0 a recognised `=` that got no result draws `=?`, and the mark
becomes a plain `=` only beside the correct result [D57]. The aim is that a reader can tell "the font computed and
failed" from "this is not an expression", where v2 showed the same bare `=` for both. It is the same principle as the
visible marking of computed digits (Section 7.2.2, item 1) applied to failure, and it follows the promise of D51:
the font shows the correct result, nothing (usually `=?`), or pending blocks, and never a number that is not the
result [docs/releases/v3.2.md]. Its limits are stated in the sources and matter for honesty: the mark is visual only (copy
and PDF text read `=`), a bare `=` remains for cuts in the earliest passes and for × and ÷ with an operand over 20 digits,
on HarfBuzz 15.2 and newer a `=?` can stand next to the correct result, and after a host run split `=?` can stand beside
a written answer (RT7 F5, FALSE_MARK) [D57; D60]. So the mark reduces one kind of misreading and does not remove it, and
it does nothing for the accessibility loss of Section 7.1.

**Hidden characters.** RT7 F1 showed that invisible default-ignorable characters inside an expression produced a wrong
number on every HarfBuzz until the fix of D60. The wrong number looked like an ordinary result. This is a reminder that
the thing a reader sees can depend on characters the reader cannot see [D60].

---

## 7.3 Proposal: renderers and validators flag fonts that insert digit glyphs

PLAN §8 states the proposal: "suggest that renderers or validators could flag fonts whose substitutions
insert digit glyphs" [PLAN §8]. The following elaboration is this thesis's own proposal and is **not** traced
to a research file. It is offered for discussion and should be tested before it is recommended.

**What would be flagged.** A static check on a web font, run by a font sanitizer (for example OTS-style
validation in a browser), a font CDN, or a security scanner. It looks for GSUB lookups that can produce a
digit glyph (a glyph whose `cmap` entry or Unicode property is a decimal digit) in a position where the
**source characters** contained a different digit, or none. The easily detected signals are:

1. **Insertion of digit glyphs.** A type 2 (multiple) substitution, or a chain rule that calls one, whose
   output contains digit glyphs. Glyph-count growth over the input is a second signal; GlyphCalc inserts
   result slots that did not exist in the text [research/05 §4.1].
2. **Data dependence.** The digit written depends on context (a contextual or reverse-chaining rule) instead
   of being a fixed one-to-one variant. A fixed variant such as tabular figures or small-cap numerals is a
   type 1 mapping with no context.
3. **Mismatch between the DOM and the display.** A renderer that can compare the shaped glyph sequence with
   the characters in the text could warn when a digit glyph has no source character. This is much more
   expensive than a static check, and it happens after the damage is visible.

**Why this is hard (limits the thesis should state).**

- Legitimate fonts substitute digits. Numderline replaces digits with variants to underline digit groups
  [research/04 §1.3]; locale-specific digit forms and tabular figures are ordinary. A rule that flags every
  digit substitution would flag them. The check must flag a change of the *numeric value* shown, not a
  change of its shape, and that is a semantic property, not a syntactic one.
- The check is about presentation, so a determined author can hide the insertion in glyph outlines (the
  "rendering escape hatch" of research/05 §3): a glyph outline may draw a different digit than its name or
  code point implies, so the glyph sequence stays honest while the picture is not. A static GSUB check does
  not see this. It targets the computation path this thesis studies, not every possible font lie.
- The engine limits (Chapter 6) matter here: a validator that applies its own HarfBuzz may drop the GSUB,
  hit a budget, or shape differently from the user's engine, so what the validator sees is not what a user
  sees [RT3 §13].
- A static check can be defeated by building the digits out of non-digit glyphs. It raises the cost of the
  attack, not the impossibility.

**Why the proposal is still worth stating.** The detection signal is cheap for the case this thesis builds.
The only reasons a font has a type 2 lookup that writes new digit glyphs after `=` are arithmetic and
tricks. The thesis's own fonts would be flagged, and that is the intended outcome: the user of such a font
should be warned. A flagged font could be allowed under an explicit opt-in (for example a CSS descriptor or
a user setting), in the way that browsers treat other risky capabilities. The thesis does not claim this
design is complete, and it does not claim that browser vendors will adopt it.

---

## 7.4 Summary of positions

| Issue | Position | Source |
|---|---|---|
| The result is absent from the accessibility tree, search, copy and PDF text | Inherent. Stated plainly. Not for content that assistive technology must read or that serves as data | RT1-5; PLAN §7, §8 |
| WCAG 1.3.1 (Level A) | The technique fails it. A JavaScript mirror would repair it but removes the "font only" claim | RT1 objection 5 |
| Forced-colours mode | No COLR in the default fonts | RT1-6 |
| Reach | Listed as scope: Gmail, Docs, Lockdown Mode, Tor, reader modes | RT1-9 |
| Deception | Visible marking of computed digits; honest scope; dual-use section; no lying demos; money in system fonts | RT1-7; PLAN §8 |
| Wrong answers from run splits | Strict font; documented host rules; the default is Regular by the user's choice | RT1-1; D-log |
| Why the research exists | Question is about what deployed engines compute and where they diverge, a security-relevant topic | RT3-14 |
| PostScript (print) output differs from screen and PDF text | Found by red team (RT8-N, PostScript text measured, drawing simulated), fixed with unique glyph names and a PostScript test; a validator should check more than one output path (inference) | RT8-N; D62 |
| A recognised expression with no result | Shown as `=?` since v3.0; visual only, with the limits listed in Section 7.2.4 | D57; D60 |
| Flagging fonts that insert digits | Proposed in PLAN §8; elaboration here is the thesis's own and untested | PLAN §8 |

The RT3 steelman for the research question [RT3 §14]: the defensible question is not "can fonts add?" but
"what is the exact computational model and resource envelope of deployed shaping engines, and where do they
diverge?" It has security value because of the silent GSUB drop (D21), quadratic backtrack cost, an input cap
of 64 beside uncapped context, and engine-dependent rendering as a deception primitive. Arithmetic is the
benchmark workload. The "why not JavaScript?" objection (RT3-14) is answered by this reframing, not by a
product claim: most contexts that forbid JavaScript also ignore web fonts, and the remaining niche is narrow
[RT3 §14].

---

## Author notes for Chapter 7

Statements not traced to a research file: the whole of Section 7.3 beyond the single sentence from PLAN §8
(detection signals, limits, opt-in idea); the "no lying demos" policy is RT1's request, adopted here as a
proposed policy, and needs the author's confirmation; that the note to browser security teams has not been
sent is an absence in the sources, not a confirmed fact. The statement "a blind reader hears an unanswered
question" restates RT1's description of the accessibility tree and was not tested with a screen reader.

Added for v3.2: Section 7.2.4 is new. That the PostScript failure is "an instance of the deception primitive that arose
by accident" and that a validator should check several output paths are the thesis's own reading of RT8-N and are not in
the sources. The 91 of 142 figure is RT8-N's count of PostScript runs on the shared-name font; the unique-name font had 0
of 142 differing. Nothing was tested with a screen reader or on a physical printer; RT8-N's PostScript results are
`MEASURED` as PostScript text and `SIMULATED` as drawn output, because no PostScript interpreter ran them
[research/RT8-names.md, findings table].

- *Red-team review (v3.2, 2026-12-24).* Section 7.2.4 now says that the PostScript files were generated and measured and that
  what a printer would draw was simulated; the table row says the same.
