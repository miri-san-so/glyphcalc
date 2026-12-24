# GlyphCalc, 3-day Twitter/X story plan

The short version of the story in twitter-story.md (the 14-day plan, which stays). Same facts, same media, same voice, 19 posts over 3 days. Where two posts of the long plan were merged, the corrected wording of the long plan is kept.

Notes for whoever posts this:

- Voice: short, casual, lowercase, first person, honest about dead ends. Edit freely to sound like you.
- Every post is under 280 characters. The count after each post is `len()` of the text as written, counted with Python. The combining bar over repeating digits counts as one character each, which matches X's counting.
- Posts marked (reply) go out as a reply to the post before them, so a beat that needs two posts becomes a short thread.
- Facts come from the repo (PLAN.md, MORNING.md, docs/, research/) via the 14-day plan, whose facts were already checked. Anything not in the repo is marked `[check: ...]`.
- Your own beats are kept in your own words and in order: the Vercel spark, "wonder if we can make it do calculator", "gpt says im dumb...", state machines, the abacus meme. Where a post adds a line after your words, your words come first. The repo's dates run 21 to 24 December 2026; this plan retells it over 3 days, so don't say 'this week' or give dates.
- Real renders in `docs/social/media/` were taken with Playwright in Firefox from `glyphcalc/fonts/GlyphCalc-Regular.woff2` (white on dark, 90px). The PNGs are not mock-ups. `ss01` (soroban rods) did not apply in my headless render, so there is no rods image: record that one in the demo or explainer.
- Bar characters: the repeating-digit bar is U+0305 after each digit. Check it renders on your phone before posting.
- Times: 9am, 12pm, 3pm and so on are your local time zone; any slot works.

## Overview

- Day 1 (7 posts): the spark to the idea. Vercel font, look inside it, "wonder if we can make it do calculator", gpt says im dumb, state machines, the abacus meme, first working `2+2=`
- Day 2 (5 posts): building it. `129+871=1000`, v1 and its rule (no answer beats a wrong answer), v2 (decimals, chains, `512*512=262144`), the weird engine limits (harfbuzz drops the font, chrome reshaping)
- Day 3 (7 posts): v3 to the reveal. Tiered rods and division with the bar, `=?`, the glyph-name print bug caught by the red team, the proof, the speed fix, the reveal, the explainer

## The posts

### Day 1

**Post 1 | Day 1 | 9am**

```text
vercel syntax highlight is so interesting, didnt know you could put a neural engine in a font
```
Characters: 93

