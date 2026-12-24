A 3-day version: twitter-story-3day.md
# GlyphCalc, 14-day Twitter/X story plan

Draft posting plan for the development story of GlyphCalc, an OpenType font that does arithmetic while text is shaped (`129+871=` shows `1000`, no JavaScript, only font substitution rules).

Notes for whoever posts this:

- Voice: short, casual, lowercase, first person, honest about dead ends. Edit freely to sound like you.
- Every post is under 280 characters. The count after each post is `len()` of the text as written. The combining bar over repeating digits counts as one character each, which matches X's counting.
- Facts come from the repo (PLAN.md, MORNING.md, docs/, research/). Anything not in the repo is marked `[check: ...]`.
- Your own beats are kept as given: the Vercel spark, "wonder if we can make it do calculator", "gpt says im dumb...", state machines, and the abacus meme. Everything else is built from the repo's decision log and red-team reports. The repo's dates run 21 to 24 December 2026; this plan retells it over 14 days, so don't say 'this week' or give dates.
- Real renders in `docs/social/media/` were taken with Playwright in Firefox from `glyphcalc/fonts/GlyphCalc-Regular.woff2` (white on dark, 90px). The result digits are drawn by the font; the PNGs are not mock-ups. Re-take them at your own size if you like. `ss01` (soroban rods) did not apply in my headless render, so there is no rods image: record that one in the demo or explainer.
- Bar characters: the repeating-digit bar is U+0305 after each digit. Check it renders on your phone before posting.
- Times: 'morning' and 'evening' are your local time zone; any slot works.

## Overview

- Day 1: the spark: a syntax-highlighting font from Vercel; look inside the font file
- Day 2: wonder if it can be a calculator; the goal
- Day 3: glyphs carry memory; gpt says arbitrary inputs won't work
- Day 4: first design (one digit per pass) works but is slow; harfbuzz silently drops the font
- Day 5: state machines; a font is a fixed circuit
- Day 6: the abacus meme; fixed rods fix the column problem
- Day 7: how the rods and the carry pass work; first working sum `2+2=`
- Day 8: `129+871=1000`; v1 and its rule: no answer beats a wrong answer
- Day 9: the Chrome live-typing bug; v2 decimals and chains
- Day 10: multiplication grid; v2 got slower, said honestly
- Day 11: v3.0: tiered rods (193 to 53), two-digit division with a bar; `=?`
- Day 12: the weird bugs: duplicate glyph names, hidden Unicode characters
- Day 13: proof up to 8 digits; v3.1 slowdown and the v3.2 rule-order speedup
- Day 14: the reveal: demo, explainer, honest limits

## The posts

### Day 1

**Post 1 | Day 1 | morning**

```text
vercel syntax highlight is so interesting, didnt know you could put a neural engine in a font
```
Characters: 93

