  /* Level texts: one entry per section, five strings per entry (Age 5, Age 10, High school, Undergrad, PhD). */
  const TEXT = {
    hero: [
      "The letters in this box are secretly little helpers. Type a sum like <code>129+871=</code> and they pass notes to each other along the line until the helpers after the <code>=</code> can show you the answer. Nobody else does the adding.",
      "GlyphCalc is a font: the file that tells a computer what each letter looks like. This font also has rules that swap letters for other letters. Type <code>129+871=</code> and those swaps add the numbers and draw <code>1000</code>, underlined, after the <code>=</code>. Version 3 can also divide by numbers of up to three digits, and it marks an <code>=</code> it could not answer with a small question mark.",
      "GlyphCalc is an OpenType font with a long list of find-and-replace rules inside it. When the browser lays out your text it runs those rules, and they add, subtract, multiply or divide what you typed and draw the answer, underlined, after the <code>=</code>. If a sum is recognised but gets no answer, the <code>=</code> is drawn as <code>=?</code>.",
      "GlyphCalc is an OpenType font whose <code>GSUB</code> table is a program: {{RLIG_COUNT}} lookups under the always-on <code>rlig</code> feature rewrite the glyph stream while the shaper (HarfBuzz in Chrome and Firefox, CoreText in Safari) lays out the line. <code>129+871=</code> becomes 57 glyphs (197 in v2.1, before the short rod frame), and every one except the typed ones and the result is invisible and zero-width.",
      "A fixed cascade of {{RLIG_COUNT}} <code>rlig</code> lookups (GSUB Types 1, 2, 3, 6 and 8 inside Type 7 wrappers) evaluates <code>+ − × ÷</code> during shaping. A font is a composition of rational functions, so it computes one (thesis Theorem 2): widths are bounded (160 integer and 8 fraction digits for <code>+ −</code>, 20 digits for <code>×</code>, 20 digits by one or two for <code>÷</code>) and inside them every result is exact. For <code>+ −</code> it is proven, relative to a validated model of HarfBuzz 15.0, for operands of up to 8 digits, on the v2.0 and v2.1 fonts and on this font (D59)."
    ],
    shaping: [
      "<p>When you press a key, the computer has to find a picture for that letter. A font is a box of letter pictures.</p><p>Most fonts just hand over the picture. In this font the pictures can look at their neighbours and swap themselves for a different picture, like a helper putting on a name tag. Some helpers are invisible: they take up no space at all, so they can carry notes along the line without you seeing them.</p>",
      "<p>Your keyboard sends <b>characters</b>: <code>1</code>, <code>2</code>, <code>+</code>. The font turns each one into a <b>glyph</b>, the shape that gets drawn.</p><p>Fonts also carry <b>swap rules</b>. Ordinary fonts use them to join letters, like drawing <code>f</code> and <code>i</code> as one joined shape. GlyphCalc has {{RULE_TOTAL}} of these rules. Many of its glyphs are invisible, with no shape and no width, so the rules can leave notes for each other inside the line. Click through the stages to watch the first two rules rename the glyphs of <code>12+30=</code>.</p>",
      "<p><b>Shaping</b> is the step between text and pixels. The engine maps each character to a glyph through the font's <code>cmap</code> table, runs the <code>GSUB</code> substitution lookups, then positions the glyphs. Substitution is how Arabic letters join and how ligatures appear.</p><p>A lookup walks along the glyph row and replaces glyphs that match a pattern, including the glyphs around them. GlyphCalc Regular has {{GLYPH_COUNT}} glyphs. Most are internal states with no outline and zero advance width, so they are invisible: the working of the sum is stored in which glyph sits where.</p>",
      "<p><code>cmap</code> maps code points to glyph IDs, then each <code>GSUB</code> lookup rewrites the whole buffer in order. The types that matter here: <b>1</b> single (1→1), <b>2</b> multiple (1→n, the only way to insert glyphs), <b>3</b> alternate, <b>6</b> chained context (backtrack, input, lookahead, nested lookups on the input) and <b>8</b> reverse chaining single (right to left, 1→1, and its lookahead sees glyphs this pass already rewrote). Lookup flags such as <code>IgnoreLigatures</code> and mark filtering sets hide GDEF classes from the matcher.</p><p>All {{RLIG_COUNT}} computing lookups sit under <code>rlig</code> only (D25). <code>rlig</code> is required, so <code>font-variant-ligatures</code> cannot turn it off, and registering them under <code>calt</code> as well made them run twice next to Arabic text (<code>=10001000</code>).</p>",
      "<p>Under the thesis model (Chapter 3), each lookup is a rational function: forward contextual lookups are realised by a bimachine (a right-to-left automaton supplies the regular lookahead), Type 8 by a right-sequential transducer with bounded left lookahead, Types 1 to 4 by morphisms or bounded greedy rewrites. With skipping flags a lookahead can reach an unbounded raw distance, so a pass is rational with regular lookahead and is not sequential in general.</p><p>Composition keeps rationality (Elgot and Mezei), so no fixed font adds numbers of every length: restricted to <code>10*+0=</code>, a correct adder's image <code>{10ⁿ+0=10ⁿ}</code> is not regular (Corollary 2a). Version {{FONT_VERSION}} has {{LOOKUP_TOTAL}} lookups ({{TOP_LEVEL}} top-level), and inside the Type 7 wrappers: {{TYPE_COUNTS}}.</p>"
    ],
    shapingCaption: [
      "Solid boxes are pictures you can see. The words underneath are the helpers' secret names.",
      "These are the real glyph names inside the font. After the first two rules the digits look the same on screen, but their names now say which number they belong to.",
      "Real stream of <code>12+30=</code> from the shipped font. TAG renames each digit by operand (<code>xT2_1</code>: a digit of operand 2, counting from the right); CONFIRM accepts the left boundary and renames them <code>cd…</code>.",
      "Real stream of <code>12+30=</code>. TAG is Type 8 (right to left), CONFIRM Type 6 (left to right): the right guard is decided first, then the left boundary.",
      "Real stream of <code>12+30=</code>. TAG (right-sequential) and CONFIRM (left-sequential) together give the two-sided decision a bimachine would make; a rejected expression is reverted to the typed glyphs."
    ],
    pipeline: [
      "<p>Watch the helpers work. Pick a sum and move the slider one step at a time. Black boxes are what you see on the screen. Grey dotted boxes are helpers you can't see.</p>",
      "<p>Pick a sum and step through the font's {{RLIG_COUNT}} rule lists in order. Each step is one pass along the whole line. Solid tiles are drawn on screen; dashed tiles are invisible glyphs that hold the working. Many steps do nothing for a given sum: the division steps skip a plus sum.</p>",
      "<p>This is the real glyph stream, step by step. It was captured by shaping each example with copies of the font cut off after 0, 1, 2 … {{RLIG_COUNT}} lookups (uharfbuzz, HarfBuzz 15). Runs of identical glyphs are collapsed, so <code>×21</code> means 21 copies.</p>",
      "<p>Captured by shaping with the shipped Regular font, its <code>rlig</code> list truncated to the first k lookups (uharfbuzz, HarfBuzz 15). Each tile is one glyph, or a run of identical ones; tooltips give the state the name encodes. The examples cover both rod tiers, one- and two-digit division, the cut marker, the grid and a guarded date.</p>",
      "<p>Stage k is the exact output of the font restricted to its first k <code>rlig</code> lookups, the same truncation the abort tests use to attribute op costs to lookups (<code>c₀ ≤ … ≤ cₙ</code>, n = {{RLIG_COUNT}}). Collapsed runs are a display choice only.</p>"
    ],
    pipelineMore: [
      "<p>A short sum grows to about 50 helpers, a division by 37 to 370, and the answer only shows up at the very end.</p>",
      "<p>Watch the line grow after the <code>=</code>, and the answer appear only in the last steps. Lookups that have nothing to do for your sum are crossed out in the strip. Try <code>1000/37=</code>: it builds one block of cells for each step of long division.</p>",
      "<p>For <code>+</code> and <code>−</code> the font builds a short row of 29 rods after the <code>=</code>, reads each number into them, carries, and then shows the result; a number with more than 20 digits before the point gets 140 more rods. Everything stays invisible until SEAL and REVEAL, and the <code>=</code> keeps its <code>=?</code> until REVEAL_EQ.</p>",
      "<p>For <code>+ −</code>: PAD inserts <code>sgnSlot</code>, <code>stopC</code> and R1 = W1 + F + 1 = 29 rods (W1 = 20, F = 8). FETCH_t (Type 8, <code>IgnoreLigatures</code>) lets rod k read operand t's digit at the fixed distance R1 + t + 2; the operand read becomes GDEF ligatures (<code>hd*</code>). An integer part over 20 digits leaves <code>ovf1</code>, and EXPAND, UNHIDE and FETCH_1L to FETCH_4L complete the 169-rod frame (D56).</p>",
      "<p>Only Type 2 changes length (PAD_OPERANDS, PAD, EXPAND, KDIV_EXPAND, REMAINDER via Type 6 calling Type 2), so all right-to-left work is length-preserving Type 8. With a constant number of passes, Theorem 4 forces total context Σ C_ℓ to grow linearly in N (≥ 0.2076·N − O(L·log R) for G ≤ 65,535 glyphs); the frame pays it as fixed reads across up to {{LONGEST_CONTEXT}} glyphs.</p>"
    ],
    pipelineCaption: [
      "This is real: we ran the real font and took a picture of the line after every step.",
      "Real data from the shipped font. The strip shows all {{RLIG_COUNT}} rule lists; the red one is the step you are on.",
      "The strip lists the {{RLIG_COUNT}} <code>rlig</code> lookups in the order they run. A crossed-out lookup changes nothing for this example (for <code>+</code>, the <code>×</code> and <code>÷</code> lookups do nothing).",
      "Lookup types, flags and rule counts are read from the compiled font and <code>build/GlyphCalc-Regular.stats.json</code> (<code>rule_counts_top_level</code>). Glyph meanings: <code>src/glyph_inventory.py</code>, <code>src/div_grid.py</code> and <code>src/constants.py</code>.",
      "A truncated font is equivalent to an abort exactly at a lookup boundary on HarfBuzz ≥ 15.2: the step after SEAL shows the pending blocks that engine would draw, and the <code>=?</code> it would keep."
    ],
    rods: [
      "<p>An abacus has rods with beads. Each rod is one place: ones, tens, hundreds. GlyphCalc puts invisible rods after the <code>=</code>.</p><p>Each rod collects its digits. If a rod gets 10, it is too full: it keeps 0 and passes 1 to the rod on its left. Press play and watch the 1 hop all the way along: that's why 129 + 871 is 1000.</p>",
      "<p>After the <code>=</code> the font builds a row of invisible rods, one for every column the answer could have. First each rod adds up its column: 9 + 1 = 10 in the ones, 2 + 7 = 9 in the tens, 1 + 8 = 9 in the hundreds.</p><p>Then, from right to left, a 10 becomes 0 and gives 1 to its left neighbour, which turns that 9 into 10, and so on. The beads show each rod the way a soroban would: the top bead is worth 5, each bottom bead 1.</p>",
      "<p>Each rod is one column of the result. The FETCH passes write column sums: 8, 7, 1 after reading 871, then 9, 9, 10 after adding 129.</p><p>NORMALIZE runs right to left, so when a rod is rewritten its right neighbour already holds its carry: 10 → 0 carry 1; 9 + 1 → 0 carry 1; 9 + 1 → 0 carry 1; 0 + 1 → 1. The values on the rods are decoded from the real glyph names (<code>rvp10_L</code>, <code>ne0_p1</code>, <code>nep1_0</code>).</p>",
      "<p>Rods sit at fixed offsets from their operand digits (R1 + t + 2 in the ligature-filtered view), so the whole frame fills in one Type 8 pass per operand, whatever the lengths (D36).</p><p>NORMALIZE is Type 8, and a Type 8 rule's lookahead sees the right neighbour after this pass rewrote it, so the carry travels as part of that glyph's identity (<code>ne{digit}_{carry}</code>) and the whole chain resolves in one pass. The rods themselves never become visible: only SEAL and REVEAL draw digits.</p>",
      "<p>Lemma 5 (constant offsets) makes each rod's source a constant distance away in the view; the research 4-pass adder built on it is proven correct by induction from k = 1 leftwards and was verified to W = 32,000. The shipped frame uses the same reads with signed column sums, one fetch per term of a chain of up to 4, in two tiers.</p><p>The carry monoid {kill, propagate, generate} is aperiodic, so by Krohn–Rhodes one flip-flop suffices, which is why one right-sequential pass carries, across the tier boundary too: rod 30 of the long family reads rod 29's carry like any neighbour.</p>"
    ],
    rodsCaption: [
      "These are the real rods for 129+871. The red bead colour means 'this is the answer you see'.",
      "Rod values come from the real glyph names in the shaped line. Dashed beads mean the rod is still invisible on screen.",
      "Five of the 20 integer rods of the short frame of <code>129+871=</code>, decoded from the stream after each lookup. Beads: heaven bead 5, earth beads 1 each, as in the font's own <code>ss01</code> display.",
      "Stages, by lookup: PAD, FETCH_1, FETCH_2, NORMALIZE, ZEROS, SEAL, REVEAL. The NORMALIZE animation shows the right-to-left order of a Type 8 pass; the data are its end state.",
      "The ones rod is found from the finished stream (the last visible result digit), so the decoder follows the frame. Shipped chain passes: verified (exhaustive chains, reachable coverage {{COVERAGE_OBSERVED}} of {{COVERAGE_OBSERVED}}); + and − with operands of up to 8 digits: proven under the HarfBuzz 15.0 model (D59, re-run on this font)."
    ],
    grid: [
      "<p>Times is harder, so the font builds a little table after the <code>=</code>. Each row belongs to one digit of the second number.</p><p>Every box does a small times sum, adds what the row before gave it, and adds a note from the box on its right in the same row. No box ever holds more than 99. At the end the answer boxes read the table from the bottom up.</p>",
      "<p>For <code>512×512</code> the font builds one row of cells for each digit of the second number (2, 1 and 5). Each cell multiplies one digit of 512 by its row's digit and adds a digit from the row before, like long multiplication on paper. Each cell also takes the carry from its right neighbour in the same row, so the carries ripple along every row as the font works from right to left.</p><p>Then 40 answer rods each read one column: <code>262144</code>.</p>",
      "<p>D43's soroban grid: one row of 21 cells per digit of B, each with its B digit built in. FILL: row 0 reads A's digits, other rows copy them. ROW RIPPLE (v3.4): each cell computes digit(previous row, column below) + a×b + the carry of its right neighbour in the same row, at most 9 + 81 + 9 = 99, and keeps the final digit and the carry out. The font works right to left, so the neighbour is already finished, and the carry is the first thing the rule tests.</p><p>No separate carry pass is needed: the top row is final after MUL_CSA, then each result rod reads its column at the fixed distance 2N + 2 = 42. (v3.3 kept carry-save pairs and a fifth lookup, MUL_CARRY, to ripple the top row.)</p>",
      "<p>All four MUL_* lookups (MUL_FILL_A0, MUL_FILL_A, MUL_CSA, MUL_READ) are Type 8 and make no nested calls. GDEF classes keep every read at a fixed view distance: row heads <code>bx*</code> are ligatures, blank upper cells and grid body cells are marks, and MUL_FILL_A0 and MUL_READ run with <code>IgnoreLigatures IgnoreMarks</code>.</p><p>N = 20 digits each way. Cost is O(q·N²) on HarfBuzz ≥ 12 (v3.0 run: median 365 µs for <code>512*512=</code>, 4.7 ms for 20 × 20 digits on HarfBuzz 15; the v3.4 row ripple makes 20 × 20 about 3× faster, research/mul-ripple.md); HarfBuzz ≤ 11 charges the grid nothing.</p>",
      "<p>Raster-scan lemma, mirrored for Type 8 (v3.4, D65): cell (j, k′) depends on its right neighbour (j, k′−1) at distance 1 and on (j−1, k′+1) at N+1, both to its right and already rewritten, so one pass evaluates the whole grid. Invariant: carry ≤ b (Lemma 1, by induction), so s ≤ 10b + 9 ≤ 99, and the leftmost cell has no carry out. Checking the carry first rejects a wrong rule after one glyph test instead of up to N+2. Verified on 4,027,600 lines (8,055,200 shapings): 0 wrong, 0 visible differences from v3.3.</p><p>The rejected D30 7-pass grid needed 174% of HarfBuzz 2.6.4's budget at N = 16. The shipped grid's peak is 42.2% of 14.2.1's (<code>9×</code> followed by 11 digits).</p>"
    ],
    gridCaption: [
      "Real boxes from the real font, laid out in rows so you can see the table.",
      "The cells are real glyphs from the shaped line, arranged in rows and columns so the table is easy to read. Only the right-hand columns are shown; the rest stay 0.",
      "Cells are real glyphs from the stream (uharfbuzz, HarfBuzz 15), placed by column: row j's cell k′ is column k′ + j. Small raised digit: the carry the cell passes left. Red digits are final. Higher columns are all zero and hidden.",
      "Decoded from <code>xb*</code> (blank, B digit baked in), <code>xf?_a_b</code>, <code>xs?_digit_carry</code> (the top row <code>xsP</code> is already final) and <code>xr*</code> rods; the linear stream order is: A padded to 20, operator, top row first, then lower rows, <code>eqX</code>, <code>topX</code>, 40 rods.",
      "Stream offsets: row heads are found by <code>bx[LMTU]d</code>, each followed by 21 cells (k′ = 20 … 0); rod c is the c-th glyph from the end. Source: <code>src/gsub_program.py</code> (<code>ripple_outputs</code>, <code>emit_mul_ripple</code>, <code>emit_mul_read</code>)."
    ],
    divide: [
      "<p>Sharing 17 sweets among 5 friends: each gets 3 and a bit more. The font writes the bit as a decimal, <code>3.4</code>. Sometimes the bits never stop, like 10 shared by 3. Then the font draws a little bar over the part that repeats: <code>3.3̅</code> means 3.333… for ever.</p><p>Now the font can also share by bigger numbers, like 37. If the digits go on too long without stopping or repeating, it shows the first 8 and three dots: <code>…</code>. Tick the box and the font shows the leftover instead: <code>27r1</code>.</p>",
      "<p>Division gives an exact decimal. If it stops, you see all of it: <code>7/8=0.875</code>. If some digits repeat for ever, the font draws a bar over the repeating group: <code>22/7=3.1̅4̅2̅8̅5̅7̅</code> means 3.142857142857…</p><p>New in v3.0: the number you divide by can have two digits. v3.1 allows three: <code>1000/123=8.1̅3̅0̅0̅8̅</code>. <code>1000/37=27.0̅2̅7̅</code>. If the decimal neither ends nor repeats within 8 digits, you get 8 digits and <code>…</code>: <code>1/97=0.01030927…</code>. The <code>ss02</code> switch shows the whole number and what is left over: <code>1000/37=27r1</code>.</p>",
      "<p>For a one-digit divisor d the digits after the point depend only on d and the last remainder r, so the font keeps all 36 possible fractions ready-made and writes the right one in a single step (v2.1, D55).</p><p>A two-digit divisor has too many remainders for that, so v3.0 really does long division: a grid of cells after the operator, one block per digit of the first number and 8 more blocks for decimals. Each block finds one digit and passes its remainder on. The font compares remainders to find where the decimal ends or starts to repeat (D58). A three-digit divisor is not recognised: the line stays as typed.</p>",
      "<p>v3.0 (D58): A of 1 to 20 digits ÷ B of two typed digits (a leading zero is allowed, <code>100/07=</code>) runs on 18 new <code>rlig</code> lookups between MUL_READ and LOCAL, plus KDIV_FORM under <code>ss02</code>. KDIV_EXPAND turns every copied digit into a phase block of 25 glyphs; KDIV_CASCADE runs every phase in one Type 8 pass; KDIV_EQ0 to KDIV_EQ8 compare remainders through mark filtering sets; KDIV_DECIDE and KDIV_STATUS mark each fraction digit plain, barred, hidden or cut; KDIV_FREAD writes the result, marker first. <code>5/00=E</code>. One-digit divisors keep the v2.1 path.</p><p>v3.1 (D62): B may have up to three typed digits (K = 3), so <code>1000/123=</code> shows <code>8.1̅3̅0̅0̅8̅</code> (<code>ss02</code>: <code>8r16</code>). The phase block grows to 5K + 15 glyphs (30 at K = 3). Grid trims size the grid to the dividend length, and GSUB compaction merges subtables (class-based format 2 contexts), with no change in behaviour: 911,565 shapings, 0 differences on 6 HarfBuzz builds. A divisor of four or more digits shows a bare <code>=</code> (72.4× growth, over the 64× target). v3.1 made grid divisions about 35% slower; v3.2 (D63) won it back by trying KDIV_CASCADE's mutually exclusive subtables in measured frequency order: <code>1000/37=</code> 845 → 495 µs, faster than v3.0, with identical output and op counts. The paragraph above describes the v3.0 grid at K = 2; the cost figures below are v3.0 too.</p><p>The cost is large: against the same engine built without the grid (<code>--div-digits 0</code>), +595 glyphs, +19 lookups, subtables 744 → 2,042, GSUB +113,894 B and WOFF2 +18,764 B (<code>glyphcalc/README.md</code>; {{GLYPH_COUNT}} glyphs in all); <code>1/10=</code> grows {{WORST_GROWTH}}× (target 64×, CoreText cap about 128×).</p>",
      "<p>Display option (c), the user's decision: the exact decimal in standard form when the expansion ends or repeats within F = 8 fraction digits, otherwise 8 digits truncated and the cut marker. r_j = r_(j−p) for the first such j gives the repetend of length p; r_j = 0 ends it. The marker is written before any digit (KDIV_FREAD runs right to left), so an abort or CoreText's cap can never show truncated digits without <code>…</code>; its sealed form draws three small squares, never a digit block.</p><p>Why a grid: a transducer for B of K digits needs about 10^(2K)/2 states; non-restoring rows (8B, ±4B, ±2B, ±B, correction) fit Type 8, whose row writes its sign cell last. K = 3 and 4 break the 64× growth target (research/v3-div-v2.md §6.3), so v3.0 stops at K = 2. On HarfBuzz 2.x a line of about 23 to 28 or more short two-digit divisions is blank (output cap, D38, fail-closed).</p>"
    ],
    divideCaption: [
      "Drawn by the font, right now. Tick the box to see the leftovers.",
      "Live text in the real font. The box switches on the font's <code>ss02</code> feature with CSS <code>font-feature-settings</code>; no script works out an answer.",
      "Live text in GlyphCalc Regular. Each caption describes the input; the digits after <code>=</code> come from the font.",
      "Sources: D55, D55a, D58 and D62 in <code>research/DECISION-LOG.md</code>, <code>research/v3-div-v2.md</code>, <code>research/v3-compact.md</code>, <code>docs/releases/v3.1.md</code>, <code>docs/CHANGELOG.md</code>.",
      "Division tests (CHANGELOG v3.0): <code>test_div_v2</code> with K = 2, 145,943 lines per style, 0 failures, 0 aborts; in the forced-abort tests every cut inside a KDIV_* lookup leaves <code>=?</code> (CHANGELOG v3.0)."
    ],
    abort: [
      "<p>Sometimes the computer runs out of time and stops the helpers halfway. A careless calculator might then show a wrong answer.</p><p>GlyphCalc's helpers keep the answer hidden until the very end. If they are stopped early, you see nothing, or red crossed-out boxes ▮ that are clearly not numbers, and the <code>=</code> keeps its question mark. Move the slider to stop the helpers at different moments.</p>",
      "<p>Browsers give text layout a work budget. If a very long line uses it up, the layout engine stops in the middle. GlyphCalc keeps all its working invisible until the last steps, so a stop shows the right answer, no answer, or underlined blocks crossed by a white X ▮ that can't be read as digits. Since v3.0 the <code>=</code> of a sum without its answer is drawn <code>=?</code>.</p><p>Move the slider to stop a real engine at different points.</p>",
      "<p>HarfBuzz counts operations (<code>max_ops</code>). The slider replays real shapings of the line with smaller and smaller budgets, on test builds of three HarfBuzz versions. What happens when the budget runs out changed between versions: up to 11.x only the extra work is refused, 12 to 15.1 stop left-to-right passes but finish right-to-left ones, and 15.2 and newer stop everything.</p><p>In every case the outcome is the right answer, nothing, or pending blocks. The tests count 0 wrong, and 0 plain <code>=</code> next to blocks.</p>",
      "<p>Outcomes (D33, D37, D51): <b>correct</b>; <b>no result</b>; <b>partial</b> (several expressions, each showing exactly its result or none); <b>pending</b> (blocks, possibly followed by the true last digits); <b>WRONG</b>. Every computed glyph stays a zero-width state until SEAL, the last forward pass, which can only start after every earlier pass finished. SEAL makes only the last digit visible, and REVEAL (Type 8) uncovers right to left from it.</p><p>On 15.2+ REVEAL itself can be cut, so the sealed digits and signs draw as an underlined block crossed by a white X ▮ (D54), and the sealed cut marker of a division draws three small squares. v3.0 adds the mark: from CONFIRM on, a recognised <code>=</code> draws <code>=?</code> until REVEAL_EQ sees its visible result (D57). The new division line shows the grid's cuts: every cut inside a KDIV_* lookup leaves <code>=?</code>.</p>",
      "<p>Budgets (ch. 6): 2.6.4 <code>max(64·len, 1024)</code> charging only nested calls; 12 to 15.1 <code>max(4096·len, 65536)</code>, also charging successful context spans ≤ 255, with <code>apply_forward</code> stopping and <code>apply_backward</code> not; 15.2+ <code>max(65536·len, 524288)</code> plus <code>len/16</code> per pass and <code>skipped/32</code>, and <code>apply_backward</code>, the stage loop and nested-record loops all check <code>buffer->successful</code>.</p><p>Claim 6.1 (ARGUED): with one-glyph substitutions an abort can fall between any two, and a single Type 2 or Type 4 reveal would need a hidden form that distinguishes about 10<sup>L</sup> results, beyond 65,536 glyph IDs for L ≥ 5. So intermediate states must be non-numeric. The pre-D50 control font shows 6,198 WRONG on 15.2.0. The v3.0 fonts show {{ABORT_WRONG}} in {{ABORT_SWEEPS}} engine sweeps ({{ABORT_SHAPINGS}} budget-cut shapings, with and without <code>ss02</code>), with 0 MISLEADING and 0 FALSE_MARK.</p><p>D55a still binds: a Type 4 ligature is not abort-atomic on HarfBuzz ≥ 12, so no ligature may touch visible glyphs.</p>"
    ],
    abortCaption: [
      "This is real: the computer was really stopped at each of these moments and we wrote down what it showed.",
      "Real runs. Each slider step is a range of budgets that all gave the same picture.",
      "Real shapings with the repository's budget-override builds of HarfBuzz 15.2.0, 14.2.1 and 11.0.0 and the shipped Regular font. Every budget inside SEAL and REVEAL was tried; elsewhere up to 1,500 evenly spaced budgets.",
      "Each slider stop is a run of consecutive measured budgets with the same lookup and the same picture, with the <code>=?</code> kept. HarfBuzz 11.0.0 charges only nested calls, so <code>129+871=</code> costs it 30 ops and the whole sweep is exhaustive.",
      "Lookup attribution: c_k = ops used with the first k <code>rlig</code> lookups; an abort at budget b lands in the first k with c_k > b (<code>tests/test_abort_engines.py</code>). Classification: <code>test_abort_safety.classify</code> on the text without the marks, <code>qmark_states</code> for each <code>=</code>."
    ],
    guards: [
      "<p>A good helper never guesses. If you already wrote <code>2+2= 5</code>, the helpers think \"someone wrote an answer here\" and stay quiet. If it looks like a date or a phone number, they stay quiet too.</p><p>On the left: what an older version drew by mistake. On the right: what the font does now, live.</p>",
      "<p>A calculator font must not add an answer where none is wanted. Dates like <code>2024-12-23=</code>, phone numbers, thousands written <code>1 000</code>, and answers you already wrote (<code>2+2= 5</code>) are left exactly as typed.</p><p>Testers attacked earlier versions with hundreds of tricky lines. On the left is what an older font drew; on the right, the font in this page drawing the same text live.</p>",
      "<p>The guards live in TAG and CONFIRM. A digit followed by spaces spoils the next number (thousands groups). Two ASCII hyphens in one chain mean a date or a phone number. An <code>=</code> followed by any visible glyph and a digit, or by a sign, point, dash or currency sign, is a written answer. Look-alikes (<code>·</code>, <code>√</code>, <code>𝟏</code>, Arabic-Indic digits, superscripts, <code>O</code> or <code>l</code>) are drawn in the same style but never compute.</p><p>A number with a sign in front, like <code>-3+5=</code>, needs a space or a word before it in Regular: <code>Balance -3+5=</code> gives 2, but <code>-3+5=</code> at the very start shows nothing (D54), because a cut-off run could otherwise start with a stray minus.</p>",
      "<p>RT1, RT4, RT5 and RT6 live on as regression tests with the exact expected line for both fonts ({{RED_TEAM}} lines in the HarfBuzz suites). Space runs of any length are guarded by two state glyphs, <code>spG</code> and <code>spD</code>, that carry the decision across the run in O(1) per glyph (D40).</p><p>Run splits are outside the font's view: a host that shapes <code>1</code> and <code>29+871=</code> separately makes Regular show 900, while Strict, which needs a <code>=</code> or space start in the same run, shows nothing (see Limits).</p><p>D54 (RT5) added more no-result cases: a signed first operand needs a space or <code>=</code> right before the sign, after a hard boundary; <code>7-9=(-2)</code>, <code>(2+3) -3+5=</code>, <code>2 = 3+4=</code> and <code>1，000+1=</code> are left alone; 285 covered glyphs are inert. v3.0 (RT6) adds the keycap U+20E3 and VS16 to the inert glyphs: <code>1⃣+1=</code> and <code>1️000/7=</code> show nothing in HarfBuzz and WebKit, while a keycap bullet followed by a space computes. Chrome and Firefox on macOS draw a digit followed by VS16 with the emoji font, which splits the run before GlyphCalc sees VS16, so there <code>000/7=</code> computes on its own in Regular (RT7 F2, a documented host limit; Strict shows nothing).</p>",
      "<p>The accepted input language is regular and is specified by <code>testlib.Oracle</code> (<code>starts_expression</code> and the guard functions); font and oracle agree on {{HB_LINES_REGULAR}} lines (Regular) and {{HB_LINES_STRICT}} (Strict) in the v3.0 run. The pre-D50 font fails 107 of the 185 RT4 lines in Regular and 73 in Strict.</p><p>Before RT6, U+20E3 was uncovered and so a valid left boundary in Regular (<code>1⃣000/7=</code> showed <code>0</code>), and VS16 was transparent to HarfBuzz's context matching (<code>1️000/7=</code> showed <code>1000/7</code>). Both are now covered: the keycap as a key frame, VS16 with no outline and no advance. That holds wherever GlyphCalc shapes the whole run (WebKit, CoreText, HarfBuzz apps). RT7 F2: Chrome and Firefox on macOS draw digit + VS16 with the emoji font, so in Regular <code>1️000/7=</code> shows <code>1000/7=0</code> and <code>1️⃣2+3=</code> a keycap and <code>2+3=5</code>; Strict shows nothing in all three browsers. RT7 F9: HarfBuzz 2.6.4 skips VS16 in matching, so <code>1️000/7=</code> computes 1000/7 there, which reads correctly.<p>RT7 F1 (v3.0): the characters HarfBuzz hides but does not skip, the Mongolian free variation selectors U+180B to U+180D and U+180F and the TAG characters U+E0020 to U+E007F (100 code points), are covered by one glyph with no outline and no advance, so they no longer make an invisible boundary inside a number.</p><p>Documented residuals: <code>2+2=/=5</code> shows 4; an uncovered character (CJK, emoji) is still a hard boundary, so <code>字 -3+5=</code> computes; <code>(2+3) = 5+1=</code> computes; WebKit splits runs at SHY, ZWSP and elements; CoreText takes <code>é</code> from a fallback font, which ends the run.</p>"
    ],
    guardsCaption: [
      "The right-hand column is drawn by the font right now, in your browser.",
      "Left column: real output of an older font, decoded by the test tools. Right column: live.",
      "\"Older font\": the pre-D50 font in <code>tests/fixtures/d50-control/</code> (RT4 cases) or the pre-rework v1 control in <code>tests/fixtures/v1-control/</code>, shaped with uharfbuzz. \"Live\": this page's font. <code>10−2−3=</code> with the real minus sign U+2212 computes; ASCII hyphens do not.",
      "Inputs from <code>tests/rt4_cases.py</code>, <code>tests/rt1_cases.py</code> and <code>tests/rt6_cases.py</code>; red-team reports in <code>research/RT4-A-misreads.md</code>. The hyphen guard is D52; the written-answer guard D42, D50 A3 and D54; look-alikes D50 A4 and A9; signed-chain licensing, inert covered glyphs and prose equality D54; keycap and VS16 RT6-A A2 and RT6-B B2.",
      "Old outputs are decoded with the control fonts' own display maps; a struck-through segment is a result the old font inserted. All listed lines are in the regression suites run on six HarfBuzz versions and CoreText."
    ],
    proof: [
      "<p>How do we know the font never gets it wrong? We tried it a lot. Hundreds of thousands of sums, on lots of different computers, and we checked every answer with a normal calculator.</p><p>For plus and minus with numbers up to 8 digits, a computer also checked every possible sum at once, which is called a proof.</p>",
      "<p>The font was checked against an ordinary calculator program on hundreds of thousands of lines: every pair of 1- and 2-digit numbers for every operator, long numbers, chains, tricky text. It was run on six versions of the HarfBuzz engine, on Apple's CoreText, and in Chrome, Firefox and WebKit.</p><p>For <code>+</code> and <code>−</code> there is now more than testing: a program followed every rule of the font for all numbers of up to 8 digits at once, and showed that the answer is always right.</p>",
      "<p>Each check compares what the font draws with an independent reference (the oracle in <code>testlib.py</code>). Some checks are exhaustive: every operand pair of 1 to 2 digits for all seven operator characters, and more. Another decoder reads only the glyph outlines, so a mistake in the font's own name table can't hide an error.</p><p>The proof (D59) runs the font's lookups on sets of inputs instead of single ones, using decision diagrams, the way hardware is verified.</p>",
      "<p>Coverage is <i>reachable</i> coverage (D44): every one of the {{COVERAGE_DEFINED}} defined mappings is either observed ({{COVERAGE_OBSERVED}}) or proven unreachable ({{COVERAGE_UNREACHABLE}}), and the test fails if a \"proven unreachable\" mapping is ever observed. Every abort test has a negative control: an older font that must fail, so the test is known to see the bug.</p><p>D59: symbolic simulation of every <code>rlig</code> lookup on buffers whose cells are sets of glyphs guarded by MDDs over the digits, ordered from the units column. One path per shape; 0 broken cells.</p>",
      "<p>PROVEN, relative to a model of HarfBuzz 15.0 GSUB that was validated glyph for glyph against uharfbuzz (about 16 million final buffers in the v2 runs): every line <code>A op B =</code>, op <code>+ - −</code>, |A|, |B| ≤ 8, shows exactly <code>str(int(A) op int(B))</code>, for the v2.0 and v2.1 fonts and for the tiered v3 engine (192 shapes, 3.70 × 10¹⁶ lines, 70.5 s). It was re-run on this final v3.0 RC font, with <code>=?</code>, the division grid and the RT7 F1 glyph: PROVEN at n = 8 (192 shapes, 3.70 × 10¹⁶ inputs, one path per shape, 72 s), with the model validated again (AGREE on 61,566 lines over all 192 shapes, 0 mismatches against uharfbuzz 15.0.0 and the Oracle) and at n = 3 on all 3,696,300 shapings, 96,000 per-lookup snapshots included (research/v3-proof.md §14, §15). On the shipped v3.4 font (Version 3.400, with the row-ripple grid and the three-digit divisor grid) the same n = 8 run is PROVEN again: 192 shapes, 3.70 × 10¹⁶ inputs, 0 broken cells, 127.7 s (<code>research/artifacts/v3/proof/results/prove_shipped-v3.4-qmark-div3_n8.json</code>).</p><p>Caveats: budgets are not modelled (shapings are assumed to complete); the shipped-font slice never reaches EXPAND (n ≤ 8 &lt; W1 = 20), so the long tier rests on small tiered frames of the same generator (ARGUED transfer); a monolithic transducer needs ≥ 10^W states (Myhill–Nerode), which is why the proof is symbolic. Independent review: SOUND WITH CAVEATS.</p>"
    ],
    proofMore: [
      "<p>The answer was right every single time.</p>",
      "<p>Every test passed. Some tests use broken old versions on purpose, to make sure the tests really notice mistakes.</p>",
      "<p>Abort tests stop the engine on purpose hundreds of thousands of times. On every engine: 0 wrong, and no plain <code>=</code> next to an unfinished answer.</p>",
      "<p>Engines: HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0 (built from source), uharfbuzz 15.0, CoreText via a Swift harness, Chrome, Firefox, WebKit and Safari. Invariants {{INVARIANTS}}.</p>",
      "<p>Provenance: the figures are read from <code>glyphcalc/tests/reports/*.json</code> on <code>release-v3.4</code>, written by the v3.4 suite (12 steps in the parallel run, <code>SOURCE_DATE_EPOCH=1798000000 sh tests/run_all.sh --parallel</code> with real Safari, and the other 9 run on their own after its scheduler starved; the coverage figures are still the v3.3 run until the v3.4 coverage reports land). The proof figures are from <code>research/v3-proof.md</code> §0, §12, §14 and §15; the review is <code>research/v3-proof-review.md</code>.</p>"
    ],
    limits: [
      "<p>GlyphCalc can't do everything. Very long lines can be too much work. Some programs cut your sum into pieces before the font sees it, and then a piece can look like a different sum. The Strict font would rather show nothing in that case.</p><p>Screen readers can't read the drawn answer, or the question mark: they are only pictures.</p>",
      "<p>The font only sees one piece of text, a \"run\", at a time. If a program splits <code>129+871=</code> into two runs, the font sees <code>29+871=</code> on its own, and the Regular font answers 900. Try the switch. The Strict font refuses unless the sum starts after a space or an <code>=</code>, so it shows nothing.</p><p>Copy and paste, search and screen readers only get what you typed. Not yet: dividing by three-digit numbers, brackets, and doing <code>×</code> before <code>+</code>.</p>",
      "<p>Host rules (each found by a test): one font file, never sliced by <code>unicode-range</code>; one line per expression (<code>white-space: nowrap</code>, <code>word-break: keep-all</code>); one plain text node per expression, styled with colour, not size or weight; in a Chrome canvas set <code>textRendering = \"optimizeLegibility\"</code>; keep lines under 10,000 characters; isolate in right-to-left text; <code>font-display: block</code>. In Regular, start a signed chain after a space or a word (<code> -3+5=</code>, <code>Balance -3+5=</code>).</p><p>Not tested yet: DirectWrite (Windows apps, Office), Android, live screen readers. Size limits: <code>+ −</code> 160 digits before the point and 8 after, 2 to 4 operands; <code>×</code> 20 digits each; <code>÷</code> 20 digits by one or two digits.</p>",
      "<p>Engine limits: CoreText skips every later lookup once a line grows past about 128× its length (worst now <code>1/10=</code> at {{WORST_GROWTH}}×; <code>1+1=</code> {{ADDSUB_GROWTH}}×) and runs no GSUB on lines over 10,240 UTF-16 units; HarfBuzz 2.x caps output at <code>max(32·len, 8192)</code>, so a long line of packed short sums or grid divisions shows nothing; Firefox shapes in pieces of 32,760 characters; HarfBuzz ≤ 2.7 reverses right-to-left runs, so Strict never computes in one.</p><p>A two-digit division takes 0.6 to 1.7 ms on HarfBuzz 15 and is the heaviest line in HarfBuzz 14.x's op budget (about 22%).</p>",
      "<p>Open: the DirectWrite behaviour of Type 8 lookups with <code>IgnoreLigatures IgnoreMarks</code>, mark filtering sets and long backtracks; Claim 6.1 is ARGUED, not PROVEN; the D59 proof covers <code>+ −</code> only, up to 8-digit operands, and the long tier rests on the small-frame argument.</p><p>Still planned (docs/versions/v3.md): divisors of four or more digits (72.4× growth, over the 64× target), precedence and brackets, and the multi-board fallback.</p>"
    ],
    splitCaption: [
      "Tick the box: the line is cut in two. Regular now draws the answer to a different, smaller sum. Strict draws nothing.",
      "With the box ticked, the digits after the cut are a little larger, which makes the browser shape them as a separate run. Regular then computes <code>29+871=</code> and draws 900; Strict shows nothing.",
      "Live: a size change splits the shaping run in Chrome and Firefox (WebKit also splits at every element). This is why the host rules ask for one plain text node per expression, and why untrusted text should use Strict.",
      "Chrome and Firefox compute across plain spans, a colour change and a link, but split at a size change and at <code>&lt;wbr&gt;</code>; WebKit splits at all four, and at SHY and ZWSP (D50). The font cannot see across runs.",
      "Outside the model: the font computes a function of one run. A host-side split changes the input itself, so the promise (D51) is stated for the text the font is given; Strict trades completeness for refusing any expression whose left boundary is not inside the run."
    ],
    tiers: [
      "<p>Before, every plus sum built a very long row of 169 boxes, even for <code>1+1</code>. Now the font starts with a short row and only adds more boxes when a number is really long. So small sums are much less work.</p>",
      "<p>v2.1 gave every <code>+</code> and <code>−</code> sum all 169 rods. v3.0 starts with 29 and adds the other 140 only when a number has more than 20 digits before the point. A short sum now makes about a quarter of the glyphs, and the browser does about a fifth of the work.</p>",
      "<p>Tiered rods (D56): PAD writes only the short tier. If a number is longer than 20 digits, its top rod leaves a flag, <code>ovf1</code>, and three extra steps finish the long frame. Short sums never pay for the long one. The table compares the two fonts on the same lines.</p>",
      "<p>Short tier R1 = 29 rods; FETCH_1 to FETCH_4 read it and hide each operand as its own family <code>hd{t}*</code>. A top rod that reads a digit writes <code>ovf1</code>; EXPAND (Type 2) replaces it with <code>topL</code> and 140 <code>vL</code>, UNHIDE (Type 1) restores the operands, and FETCH_1L to FETCH_4L read the long columns. The width limit is unchanged: 160 integer digits.</p>",
      "<p>The tiers add states only before NORMALIZE, all empty or look-alike, and change nothing in the sealing path, so the D51 promise holds (research/v3-tiers-v2.md §3). On HarfBuzz 14.2.1 a line of fifty <code>1+1=</code> drops from 25.9% to 5.4% of the op budget (§6.4). Growth of <code>+ −</code>: 48.25× → {{ADDSUB_GROWTH}}×.</p>"
    ],
    tiersCaption: [
      "Real counts from the real fonts: the old one and the new one.",
      "Glyphs and work measured on both fonts for the same lines.",
      "Measured by <code>build/part_tiers.py</code>: the v2.1 font is taken from the git tag, v3.0 is the shipped font. Ops: the budget-override HarfBuzz 15.2.0 with no limit (deterministic). Times (µs): median of 400 interleaved uharfbuzz shapings on the machine that built this page. ÷4.6 means 4.6 times fewer ops.",
      "Ops are what HarfBuzz charges against <code>max_ops</code>, so they also measure the headroom left before an abort. ÷n: n times fewer ops. Time depends on the machine; the ratio is what carries over (research/v3-tiers-v2.md §6.3 measured 4.4× for <code>1+1=</code>).",
      "The 160-digit line gains little: it needs the long frame anyway, and EXPAND, UNHIDE and the long reads add their own passes."
    ],
    longDivision: [
      "<p>This is what the font does inside, step by step. Each line is one step: bring down a digit, see how many times 37 goes in, keep what is left over.</p>",
      "<p>Each row is one phase of the long division the font does. The phases for the whole-number part come first, then 8 decimal phases that bring down a 0. Red rows are the repeating digits; a bold red row is the last digit before <code>…</code>.</p>",
      "<p>The table is read back from the real glyphs after shaping: each block of the grid holds its brought-down digit, its quotient digit (the rods read it), its remainder and, for decimal phases, the status that decides how the digit is shown. When a remainder repeats, the digits repeat from there.</p>",
      "<p>Trial heads: the partial quotient q after rows 1, 2, 3 (and 4) with the row's sign (− negative). Non-restoring: start at 8, then ±4, ±2, ±1 by the sign of the previous row; a correction row fixes the last step. kdS: which earlier remainder this one equals (n none, z zero); kdD: the first event (pre, evZ, ev{p}, post).</p>",
      "<p>Remainders are the final row's cells (K = 2 digits, ten's complement over K + 2); the decision cell turns the first equality into the period, and KDIV_STATUS writes H, P, B or C into each fraction holder. Every value here is decoded from glyph names (<code>build/grid_extra.py</code>).</p>"
    ],
    longDivisionCaption: [
      "Real numbers taken from inside the font.",
      "Decoded from the real shaped line; the \"number\" column is the remainder before times 10 plus the digit brought down.",
      "Rows: int = whole-number phases from the most significant digit, frac = decimal phases 1 to 8; down = the digit brought down, divides = the remainder before times 10 plus it, rem. = the new remainder. \"shown as\": hidden (after the end), shown, barred, or cut.",
      "int = whole-number phase, frac = fraction phase, rem. = remainder. Quotient digits of whole-number phases come from the quotient rods after KDIV_QREAD; fraction digits from the holders after KDIV_STATUS.",
      "Grid layout: [fraction phase 8] … [phase 1] [slot 1] … [slot |A|], each block [row 5: c₃ … c₀] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1] dividend (<code>src/div_grid.py</code>)."
    ],
    qmark: [
      "<p>Sometimes the font can't finish a sum, for example when a number is much too long. Before, you just saw <code>=</code> with nothing after it, which looks the same as text that isn't a sum at all.</p><p>Now the font draws a little question mark next to the <code>=</code>: <code>=?</code> means \"this is a sum, but I have no answer\". When the answer shows, the question mark goes away.</p>",
      "<p>A sum the font recognises but cannot answer now shows <code>=?</code>: a squeezed <code>=</code> and a question mark in the space of one character. That happens when a number is over its limit (more than 160 digits for <code>+</code>), or when the browser stopped the work part way.</p><p>The question mark is only a drawing. Copy and paste, search and screen readers still get <code>=</code>.</p>",
      "<p>v3.0 (D57): from CONFIRM on, every recognised <code>=</code> state draws <code>=?</code> (drawing stacked:D). The last lookup, REVEAL_EQ, turns the <code>=</code> plain only when the glyph right after it is a visible result glyph, and REVEAL shows that glyph only after every other result glyph is visible. So a plain <code>=</code> stands only next to the full, correct result.</p><p>The live line below has a 161-digit number: one over the limit.</p>",
      "<p>The mark glyphs are CONFIRM's <code>=</code> states and the sealed <code>eqDone</code> (16 glyphs in the display map's <code>qmark_glyphs</code>); REVEAL_EQ is Type 8 with <code>IgnoreLigatures</code>: <code>rsub eqDone' @VISIBLE_FINAL by eqShown</code>. The mark costs 2 glyphs and 44 bytes of GSUB. TAG candidates stay plain, because CONFIRM rejects many of them (dates, <code>x1=</code>), so a cut in GLUE, TAG or CONFIRM leaves a bare <code>=</code>.</p><p>Known gaps: <code>×</code> and <code>÷</code> with A over 20 digits keep a bare <code>=</code> (TAG stops counting at 21 digits, so the left boundary is not checkable); on HarfBuzz ≥ 15.2 a cut between REVEAL and REVEAL_EQ can leave <code>=?</code> next to the full result.</p>",
      "<p>Claim: a plain <code>=</code> implies the full, correct result. A plain <code>=</code> needs <code>eqShown</code>, which needs a visible leftmost result glyph; REVEAL (D36) makes a sealed glyph visible only when its right neighbour is, starting from the END that SEAL writes after sealing the whole result; and SEAL can only run after every earlier pass (D33, D51). The proof (D59 re-run) now reads a <code>=?</code> as <code>=</code> plus a mark, and removing REVEAL_EQ from the model refutes all 27 shapes at n = 3.</p><p>The mark is visual only: a reader who cannot see the glyphs gets no signal. That is the honest limit of a font, which cannot add text.</p>"
    ],
    qmarkCaption: [
      "The question marks above are drawn by the font, right now.",
      "The four lines are live text in the real font. The bar shows what every = looked like when the computer was stopped on purpose, thousands of times.",
      "The bar counts every <code>=</code> of every forced-abort shaping, from <code>tests/reports/abort-engines.json</code> (24 sweeps, HarfBuzz 2.6.4 to 15.2.0, both fonts, with and without ss02).",
      "States per <code>=</code> as <code>test_abort_safety.qmark_states</code> defines them. A bare <code>=</code> with no result is a gap, not a failure; a plain <code>=</code> next to blocks or a <code>=?</code> on non-expression text would fail the test.",
      "Sources: <code>research/v3-qmark-v2.md</code> §3 and §14, D57 (draft) in <code>docs/CHANGELOG.md</code>, <code>research/v3-proof.md</code> §13."
    ]
  };

  /* One line per lookup and level for the step-through. */
  const STEP = {
    GLUE: [
      "Helpers hold hands with their neighbours, so they always work as one team.",
      "Nothing visible changes. This rule matches every pair of neighbours and leaves them as they are, which makes the browser redo the whole sum while you type.",
      "A no-op match on every adjacent pair. It marks the glyphs unsafe-to-break, so Chrome re-shapes the whole expression on every keystroke (D26).",
      "Type 6, {rules}: identity match on adjacent expression glyphs, spaces included. Without it, a control font fails 32 live-typing cases.",
      "Its only effect is HarfBuzz's unsafe-to-break flag over the span; Chrome's reusing shaper otherwise re-shapes only an edited tail. Matching spaces also makes Firefox shape across them."
    ],
    TAG: [
      "Starting from the end, helpers find the = and put on name tags: \"I'm in the last number\", \"I'm in the first number\".",
      "Reading right to left, the font finds the pattern A + B = and tags each digit with the number it belongs to. It also checks that no answer is already written after the =.",
      "Right to left: tags operands t = 1..4 from the right (xT2_1 is a digit of operand 2), the operators and the =; leaves = alone if a written answer follows it.",
      "Type 8, {rules}: tags operands, operators and =; guards = followed by a visible glyph, sign, point, = or spaces and a digit that does not start an expression; carries the space-run mark spG leftwards (D40) and marks a space run right before a tagged sign as spS (D54). v3.0: the = after a two-digit divisor becomes kdEqT, the divisor digits kdT{v}_{p}.",
      "Right-sequential: each tag may depend on the whole suffix (the right guard and the chain position are regular properties of it). Numbering from the right keeps FETCH's distance R + t + 2 independent of earlier operands."
    ],
    CONFIRM: [
      "Now going the other way, helpers check that the start of the sum looks right. If it doesn't, they take their tags off.",
      "Left to right, the font checks what comes before the first number. Bad starts, like a date with two dashes, lose their tags and stay plain text. A sum that passes gets an = with a small question mark, =?, until its answer is shown.",
      "Checks the left boundary (loose in Regular, strict in Strict), reverts malformed chains and numbers, records the operator, and renames tags to confirmed ones (cd…). From here a recognised = is drawn =?, until its answer shows.",
      "Type 6, {rules}, forward: left boundary, revert of malformed chains (two ASCII hyphens, D52), operator and term sign (P plus, N minus, H hyphen), × row kinds; resolves spS to a plain space or to spD, so a signed chain starts only after a licensed space (D54); carries spD rightwards. v3.0: a two-digit ÷ confirms kdOp, kdF / kdV and kdEq, and every recognised = (eqC, eqX, eqD…, kdEq) is drawn =? from here on.",
      "The forward pass after TAG's backward pass gives the two-sided decision; rejection reverts to the typed glyphs, so a rejected expression is glyph-for-glyph plain text."
    ],
    PAD_OPERANDS: [
      "Each number gets invisible zeros after it, so all the numbers line up at the dot.",
      "For + and −, each number gets an invisible decimal point and invisible zeros up to 8 places after it, so the columns of every number line up.",
      "Pads every operand's fraction to F = 8 glyphs (vpt, pad), so the decimal points align.",
      "Type 6 calling Type 2, {rules}: per operand a virtual point vpt_t if none, then pad_t up to 8 fraction glyphs.",
      "Insertion needs Type 2 called from a forward context; aligned fractions let all R = W + F + 1 rods share one fixed-distance read per operand."
    ],
    PAD: [
      "After the =, a short row of empty answer boxes appears. You can't see them.",
      "After the =, the font inserts a row of empty, invisible rods, like the rods of an abacus, ready to hold the answer. For + and − it starts with a short row: 20 rods for whole digits and 8 for decimals.",
      "+ −: a sign slot, a top rod and the short frame of 29 rods (20 integer digits, the point, 8 fraction digits); EXPAND adds 140 more only for longer numbers. × builds a grid; ÷ by one digit pads A to 20 digits; ÷ by two digits gets 20 slots, the quotient, point, fraction and marker rods.",
      "Type 2, {rules}: = → eqC sgnSlot stopC slotC × 29 for + − (v3.0 tiers, D56); for × A padded to 20, rows of 21 cells per B digit, eqX, topX and 40 rodX; for a two-digit ÷, kdEq followed by 20 quotient rods, kdptrod, 8 kdfrod and kdmkrod.",
      "The main length change for + −: 1+1= now reaches 53 glyphs (13.25×; v2.1's single 169-rod frame gave 193, 48.25×), far under CoreText's ≈128× cap after which every later lookup is skipped (D29)."
    ],
    COPY_A: [
      "This step is only for sharing (÷): helpers copy the first number into the answer boxes.",
      "Only used for division: each answer slot copies its digit of the first number.",
      "÷ only: every result slot reads its digit of A from a fixed distance back.",
      "Type 6, {rules}, ÷ only: slot k reads a_k at a fixed backtrack distance, possible because A was padded to 20 digits.",
      "÷ keeps v1's padded fixed frame (D19): padding makes the offset constant, a direct case of Lemma 5."
    ],
    FETCH: [
      "Each answer box reaches back and grabs its digit from number {t}, and adds it to what it already has.",
      "Each rod looks back a fixed number of steps, finds its digit of number {t} (counting from the right), and adds it to its running total. A number that has been read is hidden from the next pass.",
      "Rod k reads operand {t}'s digit at the fixed distance R + {t} + 2 and adds it to a signed column sum (rvp…). That operand then becomes 'ligature' glyphs (dH…) that the next pass skips.",
      "Type 8 with IgnoreLigatures, {rules}. Consumed operands (dH*, ptH, padH) are GDEF ligatures and vanish from the view, so operand {t} sits at R + {t} + 2. With no operand {t}, rods only flip from live (L) to exhausted (X).",
      "Lemma 5 in the filtered view: one right-to-left pass fills every column with a context of about R + {t} + 2 glyphs. Ligatures, not marks, because marks lose their advance. Packed 1+1= now costs 25.8% of HarfBuzz 15's op budget."
    ],
    NORMALIZE: [
      "Any box with 10 or more keeps the ones and passes a \"carry 1\" note to the box on its left.",
      "Right to left, each rod turns its total into one digit and a carry for the rod on its left, just like carrying in column addition.",
      "Right to left: column sums become a signed digit and a carry (ne0_p1 is digit 0, carry +1). Rods no operand reached become the blank bq.",
      "Type 8, {rules}: truncated division of the sum plus the carry read from the already-rewritten right neighbour; unreached rods → bq (a GDEF ligature that SEAL skips).",
      "One right-sequential pass suffices because the carry monoid is aperiodic (one flip-flop, Krohn–Rhodes); the D53 column model bounds the reachable carries."
    ],
    MUL_FILL_A0: [
      "Only for times: each box in the first row grabs a digit of the first number.",
      "Multiplication only: each cell of the first grid row copies one digit of the first number.",
      "× only: row 0 (next to =) reads each digit of A at a fixed distance in a filtered view.",
      "Type 8, IgnoreLigatures IgnoreMarks, {rules}: row heads are ligatures, other rows' cells marks, so a_k′ is at view distance N + 2 for every cell.",
      "The FETCH trick with the GDEF mark class as well; marks lose advance, which is harmless because grid glyphs are zero-width anyway."
    ],
    MUL_FILL_A: [
      "Only for times: each next row copies the digits from the row beside it.",
      "Multiplication only: every other row copies the first number from the row to its right.",
      "× only: each row copies A from the row to its right, which is already filled because Type 8 runs right to left.",
      "Type 8, {rules}, no flags: reads at distance N + 2 from the already-filled row.",
      "Right-to-left order makes the right-hand row the earlier one: a raster scan mirrored for Type 8."
    ],
    MUL_CSA: [
      "Only for times: every box multiplies its two digits, adds what the row before gave it and the note its right neighbour passed over. No box holds more than 99.",
      "Multiplication only: each cell multiplies its digit of A by its row's digit, adds a digit from the previous row and the carry from its right neighbour in the same row, and keeps a digit and a carry.",
      "× only, row ripple: a×b + the previous row's digit (column below) + the carry of the cell to its right in the same row, at most 99, stored as (digit, carry out).",
      "Type 8, {rules}: s = digit(j−1, k′+1) + a·b + carry(j, k′−1) ≤ 99, the carry read first at distance 1 and the digit at N + 1.",
      "Raster-scan lemma; invariant carry ≤ b gives s ≤ 10b + 9; the carry is the first glyph tested, so a wrong rule fails after one test (D65). Cost O(q·N²) ops on HarfBuzz ≥ 12, about 3× faster than the v3.3 carry-save grid on 20 × 20."
    ],
    MUL_READ: [
      "Only for times: the answer boxes read the finished digits from the table.",
      "Multiplication only: 40 answer rods each read one column of the grid.",
      "× only: rod c reads column c at the fixed distance 2N + 2 = 42. The top rod reads a cell only when B is too long: no result.",
      "Type 8, IgnoreLigatures IgnoreMarks, {rules}: in the view, column c is c + 1 glyphs left of = and rod c is 2N + 1 − c right of it.",
      "A 42-glyph backtrack in a filtered view: one of the constructs not yet checked on DirectWrite."
    ],
    LOCAL: [
      "Helpers decide: is the answer a plus number or a minus number?",
      "The font works out whether the answer is positive or negative: the first column from the left that isn't zero decides.",
      "+ −: the sign of the result and the overflow flag; ÷: the quotient digits and the remainder, left to right.",
      "Type 6, {rules}, forward: sign from the first non-zero column (sg…P / M), overflow flag ovfC (D53), ÷'s remainder transducer.",
      "The sign is a left-to-right property (most significant non-zero digit), hence a forward pass here and backward passes for carries."
    ],
    RIPPLE: [
      "Carry and borrow notes travel to the left until every box holds one plain digit.",
      "Right to left, carries and borrows move along until each rod holds one ordinary digit.",
      "Right to left: carry (+) and borrow (−) in one pass, giving the result's digits (rs… positive, rn… negative).",
      "Type 8, {rules}: magnitude with borrow; blanking empty rods here (no nested call) keeps nested calls per expression proportional to its digits (D38).",
      "D38: HarfBuzz 2.6.4 charges max(64·len, 1024) nested calls, and one nested call per rod blanked packed lines; Type {rules} make none."
    ],
    REMAINDER: [
      "For sharing only: write the point and the digits after it, all in one go. Digits that repeat for ever get a bar.",
      "Division only: adds the decimal point and the whole fraction at once (17÷5 = 3.4, 22÷7 = 3.1̅4̅2̅8̅5̅7̅). If nothing is left over, nothing is added.",
      "÷ only: from the divisor d and the last remainder r, writes the hidden point and the fraction digits. Repeating digits are separate barred glyphs (hBar…).",
      "Type 6 calling Type 2 (REM_INSERT), {rules}: q{d}_{r}_{v} → q{d}_{r}_{v} hDivPt{r} + fraction, in one multiple substitution (36 pairs (d, r) with r ≠ 0), so the fraction is written whole or not at all.",
      "A late insertion, with forward context plus Type 2. The fraction is a constant per (d, r). REM_INSERT grows the buffer, so an abort's reset loses its output and SEAL never runs (D55)."
    ],
    ZEROS: [
      "Zeros at the front go away, and a minus sign is put in front if the answer is below zero.",
      "Leading zeros are blanked and a negative answer gets its minus sign. Each digit becomes its final, still invisible, version.",
      "Blanks leading zeros (and a point with no fraction), puts - before a negative result, turns each digit into a hidden final digit h0–h9. Overflow becomes dead.",
      "Type 6, {rules}: leading zeros → bq, hMinus on the blank before the first digit, h{v} finals, dead for overflow (never sealed).",
      "Everything is still zero-advance: an abort anywhere up to here shows nothing at all."
    ],
    SEAL: [
      "The = gets a \"done\" sticker. The answer helpers line up, and only the last one shows its face.",
      "The last left-to-right pass: the = is marked done, every answer digit is sealed, and only the very last digit becomes visible.",
      "Turns = into eqDone (still drawn =?), seals each hidden result glyph (hs…) and makes only the last one visible. Here REVEAL hasn't run yet, so the sealed digits show as pending blocks ▮.",
      "Type 6, IgnoreLigatures (steps over bq), {rules}, O(1) per glyph; only the LAST glyph becomes res…, after all before it were sealed. Blocks ▮: what HarfBuzz ≥ 15.2 draws if it stops right here.",
      "The commit point (D33): SEAL is the last forward lookup, so it can only have started if every earlier pass finished. This cut copy equals a 15.2+ abort at REVEAL's first op."
    ],
    REVEAL: [
      "Starting from the last digit, each helper sees its right neighbour showing and shows itself too. The whole answer appears.",
      "Right to left from the visible last digit, each sealed digit becomes visible because its right neighbour is. Now you see the answer.",
      "Type 8, right to left: a sealed glyph whose right neighbour is visible becomes visible. Since D51 it also re-hides the sealed glyphs of an expression whose SEAL was cut.",
      "Type 8, {rules}, O(1) per glyph (v1 was O(N²)). The D51 rule rsub @SEALED_DIGIT' @HIDDEN_FINAL → h* re-hides a cut SEAL on engines where Type 8 still runs after an abort.",
      "Type 8 reads processed output, so visibility propagates leftwards from the committed end. On ≥ 15.2 it can itself be cut: Claim 6.1."
    ],
    EXPAND: [
      "Only for very long numbers: if a number is too long for the short row of boxes, more boxes are added.",
      "If a number has more than 20 digits before the point, the short row of rods is too short. This step adds the 140 missing rods. For a short sum it does nothing.",
      "Tiers (v3.0): an ovf1 left by a short FETCH means an integer part over 20 digits. EXPAND replaces it with the long top rod and 140 more rods, so the frame becomes the full 169.",
      "Type 2, {rules}, top level: ovf1 → topL vL × 140. Afterwards rod k sits at = + R + 3 − k for every k, as in the single frame. No nested call, so HarfBuzz 2.x's nested-call budget is untouched.",
      "One expansion per expression, triggered by the first operand found long; all operands then share the long geometry. A cut inside EXPAND leaves ovf1, which no later read consumes and ZEROS kills: the expression shows nothing (research/v3-tiers-v2.md §3)."
    ],
    UNHIDE: [
      "The numbers that were already read are made readable again, just in case the long boxes need them.",
      "The short reads hid each number after reading it. This step makes them readable again, so the long rods can read them too. Nothing on screen changes.",
      "Tiers: the short reads hid operand t as its own hd{t}… glyphs; UNHIDE maps them back to the confirmed glyphs (cd…, cp…, pad…). Both look the same.",
      "Type 1, {rules}, no lookup flag (it must see the ligatures): hd{t}{s}_{v} → cd{t}{s}_{v}, hpt{t} → cp{t}P, hpad{t} → pad{t}, in every expression.",
      "Per-operand, signed hidden families exist only so this pass can undo them; FETCH_tL then sees exactly the geometry FETCH_t had in the single frame."
    ],
    FETCH_L: [
      "Only for very long numbers: the extra boxes grab their digits of number {t}.",
      "For a long number, the extra rods read their digits of number {t}. For a short sum there are no extra rods, so this step only hides the number again.",
      "Long tier: the long rods (columns 30 to 170) read operand {t} at the single frame's distance R + {t} + 2, then hide it again (dH…).",
      "Type 8, IgnoreLigatures, {rules}: the single frame's FETCH_{t} restricted to the long rod family (vL, nrXL, rvL…, topL); topL reading a digit is the real overflow ovfC. In a short frame it only re-hides operand {t}, O(1) per glyph.",
      "Columns above R1 = 29 are integer columns only, so no point or padding rules. Measured: 1+1= costs HarfBuzz 15.2 about a fifth of the ops it did in v2.1 (see the rods section)."
    ],
    KDIV_COPY: [
      "Only for sharing by a two-digit number: each slot copies one digit of the first number.",
      "Two-digit division: the font made 20 slots after the operator. Each slot copies one digit of the first number.",
      "Two-digit ÷ (v3.0, D58): slot t reads digit t of A at distance 2t; a slot past A's padding becomes kdnull, a mark.",
      "Type 8, {rules}: slot t → kdcp{v} (kdcpL{v} for slot 1, whose phase holds the final remainder), padding → kdnull (GDEF mark).",
      "Constant-distance reads again (Lemma 5): A was padded to N = 20 digits, so slot t's digit is exactly 2t glyphs away."
    ],
    KDIV_EXPAND: [
      "Each copied digit grows into a little block of boxes: one step of long division.",
      "Each copied digit becomes a block of cells, one step of the long division. The last digit also gets 8 more blocks for the digits after the point.",
      "Type 2: every copied slot becomes its phase block (5K + 15 = 25 glyphs: five rows of K + 2 cells, four row heads, the dividend); slot 1 also gets the 8 fraction phases (dividend 0) on its left.",
      "Type 2, {rules}. Layout: [fraction phase 8] … [phase 1] [slot 1] … [slot |A|], the most significant phase rightmost, so a right-to-left pass meets the phases in the order of long division.",
      "This is where a grid division grows. In v3.0, 1/10= became 298 glyphs, 59.6× its length. In v3.1 the worst growth is 63.2× (CoreText gives up near 128×; the target is 64×)."
    ],
    KDIV_FILL_B: [
      "Every box learns the number we share by.",
      "Every cell of every block learns its digit of the divisor.",
      "Type 8, IgnoreMarks: each cell reads its divisor digit, so the rows can subtract or add multiples of B.",
      "Type 8, IgnoreMarks, {rules}: kdvb{row} → kdvf{row}_{b}; the null slots are marks, so every read is a fixed view distance.",
      "B is padded to K = 2 digits (kdpad); a leading zero (100/07=) is a digit like any other."
    ],
    KDIV_CASCADE: [
      "The big step: every block tries taking away 8 lots, then 4, 2 and 1, and keeps track. This finds each answer digit.",
      "Every block does one step of long division at once: it tries subtracting 8 times the divisor, then adds or subtracts 4, 2 and 1 times it, depending on whether it went below zero. That finds the digit.",
      "Non-restoring long division in one pass: rows weigh 8B, ±4B, ±2B, ±B and a correction; each row head keeps the partial quotient and the sign. The remainder flows into the next phase.",
      "Type 8, {rules}: every cell computes x + op·w·b + carry (op: S subtract, A add, I idle; carry −8 … 8) and every head q and sign. Ten's complement over K + 2 digits: a top digit ≥ 5 means negative.",
      "Why non-restoring: a Type 8 row writes its sign cell last, so the next row can depend on the sign but a row cannot undo itself; ±w steps never need to. The transducer alternative needs about 10^(2K)/2 states (research/v3-div-v2.md)."
    ],
    KDIV_QREAD: [
      "The answer boxes after the = read the digits that were found.",
      "The quotient rods after the = read their digits from the blocks.",
      "Type 8: quotient rod p reads head 4 of slot p (kdqr…). The decimals come later.",
      "Type 8, IgnoreLigatures (marks: the null slot only), {rules}: kdqrod{p} → kdqr{v}.",
      "Leading zeros are blanked later by ZEROS, as for every result."
    ],
    KDIV_RREAD: [
      "Only when the leftover is shown: the leftover boxes read it.",
      "Only with ss02: the remainder rods read what is left over.",
      "ss02 layout only: remainder rod j reads slot 1's final-row cell j.",
      "Type 8, IgnoreLigatures (marks: null slot and cells), {rules}. Without ss02 there are no remainder rods, so it changes nothing.",
      "KDIV_FORM (under ss02, after CONFIRM) chose that layout before PAD: kdEq → kdEqR."
    ],
    KDIV_EQ0: [
      "Did the sharing come out even? If nothing is left over, the decimal stops here.",
      "Each decimal step checks: is the remainder zero? Then the decimal ends.",
      "From slot 1 on, each phase tests r_j = 0 (the expansion ends) with an equality chain over its K remainder cells.",
      "Type 8 with a mark filtering set that shows only the final rows' remainder cells, {rules}: the phase's summary cell kdS records z.",
      "Detecting the end and the repetend needs only equality tests between remainders: the decimal of r/B repeats exactly when a remainder repeats."
    ],
    KDIV_EQ: [
      "Is the leftover the same as {p} steps ago? Then the digits will repeat from there.",
      "Each decimal step checks: is the remainder the same as {p} steps back? Then the digits repeat with a period of {p}.",
      "Tests r_j = r_(j−{p}) for every fraction phase j, cell by cell (kdc{v}_{e}: e = 1 while equal so far).",
      "Type 8 with a mark filtering set, {rules}: a chain over the K remainder cells; the phase's c_K cell (kdS) records the earlier remainder it equals. At the first repeat only one period can match.",
      "Eight passes (p = 1 … 8) compare every pair within the 8 fraction phases; a period longer than 8, or an end after 8 digits, is not detected: the digits are then cut with …."
    ],
    KDIV_DECIDE: [
      "The font decides: does the decimal stop, repeat, or go on too long?",
      "The font finds the first decimal step where the division ended or started repeating.",
      "Each phase's decision cell records the first event: pre (none yet), evZ (ends here), ev{p} (repeats with period p), post (decided earlier).",
      "Type 8, {rules}: kdD{state} of each phase, from its own summary and the decision of the phase before it (already rewritten: Type 8 runs right to left).",
      "A right-to-left prefix scan over phases; the first event fixes the standard form (shortest pre-period, minimal repetend)."
    ],
    KDIV_STATUS: [
      "Each decimal digit gets a label: show it, show it with a bar, or don't show it.",
      "Each decimal digit is marked: shown, shown with a bar, hidden, or the last one before a cut.",
      "Head 4 of each fraction phase becomes its digit with a status: H hidden, P plain, B barred, C cut (… follows); slot 1 records whether the answer is a whole number.",
      "Type 8, {rules}: kdfd{v}{H|P|B|C}, kdpt{I|F}.",
      "Display option (c): the exact decimal with the repetend barred when it ends or repeats within 8 digits, otherwise 8 truncated digits and the marker."
    ],
    KDIV_FREAD: [
      "The answer boxes read the decimals. The three dots go in first.",
      "The rods after the = read the decimal point and the digits. The three dots (…) are written first.",
      "Right to left: the marker rod, the 8 fraction rods and the point rod become hidden final glyphs, the marker first.",
      "Type 8, IgnoreLigatures (marks: the null slot only), {rules}: kdmkrod → hCut or blank, kdfrod{k} → h{v} / hBar{v} or blank, kdptrod → hPoint or blank.",
      "Marker first is what keeps a cut honest: any abort that leaves truncated digits has already written …, and its sealed form draws three small squares, never a digit block."
    ],
    REVEAL_EQ: [
      "The = loses its question mark, but only when the whole answer is showing.",
      "Until now every recognised = was drawn as =?. Now the = next to a shown answer becomes a plain =. An = with no answer keeps its question mark.",
      "Type 8, right to left: a sealed = (eqDone) whose right neighbour is a visible result glyph becomes eqShown, a plain =.",
      "Type 8, IgnoreLigatures (skips the blank bq rods), {rules}: rsub eqDone' @VISIBLE_FINAL by eqShown. A plain = therefore needs the leftmost result glyph visible, which REVEAL allows only after the whole result is.",
      "Fail-closed for the mark too (D57): 0 plain = next to pending blocks and 0 =? on text that is not an expression in all 24 engine sweeps. On HarfBuzz ≥ 15.2 a cut between REVEAL and REVEAL_EQ can leave =? beside the full, correct result: harmless, and documented."
    ],
    CLOSURE: [
      "A spare rule that does nothing. It's there so the font still works if someone makes it smaller.",
      "Does nothing to the line. It stops font-shrinking tools from throwing away glyphs the font needs.",
      "Type 3 alternate: zero → [zero, every other glyph], and rlig picks alternate 0, a no-op. It makes hb-subset keep the deep pipeline glyphs.",
      "hb-subset's GSUB closure is depth-limited and otherwise drops about 400 deep glyphs, silently losing long results (D34).",
      "A closure witness: every glyph becomes reachable from zero, so a bounded closure keeps the whole state alphabet."
    ]
  };