Media: Screenshot of the Geist Mono Highlight demo (https://geist-mono-highlight.vercel.app/) with some code colored. Take it yourself; it is Vercel's page, so credit it in the reply if you quote it.

Fact check / note: Your own line, kept as is.

**Post 2 | Day 1 | 9am (reply)**

```text
opened the font file to see how. it's one feature (rlig) and a giant pile of substitution rules. 'swap this glyph for that one if the neighbours look like this'. about 4.5 million of them. that's the whole trick
```
Characters: 211

Media: Terminal screenshot of a fontTools/ttx dump of the Geist font's GSUB table, scrolled to a wall of rules.

Fact check / note: [check: re-run the dump yourself; repo numbers are 4,488,860 rules and 3,603 lookups from research/04.] Post as a reply to post 1.

**Post 3 | Day 1 | 12pm**

```text
wonder if we can make it do calculator
```
Characters: 38

Media: None (text only), or a mock-up of `129+871=` with a question mark after it.

Fact check / note: Your own line, kept as is.

**Post 4 | Day 1 | 3pm**

```text
gpt says im dumb to do arithmetic with arbitrary inputs. fair, a table of every sum can't cover numbers of any length. and rules only see neighbours, so each digit has to carry its own memory: 'digit 7, column 3, carry 1' is just a glyph with a long name
```
Characters: 254

Media: Optional: screenshot of the chat (crop to the reply; only if you really have it), or the before/after glyph stream: `1 2 9 + 8 7 1 =` on top, `A3 A2 A1 op B3 B2 B1 eq` below (PLAN.md section 3).

Fact check / note: Your own beat, kept as given; the glyph-memory idea is from PLAN.md section 3.

**Post 5 | Day 1 | 6pm**

```text
have been thinking of state machines and see if that can help to build this. one catch: a font has no loops. the number of passes is fixed when you build it, so it's a circuit with layers, not a general computer
```
Characters: 211

Media: A hand-drawn state diagram: circles for 'carry 0' and 'carry 1', arrows labelled with digit pairs. Or a row of boxes labelled pass 1 .. pass L (PLAN.md section 2).

Fact check / note: Your own line, kept as is. Fact: not a general computer, proven in research/05.

**Post 6 | Day 1 | 8pm**

```text
remember that abacus meme, that might be the solution lol

the problem was never carrying, it was lining up columns when numbers change length. an abacus has fixed rods, so: a fixed row of answer rods after the =, each one looking back at its two digits
```
Characters: 253

Media: The abacus meme you had in mind (use your own copy), and optionally the diagram: `129+871=` followed by empty boxes, each with a line back to its two digits (PLAN.md section 3).

Fact check / note: Your own line, kept as is.

**Post 7 | Day 1 | 9pm**

```text
2+2=
```
Characters: 4

Media: docs/social/media/01-2plus2.png: a plain dark page with `2+2=` rendered in GlyphCalc (real render, Firefox).

Fact check / note: Post the image with almost no text on purpose. Keep the image the point.

### Day 2

**Post 8 | Day 2 | 9am**

```text
129+871=1000

no javascript. copy the line and you get 129+871= back, the answer isn't text, the font draws it while the text is shaped
```
Characters: 135

Media: docs/social/media/02-129plus871.png (real render). Or a short screen recording of typing it into the demo page (glyphcalc/demo/index.html via `python3 -m http.server 8000` in glyphcalc/, open /demo/).

**Post 9 | Day 2 | 12pm**

```text
v1 does + and - up to 20 digits, and * and / by one digit. 13 lookups however long the numbers are: one pass ripples the carry right to left, like pushing beads on a soroban. bad input is left alone: 2+2= 5 stays 2+2= 5. no answer beats a wrong answer
```
Characters: 251

Media: Screenshot of the demo page example cards, or a crop of docs/versions/v1.md section 2 table.

Fact check / note: Facts: v1.0 notes (13 lookups, 20 digits, one-digit * and /, left-alone rules). A right to left pass can see its own earlier changes, so one pass covers the whole carry.

**Post 10 | Day 2 | 3pm**

```text
v2: + and - up to 160 digits before the point and 8 after. decimals, negative first number, chains: 1.5+2.25-0.75=3.00. and multiplication, a grid filled in one left to right pass: 512*512=262144
```
Characters: 195

Media: docs/social/media/05-chain.png and docs/social/media/03-multiply.png (real renders). The frames are wide; crop to the result if you want.

Fact check / note: Facts: v2 notes. Result keeps the longest fraction, hence 3.00. Multiplication: one row per digit of the second number, up to 20 by 20 digits.

**Post 11 | Day 2 | 6pm**

```text
then i repeated the same pass a lot of times and harfbuzz didn't complain. it just threw away the font's rules and drew plain text. no error. there's a hidden size budget and going over it drops everything
```
Characters: 205

Media: Two lines side by side in a browser: `129+871=` in a plain system font, then in a test font. Or just the plain line, captioned 'what you get when the font is silently dropped'.

Fact check / note: Fact: D21, seen at 1,000 and 5,000 passes.

**Post 12 | Day 2 | 6pm (reply)**

```text
typing in chrome never showed the answer. chrome reuses old shaping and only reshapes the end of what you edit, so the = never saw the digits. fix: make every neighbouring pair a no-op match, which tells chrome to reshape the whole expression every edit
```
Characters: 253

Media: Screen recording of typing `129+871=` into the demo page's text box in Chrome, backspacing, and editing a digit in the middle.

Fact check / note: Fact: D26. Post as a reply to the previous post. Optional extra reply: v2 made a sum slower (12+30= from 35 to about 240 microseconds, MORNING.md known limits); 'so the font got slower to get bigger. noted'.

### Day 3

**Post 13 | Day 3 | 9am**

```text
v3.0 did two things. short sums now use 29 rods instead of 169, so 1+1= went from 193 glyphs to 53. and division by two digits works: 1000/37=27.0̅2̅7̅ with a bar over the repeating part
```
Characters: 186

Media: docs/social/media/04-division-bar.png (real render of `1000/37=` and `1000/123=`). The 123 line is v3.1; crop it out if you want to save it for the speed post.

Fact check / note: Facts: v3.0 notes. The bar is U+0305 combining overline on each repeating digit; check it displays on your phone before posting.

**Post 14 | Day 3 | 11am**

```text
if the font recognises a sum but can't finish it, it now draws =? instead of nothing. harfbuzz has a work budget per line, and when it runs out partway, you get blocks instead of digits. never a wrong number, that's the one promise
```
Characters: 231

Media: Screenshot of the explainer page's `=?` section, or the demo page with a line that gets `=?` (an operand over 160 digits).

Fact check / note: Facts: D57, D51. Pending blocks only on HarfBuzz 15.2 and newer. [check: pick a line that shows =? in your browser; the explainer has a ready example.]

**Post 15 | Day 3 | 1pm**

```text
tried making the font 4 KB smaller by sharing glyph names. red team caught it before release: postscript looks glyphs up by name and the last one wins, so 129+871=1000 would print as 129+871= and a row of 1s. apple's validator rejected it too. reverted
```
Characters: 252

Media: Screenshot of the broken print output if you re-create it; otherwise the table in research/RT8-names.md section 1.

Fact check / note: Facts: RT8-N. Corrected on purpose: the shared names were caught by the red team before release (never shipped), and the PostScript print was simulated, not a real printout. The saving was about 4.1 KB with shared names, about 1.4 to 2.1 KB kept with unique names. [check: you may not have the bad PS output on hand; it is described in RT8-N.]

**Post 16 | Day 3 | 3pm**

```text
+ and - are proven correct for every input up to 8 digits, checked against a model of harfbuzz 15.0. long sums above that are tested, not proven.
```
Characters: 145

Media: A screenshot of the proof summary (research/v3-proof.md, or the explainer's proof cards).

Fact check / note: Facts: D59. Proven to n = 8 for + and -, relative to a validated HarfBuzz 15.0 model.

**Post 17 | Day 3 | 5pm**

```text
v3.1 got 3 digit division (1000/123=8.1̅3̅0̅0̅8̅) but the bigger grid made every division about 35% slower. the hidden cost was rule order: each cell tried about 83 failing rules first. fix: sort by how often they match. 1000/37= went 845 to 495 microseconds, faster than v3.0
```
Characters: 276

Media: A before/after bar chart: 845 us vs 495 us for `1000/37=` (v3.1 vs v3.2), or docs/social/media/04-division-bar.png (the 123 line). Sources: docs/releases/v3.2.md, research/grid-b.md section 0.

Fact check / note: Facts: D62, D63, grid-a, grid-b. Corrected on purpose: the slowdown came from the bigger grid, and rule order was the hidden cost (the commonest digit, 9, was tried last). Same glyphs, same answers. A separate grid for 2 digit divisors needs 2,422 subtables, limit is 2,048, so not built.

**Post 18 | Day 3 | 7pm**

```text
GlyphCalc: an opentype font that does arithmetic while the text is shaped. type 129+871= and 1000 shows up. + - * /, decimals, repeating digits with a bar. no javascript. about 60 KB. here it is running
```
Characters: 202

Media: Screen recording (15 to 30 s) of typing into glyphcalc/demo/index.html: `129+871=`, `512*512=`, `1000/37=`, then ss02 or the rods. Record in Chrome or Safari at a readable zoom.

Fact check / note: The reveal post. Link in the next post: [check: the repo is private as of MORNING.md; make it public or link only a hosted demo].

**Post 19 | Day 3 | 9pm (reply)**

```text
the explainer, if you want to know how it works: a slider goes from 'age 5' to 'phd', and the demo is set in the real font. [check: link once hosted]

windows is untested and it's not a product, it's an experiment
```
Characters: 213

Media: Screenshot of docs/explainer/index.html with the slider at two levels.

Fact check / note: Facts: docs/explainer/README.md; MORNING.md limits. Post as a reply to the reveal post, or on its own.

## Pinned summary for reveal day (day 3)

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

Each one still goes with the screen recording from the day 3 reveal post (post 18).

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