Media: Screenshot of the Geist Mono Highlight demo (https://geist-mono-highlight.vercel.app/) with some code colored. Take it yourself; it is Vercel's page, so credit it in the reply if you quote it.

Fact check / note: Your own line, kept as is.

**Post 2 | Day 1 | evening**

```text
opened the font file to see how. it's one feature (rlig) and a giant pile of substitution rules. 'swap this glyph for that one if the neighbours look like this'. about 4.5 million of them. that's the whole trick
```
Characters: 211

Media: Terminal screenshot of a fontTools/ttx dump of the Geist font's GSUB table, scrolled to a wall of rules. [check: re-run the dump yourself; repo numbers are 4,488,860 rules and 3,603 lookups from research/04.]

### Day 2

**Post 3 | Day 2 | morning**

```text
wonder if we can make it do calculator
```
Characters: 38

Media: None (text only), or a mock-up of `129+871=` with a question mark after it.

Fact check / note: Your own line, kept as is.

**Post 4 | Day 2 | evening**

```text
the goal: type 129+871= and 1000 shows up after the =. no javascript, no server. only the font file. the rules just need to add
```
Characters: 127

Media: None, or the plain-text line `129+871=` in a system font, so the reveal later has a before.

### Day 3

**Post 5 | Day 3 | morning**

```text
the catch with font rules: they can only swap a glyph for another glyph based on its neighbours. so a digit has to carry its own memory. 'digit 7, column 3, carry 1' is just another glyph with a long name
```
Characters: 204

Media: Before/after glyph stream: two rows of boxes, `1 2 9 + 8 7 1 =` on top, the same digits renamed `A3 A2 A1 op B3 B2 B1 eq` below (from PLAN.md section 3). Draw it in Figma or Keynote.

**Post 6 | Day 3 | evening**

```text
gpt says im dumb to do arithmetic with arbitrary inputs. a table of every sum can't cover numbers of any length, fair enough
```
Characters: 124

Media: Screenshot of the chat (crop to the reply). Optional.

Fact check / note: Your own beat, kept as given. Only attach the screenshot if you really have it.

### Day 4

**Post 7 | Day 4 | morning**

```text
first real design: move one digit per pass until the columns line up. it works, 6,902 of 6,902 tests in chrome and firefox. it also needs a pass per digit and gets slower like n squared
```
Characters: 185

Media: Screenshot of a test log line showing 6,902/6,902 [check: the exact log file is not named in the repo; PLAN.md section 3 only states the number], or a small diagram of one digit shifting per pass.

**Post 8 | Day 4 | evening**

```text
then i repeated the same pass a lot of times and harfbuzz didn't complain. it just threw away the font's rules and drew plain text. no error. there's a hidden size budget and going over it drops everything
```
Characters: 205

Media: Two lines side by side in a browser: `129+871=` in a plain system font, then in a test font. Or just the plain line, captioned 'what you get when the font is silently dropped'.

Fact check / note: Fact: D21, seen at 1,000 and 5,000 passes.

### Day 5

**Post 9 | Day 5 | morning**

```text
have been thinking of state machines and see if that can help to build this
```
Characters: 75

Media: A hand-drawn state diagram: circles for 'carry 0' and 'carry 1', arrows labelled with digit pairs.

Fact check / note: Your own line, kept as is.

**Post 10 | Day 5 | evening**

```text
a font isn't a general computer though. no loops. the number of passes is fixed when you build it, so it's a circuit with a fixed number of layers. the real question: how few layers can add two numbers of any length
```
Characters: 215

Media: None, or a diagram of boxes in a row labelled pass 1 .. pass L (PLAN.md section 2).

Fact check / note: Fact: not a general computer, proven in research/05.

### Day 6

**Post 11 | Day 6 | morning**

```text
remember that abacus meme, that might be the solution lol
```
Characters: 57

Media: The abacus meme you had in mind (use your own copy).

Fact check / note: Your own line, kept as is.

**Post 12 | Day 6 | evening**

```text
the problem was never carrying. it was lining up the columns when the numbers change length. an abacus has fixed rods, so the columns always line up. so: put a fixed row of answer rods after the =
```
Characters: 196

Media: Diagram: `129+871=` followed by empty boxes, each box with a line back to its two digits (PLAN.md section 3 ASCII picture).

### Day 7

**Post 13 | Day 7 | morning**

```text
each rod looks back a fixed distance to its two digits. then one pass that runs right to left ripples the carry, like pushing beads on a soroban. and a right to left pass can see its own earlier changes, so it's one pass for the whole carry
```
Characters: 240

Media: Short screen recording or GIF of the explainer page's rods section (docs/explainer/index.html, open it from a local server) with the animation clicked on.

**Post 14 | Day 7 | evening**

```text
2+2=
```
Characters: 4

Media: Screenshot docs/social/media/01-2plus2.png: a plain dark page with `2+2=` rendered in GlyphCalc (real render, Firefox).

Fact check / note: Post the image with almost no text on purpose. Keep the image the point.

### Day 8

**Post 15 | Day 8 | morning**

```text
129+871=1000

no javascript. copy the line and you get 129+871= back, the answer isn't text, the font draws it while the text is shaped
```
Characters: 135

Media: docs/social/media/02-129plus871.png (real render). Or a short screen recording of typing it into the demo page (glyphcalc/demo/index.html via `python3 -m http.server 8000` in glyphcalc/, open /demo/).

**Post 16 | Day 8 | evening**

```text
v1 does + and - up to 20 digits, and * and / by one digit. the whole thing is 13 lookups, however long the numbers are. it leaves bad input alone: 2+2= 5 stays 2+2= 5. no answer beats a wrong answer
```
Characters: 198

Media: Screenshot of the demo page example cards, or a crop of docs/versions/v1.md section 2 table.

Fact check / note: Facts: v1.0 notes (13 lookups, 20 digits, one-digit * and /, left-alone rules).

### Day 9

**Post 17 | Day 9 | morning**

```text
typing in chrome never showed the answer. chrome reuses old shaping and only reshapes the end of what you edit, so the = never saw the digits. fix: make every neighbouring pair a no-op match, which tells chrome to reshape the whole expression every edit
```
Characters: 253

Media: Screen recording of typing `129+871=` into the demo page's text box in Chrome, backspacing, and editing a digit in the middle.

Fact check / note: Fact: D26.

**Post 18 | Day 9 | evening**

```text
v2: + and - up to 160 digits before the point and 8 after. decimals, a negative first number, and chains: 1.5+2.25-0.75=3.00
```
Characters: 124

Media: docs/social/media/05-chain.png (real render of `1.5+2.25-0.75=`). Note: the frame in the PNG is wide; crop to the result if you want.

Fact check / note: Facts: v2 notes. Result keeps the longest fraction, hence 3.00.

### Day 10

**Post 19 | Day 10 | morning**

```text
multiplication is a grid. one row per digit of the second number, and one left to right pass fills every cell, because each cell only needs cells above it or to its left. 512*512=262144
```
Characters: 185

Media: docs/social/media/03-multiply.png (real render of `512*512=`), plus optionally the explainer page's grid section.

**Post 20 | Day 10 | evening**

```text
v2 cost: a sum went from 35 microseconds to about 240 (12+30=), because every sum now carries the full set of rods. a 20 digit by 20 digit multiply takes about 4.4 ms. so the font got slower to get bigger. noted
```
Characters: 211

Media: A simple two-bar chart or table: v1 35 us vs v2 238 us for `12+30=`. Source: MORNING.md known limits.

Fact check / note: Facts: MORNING.md (12+30= 238 us vs v1 35 us; 20x20 multiply about 4.4 ms).

### Day 11

**Post 21 | Day 11 | morning**

```text
v3.0 did two things. short sums now use 29 rods instead of 169, so 1+1= went from 193 glyphs to 53. and division by two digits works: 1000/37=27.0̅2̅7̅ with a bar over the repeating part
```
Characters: 186

Media: docs/social/media/04-division-bar.png (real render of `1000/37=` and `1000/123=`). The 123 line is v3.1; crop it out if you want to save it for day 13.

Fact check / note: Facts: v3.0 notes. The bar is U+0305 combining overline on each repeating digit; check it displays on your phone before posting.

**Post 22 | Day 11 | evening**

```text
if the font recognises a sum but can't finish it, it now draws =? instead of nothing. harfbuzz has a work budget per line, and when it runs out partway, you get blocks instead of digits. never a wrong number, that's the one promise
```
Characters: 231

Media: Screenshot of the explainer page's `=?` section, or the demo page with a line that gets `=?` (an operand over 160 digits). [check: pick a line that shows =? in your browser; the explainer has a ready example.]

Fact check / note: Facts: D57, D51. Pending blocks only on HarfBuzz 15.2 and newer.

### Day 12

**Post 23 | Day 12 | morning**

```text
tried making the font 4 KB smaller by sharing glyph names. red team caught it before release: postscript looks glyphs up by name and the last one wins, so 129+871=1000 would print as 129+871= and a row of 1s. apple's validator rejected it too. reverted
```
Characters: 252

Media: Screenshot of the broken print output if you re-create it; otherwise the table in research/RT8-names.md section 1. [check: you may not have the bad PS output on hand; it is described in RT8-N.]

Fact check / note: Facts: RT8-N. The saving was about 4.1 KB with shared names, about 1.4 to 2.1 KB kept with unique names.

**Post 24 | Day 12 | evening**

```text
got agents to try to break it (red team, 9 rounds). best find: invisible unicode characters hidden inside an expression could change the number it showed. not blank, wrong. that one is fixed now
```
Characters: 194

Media: A line of text with an annotation: `1 + [hidden char] 2 =` drawn as boxes. Or a crop of the RT7 F1 row from docs/releases/v3.0.md. [check: confirm 9 rounds is how you want to phrase RT1 to RT9.]

Fact check / note: Facts: RT7 F1, D60; red teams RT1 to RT9 in the repo.

### Day 13

**Post 25 | Day 13 | morning**

```text
+ and - are proven correct for every input up to 8 digits, checked against a model of harfbuzz 15.0. long sums above that are tested, not proven.
```
Characters: 145

Media: A screenshot of the proof summary (research/v3-proof.md, or the explainer's proof cards).

Fact check / note: Facts: D59. Proven to n = 8 for + and -, relative to a validated HarfBuzz 15.0 model.

**Post 26 | Day 13 | evening**

```text
v3.1 got 3 digit division (1000/123=8.1̅3̅0̅0̅8̅) but the bigger grid made every division about 35% slower. profiling showed the real cost was dumber: each cell tried about 83 failing rules before its own. the commonest digit, 9, was tried last
```
Characters: 244

Media: docs/social/media/04-division-bar.png (the 123 line), or a small bar diagram: rule order before/after. Source: research/grid-b.md section 0.

Fact check / note: Facts: D62, D63, grid-b.

**Post 27 | Day 13 | evening (reply)**

```text
fix: sort the rules by how often they match. same glyphs, same answers, nothing else changed. 1000/37= went from 845 to 495 microseconds, faster than v3.0. a separate grid for 2 digit divisors needs 2,422 subtables, limit is 2,048, so not built
```
Characters: 244

Media: A before/after bar chart: 845 us vs 495 us for `1000/37=` (v3.1 vs v3.2). Source: docs/releases/v3.2.md.

Fact check / note: Post as a reply to the previous post (short thread). Facts: D63, grid-a.

### Day 14

**Post 28 | Day 14 | morning**

```text
GlyphCalc: an opentype font that does arithmetic while the text is shaped. type 129+871= and 1000 shows up. + - * / , decimals, repeating digits with a bar. no javascript. about 60 KB. here it is running
```
Characters: 203

Media: Screen recording (15 to 30 s) of typing into glyphcalc/demo/index.html: `129+871=`, `512*512=`, `1000/37=`, then ss02 or the rods. Record in Chrome or Safari at a readable zoom.

Fact check / note: The reveal post. Link in the next post: [check: the repo is private as of MORNING.md; make it public or link only a hosted demo].

**Post 29 | Day 14 | evening**

```text
the explainer, if you want to know how it works: a slider goes from 'age 5' to 'phd', and the demo is set in the real font. [check: link once hosted]

windows is untested and it's not a product, it's an experiment
```
Characters: 213

Media: Screenshot of docs/explainer/index.html with the slider at two levels.

Fact check / note: Facts: docs/explainer/README.md; MORNING.md limits.

## Pinned summary for reveal day

Pinned post is longer than 280, so it is a thread or a pinned long post (needs X Premium). Short pin version (under 280):

```text
an opentype font that does arithmetic. type 129+871= and it draws 1000. no javascript, just font substitution rules, about 60 KB. + - * /, decimals, repeating digits with a bar. windows untested, not a product, an experiment. demo and explainer below
```
Characters: 250

Long version (for a thread or a long post, not counted against 280):

> GlyphCalc is an OpenType font that does arithmetic. Type 129+871= and the font draws 1000 after the =. There is no JavaScript and no server: the answer is computed by the font's substitution rules while the text is shaped, using a row of fixed 'rods' like an abacus and a carry pass that runs right to left. It does + and - up to 160 digits, decimals, chains, multiplication up to 20 by 20 digits, and division with the repeating digits barred (1000/37=27.027 with a bar). Regular is about 60 KB. The answer is drawn, not typed, so copy and paste gives back only 129+871=. It has been tested in Chrome, Firefox and Safari on a Mac and across HarfBuzz 2.6 to 15.2; Windows is untested. It is an experiment, not a product.

## Three alternative hooks for the reveal post

1. `i put a calculator inside a font. type 129+871= and 1000 appears. no javascript` (characters: 79)
2. `this font adds numbers. there's no code in it, only 'swap this glyph for that one' rules` (characters: 88)
3. `129+871=1000. the 1000 is not in the text. the font draws it` (characters: 60)

Each one still goes with the screen recording from post on day 14.

## Don't say

- Don't say it works everywhere. Windows DirectWrite was never tested; Android text stacks, live screen readers and Chrome Translate were not tested either; Google Docs cannot load the font.
- Don't say it's a product, an app, a library or 'production ready'. It is an experiment (the repo is a research project with an OFL 1.1 font).
- Don't say it handles any expression. No precedence or brackets (`2+3*4=` is left alone), at most 4 operands in a chain, `*` and `/` take no decimals, sign or chain, division only up to three-digit divisors, numbers up to 160 digits (20 for `*`).
- Don't say it's a general computer or that fonts are Turing complete. It has a fixed number of passes; that was a design fact (research/05).
- Don't say the answer is real text. Copy, search, screen readers and PDF text see only what was typed.
- Don't say it never fails. The promise is narrower: it shows the correct result, nothing, or pending blocks, never a wrong number. That is a tested claim (0 wrong in the red-team sweeps) and a proof for + and - up to 8 digits only, not a universal proof.
- Don't say 'fast' without a number. A sum takes tens of microseconds, a division about 0.5 ms, a 20 by 20 multiply about 4.4 ms; long lines are slow (about 0.1 ms per character).
- Don't say it was built in two weeks, give dates, or name a repo link unless it is public. The repo is private as of MORNING.md.
- Don't claim the Vercel font is the same trick or compare size or performance. Only say it was the spark.
- Don't quote the gpt reply as a fact about LLMs. It is your story beat.
- Don't post any names or emails. If the font credit is needed, the handle on the font is miri-san-so.
- No claims about speed versus other fonts, no 'first ever'. The repo's prior-art notes (research/04) list earlier fonts that compute (for example Fontemon and llama.ttf).

## Gaps still to check

- [check: where the repo or demo will be hosted; it is private at the moment]
- [check: whether you want to attach the gpt screenshot and the abacus meme]
- [check: exact source of the 6,902/6,902 figure for the first design (PLAN.md states it)]
- [check: re-run the Geist font dump so the numbers in post 2 come from your own look]
