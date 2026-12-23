  /* Level texts: one entry per section, five strings per entry (Age 5, Age 10, High school, Undergrad, PhD). */
  const TEXT = {
    hero: [
      "The letters in this box are secretly little helpers. Type a sum like <code>129+871=</code> and they pass notes to each other along the line until the helpers after the <code>=</code> can show you the answer. Nobody else does the adding.",
      "GlyphCalc is a font: the file that tells a computer what each letter looks like. This font also has rules that swap letters for other letters. Type <code>129+871=</code> and those swaps add the numbers and draw <code>1000</code>, underlined, after the <code>=</code>.",
      "GlyphCalc is an OpenType font with a long list of find-and-replace rules inside it. When the browser lays out your text it runs those rules, and they add, subtract, multiply or divide what you typed and draw the answer, underlined, after the <code>=</code>.",
      "GlyphCalc is an OpenType font whose <code>GSUB</code> table is a program: 23 lookups under the always-on <code>rlig</code> feature rewrite the glyph stream while the shaper (HarfBuzz in Chrome and Firefox, CoreText in Safari) lays out the line. <code>129+871=</code> becomes 197 glyphs, and every one except the typed ones and the result is invisible and zero-width.",
      "A fixed cascade of 23 <code>rlig</code> lookups (GSUB Types 1, 2, 3, 6 and 8 inside Type 7 wrappers) evaluates <code>+ − × ÷</code> during shaping. A font is a composition of rational functions, so it computes one (thesis Theorem 2): widths are bounded (160 integer and 8 fraction digits for <code>+ −</code>, 20 digits for <code>×</code> and <code>÷</code>) and inside them every result is exact."
    ],
    shaping: [
      "<p>When you press a key, the computer has to find a picture for that letter. A font is a box of letter pictures.</p><p>Most fonts just hand over the picture. In this font the pictures can look at their neighbours and swap themselves for a different picture, like a helper putting on a name tag. Some helpers are invisible: they take up no space at all, so they can carry notes along the line without you seeing them.</p>",
      "<p>Your keyboard sends <b>characters</b>: <code>1</code>, <code>2</code>, <code>+</code>. The font turns each one into a <b>glyph</b>, the shape that gets drawn.</p><p>Fonts also carry <b>swap rules</b>. Ordinary fonts use them to join letters, like drawing <code>f</code> and <code>i</code> as one joined shape. GlyphCalc has 1,810 of these rules. Many of its glyphs are invisible, with no shape and no width, so the rules can leave notes for each other inside the line. Click through the stages to watch the first two rules rename the glyphs of <code>12+30=</code>.</p>",
      "<p><b>Shaping</b> is the step between text and pixels. The engine maps each character to a glyph through the font's <code>cmap</code> table, runs the <code>GSUB</code> substitution lookups, then positions the glyphs. Substitution is how Arabic letters join and how ligatures appear.</p><p>A lookup walks along the glyph row and replaces glyphs that match a pattern, including the glyphs around them. GlyphCalc Regular has 3,166 glyphs. Most are internal states with no outline and zero advance width, so they are invisible: the working of the sum is stored in which glyph sits where.</p>",
      "<p><code>cmap</code> maps code points to glyph IDs, then each <code>GSUB</code> lookup rewrites the whole buffer in order. The types that matter here: <b>1</b> single (1→1), <b>2</b> multiple (1→n, the only way to insert glyphs), <b>3</b> alternate, <b>6</b> chained context (backtrack, input, lookahead, nested lookups on the input) and <b>8</b> reverse chaining single (right to left, 1→1, and its lookahead sees glyphs this pass already rewrote). Lookup flags such as <code>IgnoreLigatures</code> hide GDEF classes from the matcher.</p><p>All 23 computing lookups sit under <code>rlig</code> only (D25). <code>rlig</code> is required, so <code>font-variant-ligatures</code> cannot turn it off, and registering them under <code>calt</code> as well made them run twice next to Arabic text (<code>=10001000</code>).</p>",
      "<p>Under the thesis model (Chapter 3), each lookup is a rational function: forward contextual lookups are realised by a bimachine (a right-to-left automaton supplies the regular lookahead), Type 8 by a right-sequential transducer with bounded left lookahead, Types 1 to 4 by morphisms or bounded greedy rewrites. With skipping flags a lookahead can reach an unbounded raw distance, so a pass is rational with regular lookahead and is not sequential in general.</p><p>Composition keeps rationality (Elgot and Mezei), so no fixed font adds numbers of every length: restricted to <code>10*+0=</code>, a correct adder's image <code>{10ⁿ+0=10ⁿ}</code> is not regular (Corollary 2a). Version 2.100 has 137 lookups (28 top-level), and inside the Type 7 wrappers: Type 1 ×79, Type 2 ×35, Type 6 ×8, Type 8 ×13, Type 4 ×1, Type 3 ×1.</p>"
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
      "<p>Pick a sum and step through the font's 23 rule lists in order. Each step is one pass along the whole line. Solid tiles are drawn on screen; dashed tiles are invisible glyphs that hold the working.</p>",
      "<p>This is the real glyph stream, step by step. It was captured by shaping each example with copies of the font cut off after 0, 1, 2 … 23 lookups (uharfbuzz, HarfBuzz 15). Runs of identical glyphs are collapsed, so <code>×169</code> means 169 copies.</p>",
      "<p>Captured by shaping with the shipped Regular font, its <code>rlig</code> list truncated to the first k lookups (uharfbuzz, HarfBuzz 15). Each tile is one glyph, or a run of identical ones; tooltips give the state the name encodes.</p>",
      "<p>Stage k is the exact output of the font restricted to its first k <code>rlig</code> lookups, the same truncation the abort tests use to attribute op costs to lookups (<code>c₀ ≤ … ≤ c₂₃</code>). Collapsed runs are a display choice only.</p>"
    ],
    pipelineMore: [
      "<p>The line grows to almost 200 helpers, and the answer only shows up at the very end.</p>",
      "<p>Watch the line grow to almost 200 glyphs after the <code>=</code>, and the answer appear only in the last two steps. Lookups that have nothing to do for your sum are crossed out in the strip.</p>",
      "<p>For <code>+</code> and <code>−</code> the font builds 169 rods after the <code>=</code>, reads each number into them, carries, and then shows the result. Everything stays invisible until SEAL and REVEAL, the last two working steps.</p>",
      "<p>For <code>+ −</code>: PAD inserts <code>sgnSlot</code>, <code>stop</code> and R = W + F + 1 = 169 rods (W = 160, F = 8). FETCH_t (Type 8, <code>IgnoreLigatures</code>) lets rod k read operand t's digit at the fixed distance R + t + 2; the operand read becomes GDEF ligatures (<code>dH*</code>), so the next pass's distance does not depend on its length.</p>",
      "<p>Only Type 2 changes length (PAD_OPERANDS, PAD, REMAINDER via Type 6 calling Type 2), so all right-to-left work is length-preserving Type 8. With a constant number of passes, Theorem 4 forces total context Σ C_ℓ to grow linearly in N (≥ 0.2076·N − O(L·log R) for G ≤ 65,535 glyphs); the frame pays it as fixed reads across up to 175 glyphs.</p>"
    ],
    pipelineCaption: [
      "This is real: we ran the real font and took a picture of the line after every step.",
      "Real data from the shipped font. The strip shows all 23 rule lists; the red one is the step you are on.",
      "The strip lists the 23 <code>rlig</code> lookups in the order they run. A crossed-out lookup changes nothing for this example (for <code>+</code>, the <code>×</code> lookups do nothing).",
      "Lookup types and rule counts: <code>README.md</code> table (Regular, <code>rule_counts_top_level</code>). Glyph meanings: <code>src/glyph_inventory.py</code> and <code>docs/versions/v2.md</code> §3.4.",
      "Types, flags and rule counts from <code>build/GlyphCalc-Regular.stats.json</code> as quoted in the README. Note that a truncated font is equivalent to an abort exactly at a lookup boundary on HarfBuzz ≥ 15.2: step 21 shows the pending blocks that engine would draw."
    ],
    rods: [
      "<p>An abacus has rods with beads. Each rod is one place: ones, tens, hundreds. GlyphCalc puts invisible rods after the <code>=</code>.</p><p>Each rod collects its digits. If a rod gets 10, it is too full: it keeps 0 and passes 1 to the rod on its left. Press play and watch the 1 hop all the way along: that's why 129 + 871 is 1000.</p>",
      "<p>After the <code>=</code> the font builds 169 invisible rods, one for every column the answer could have. First each rod adds up its column: 9 + 1 = 10 in the ones, 2 + 7 = 9 in the tens, 1 + 8 = 9 in the hundreds.</p><p>Then, from right to left, a 10 becomes 0 and gives 1 to its left neighbour, which turns that 9 into 10, and so on. The beads show each rod the way a soroban would: the top bead is worth 5, each bottom bead 1.</p>",
      "<p>Each rod is one column of the result. The FETCH passes write column sums: 8, 7, 1 after reading 871, then 9, 9, 10 after adding 129.</p><p>NORMALIZE runs right to left, so when a rod is rewritten its right neighbour already holds its carry: 10 → 0 carry 1; 9 + 1 → 0 carry 1; 9 + 1 → 0 carry 1; 0 + 1 → 1. The values on the rods are decoded from the real glyph names (<code>rvp10_L</code>, <code>ne0_p1</code>, <code>nep1_0</code>).</p>",
      "<p>Rods sit at fixed offsets from their operand digits (R + t + 2 in the ligature-filtered view), so the whole frame fills in one Type 8 pass per operand, whatever the lengths: the width costs no glyphs (D36).</p><p>NORMALIZE is Type 8, and a Type 8 rule's lookahead sees the right neighbour after this pass rewrote it, so the carry travels as part of that glyph's identity (<code>ne{digit}_{carry}</code>) and the whole chain resolves in one pass. The rods themselves never become visible: only SEAL and REVEAL draw digits.</p>",
      "<p>Lemma 5 (constant offsets) makes each rod's source a constant distance away in the view; the research 4-pass adder built on it is proven correct by induction from k = 1 leftwards and was verified to W = 32,000. The shipped frame uses the same reads with signed column sums, one fetch per term of a chain of up to 4.</p><p>The carry monoid {kill, propagate, generate} is aperiodic, so by Krohn–Rhodes one flip-flop suffices, which is why one right-sequential pass carries. NORMALIZE uses truncated division, and the D53 column model bounds the carries and proves which digit/carry pairs are unreachable.</p>"
    ],
    rodsCaption: [
      "These are the real rods for 129+871. The red bead colour means 'this is the answer you see'.",
      "Rod values come from the real glyph names in the shaped line. Dashed beads mean the rod is still invisible on screen.",
      "Five of the 160 integer rods of <code>129+871=</code>, decoded from the stream after each lookup. Beads: heaven bead 5, earth beads 1 each, as in the font's own <code>ss01</code> display.",
      "Stages: PAD (k=5), FETCH_1 (7), FETCH_2 (8), NORMALIZE (11), ZEROS (20), SEAL (21), REVEAL (22). The NORMALIZE animation shows the right-to-left order of a Type 8 pass; the data are its end state.",
      "Values decoded from glyph names at rod offsets +158 to +162 after <code>=</code>. Correctness of the research adder: PROVEN from Lemma 5 (thesis §3.7); the shipped chain passes: verified (exhaustive chains 10,431, coverage 13,611 / 13,611)."
    ],
    grid: [
      "<p>Times is harder, so the font builds a little table after the <code>=</code>. Each row belongs to one digit of the second number.</p><p>Every box does a small times sum and adds what the row before passed to it. No box ever holds more than 99. At the end the answer boxes read the table from the bottom up.</p>",
      "<p>For <code>512×512</code> the font builds one row of cells for each digit of the second number (2, 1 and 5). Each cell multiplies one digit of 512 by its row's digit and adds two numbers handed over by the row before, like long multiplication on paper, but every cell at once.</p><p>Then carries ripple along the top row, and 40 answer rods each read one column: <code>262144</code>.</p>",
      "<p>D43's soroban grid: one row of 21 cells per digit of B, each with its B digit built in. FILL: row 0 reads A's digits, other rows copy them. CARRY-SAVE: each cell stores a×b + the previous row's low digit in the same column + its high digit from the column below: at most 9 + 81 + 9 = 99, kept as two digits, so nothing carries along a row yet.</p><p>MUL_CARRY ripples the top row, then each result rod reads its column at the fixed distance 2N + 2 = 42.</p>",
      "<p>All five MUL_* lookups are Type 8 and make no nested calls. GDEF classes keep every read at a fixed view distance: row heads <code>bx*</code> are ligatures, blank upper cells and carry-save body cells are marks, and MUL_FILL_A0 and MUL_READ run with <code>IgnoreLigatures IgnoreMarks</code>.</p><p>N = 20 digits each way. Cost is O(q·N²) on HarfBuzz ≥ 12 (median 351 µs for <code>512*512=</code>, 4.4 ms for 20 × 20 digits on HarfBuzz 15); HarfBuzz ≤ 11 charges the grid nothing.</p>",
      "<p>Raster-scan lemma, mirrored for Type 8: cell (j, k′) depends on (j−1, k′+1) at distance N+1 and (j−1, k′) at N+2, both to its right and already rewritten, so one pass evaluates the whole grid. Invariant: high ≤ a, so carry-in ≤ 9 + a (D44, by induction); 1,350 MUL_CSA mappings are therefore unreachable, and a separate 200,000-product simulation found 0 violations.</p><p>The rejected D30 7-pass grid needed 174% of HarfBuzz 2.6.4's budget at N = 16. The shipped grid's peak is 42.2% of 14.2.1's (<code>9×</code> followed by 11 digits).</p>"
    ],
    gridCaption: [
      "Real boxes from the real font, laid out in rows so you can see the table.",
      "The cells are real glyphs from the shaped line, arranged in rows and columns so the table is easy to read. Only the right-hand columns are shown; the rest stay 0.",
      "Cells are real glyphs from the stream (uharfbuzz, HarfBuzz 15), placed by column: row j's cell k′ is column k′ + j. Small raised digit: the cell's high part. Higher columns are all zero and hidden.",
      "Decoded from <code>xb*</code> (blank, B digit baked in), <code>xf?_a_b</code>, <code>xs?_low_high</code>, <code>xc_digit_carry_high</code> and <code>xr*</code> rods; the linear stream order is: A padded to 20, operator, top row first, then lower rows, <code>eqX</code>, <code>topX</code>, 40 rods.",
      "Stream offsets: row heads are found by <code>bx[LMTU]d</code>, each followed by 21 cells (k′ = 20 … 0); rod c is the c-th glyph from the end. Source: <code>src/gsub_program.py</code> (<code>csa_outputs</code>, <code>emit_mul_carry</code>, <code>emit_mul_read</code>)."
    ],
    divide: [
      "<p>Sharing 17 sweets among 5 friends: each gets 3 and a bit more. The font writes the bit as a decimal, <code>3.4</code>. Sometimes the bits never stop, like 10 shared by 3. Then the font draws a little bar over the part that repeats: <code>3.3̅</code> means 3.333… for ever.</p><p>Tick the box and the font can show the leftover instead: <code>3r2</code> means 3 each and 2 left over.</p>",
      "<p>Division gives an exact decimal. If it stops, you see all of it: <code>7/8=0.875</code>. If some digits repeat for ever, the font draws a bar over the repeating group: <code>22/7=3.1̅4̅2̅8̅5̅7̅</code> means 3.142857142857… The font's own rules draw the answer, like everything else on this page.</p><p>The <code>ss02</code> switch shows the older form instead, the whole number and what is left over: <code>17/5=3r2</code>.</p>",
      "<p>Long division by a one-digit number d ends with a remainder r from 0 to d−1. The digits after the point depend only on d and r, not on the rest of the number: a remainder of 2 out of 5 always gives <code>.4</code>, and 1 out of 7 always gives <code>.1̅4̅2̅8̅5̅7̅</code>. There are only 36 such pairs with r ≠ 0. So the font keeps every fraction ready-made and writes the right one in a single step.</p><p>Each repeating digit is its own glyph with the bar built in; it is not a digit plus a separate mark. Division by zero still shows <code>E</code>.</p>",
      "<p>v2.1 (D55) leaves the quotient state machine unchanged. REMAINDER calls a Type 2 lookup, REM_INSERT. It rewrites <code>q{d}_{r}_{v}</code> as itself plus <code>hDivPt{r}</code> and the whole fraction, in one multiple substitution, so the fraction is written whole or not at all. Fraction digits are <code>h{v}</code> or barred <code>hBar{v}</code>; only 1 to 8 ever repeat. The visible <code>resBar{v}</code> combines the digit, the underline and a zero-advance <code>overbar</code> helper. The sealed bar and point glyphs join the pending family, now 30 glyphs, and draw the crossed block.</p><p><code>ss02</code> adds two lookups between ZEROS and SEAL. REMFORM_JOIN (Type 4) turns the hidden point and fraction into <code>hRemForm{r}</code>, and REMFORM_SPLIT (Type 2) turns that into <code>hRem h{r}</code>, so SEAL and REVEAL show <code>3r2</code>. They act on hidden glyphs because a ligature is not abort-atomic on HarfBuzz ≥ 12 (D55a): a cut ligature leaves the ligature glyph plus the leftover components.</p>",
      "<p>The decimal is in standard form: minimal repetend and shortest pre-period. For r/d, the pre-period is the larger exponent of 2 or 5 in the reduced denominator, and the period is the multiplicative order of 10 modulo its part coprime to 10. The Oracle computes this independently (gcd, the exponents of 2 and 5, ord₁₀). With one-digit divisors there are 36 (d, r) pairs, so the fraction is one of 36 constant strings appended after the integer part.</p><p>D55a: from HarfBuzz 12.0, <code>ligate_input</code> charges <code>max_ops</code> through <code>merge_clusters</code> and the glyph-flag code. An abort there sets <code>successful = false</code>, and <code>sync()</code> resets the pass while keeping the input array. The ligature glyph was already written over the first component, so it stays, and the removal of the other components is lost. The first <code>ss02</code> design joined visible glyphs after REVEAL and gave 72 WRONG on 15.2.0, for example <code>99999999999999999999÷7=14285714285714285714r11̅4̅2̅8̅5̅7̅</code>. The rule since then: no ligature, and no multi-glyph Type 4, may touch visible glyphs. Fail-closed: REM_INSERT grows the buffer, so a reset loses its output and SEAL never runs. A cut shows pending blocks, or blocks followed by the true last digits, never a prefix like <code>3.1</code>.</p>"
    ],
    divideCaption: [
      "Drawn by the font, right now. Tick the box to see the leftovers.",
      "Live text in the real font. The box switches on the font's <code>ss02</code> feature with CSS <code>font-feature-settings</code>; no script works out an answer.",
      "Live text in GlyphCalc Regular. Each caption describes the input; the digits after <code>=</code> come from the font.",
      "Step through <code>22/7=</code> in the pipeline above: after REMAINDER the hidden point and all six barred digits are there at once. Sources: D55 and D55a in <code>research/DECISION-LOG.md</code>, <code>docs/versions/v2.1.md</code>.",
      "Evidence from the v2.1 verification run (D55; orchestrator run on main, ALL GREEN): the div-decimal suite has 20,920 lines per font and the <code>ss02</code> remainder check covers 160,542 (Regular) and 160,558 (Strict) lines, with 0 failures; the engine sweeps include <code>ss02</code> on all six HarfBuzz versions, with 0 WRONG."
    ],
    abort: [
      "<p>Sometimes the computer runs out of time and stops the helpers halfway. A careless calculator might then show a wrong answer.</p><p>GlyphCalc's helpers keep the answer hidden until the very end. If they are stopped early, you see nothing, or red crossed-out boxes ▮ that are clearly not numbers. Move the slider to stop the helpers at different moments.</p>",
      "<p>Browsers give text layout a work budget. If a very long line uses it up, the layout engine stops in the middle. GlyphCalc keeps all its working invisible until the last two steps, so a stop shows the right answer, no answer, or underlined blocks crossed by a white X ▮ that can't be read as digits.</p><p>Move the slider to stop a real engine at different points.</p>",
      "<p>HarfBuzz counts operations (<code>max_ops</code>). The slider replays real shapings of the line with smaller and smaller budgets, on test builds of three HarfBuzz versions. What happens when the budget runs out changed between versions: up to 11.x only the extra work is refused, 12 to 15.1 stop left-to-right passes but finish right-to-left ones, and 15.2 and newer stop everything.</p><p>In every case the outcome is the right answer, nothing, or pending blocks. The tests count 0 wrong.</p>",
      "<p>Outcomes (D33, D37, D51): <b>correct</b>; <b>no result</b>; <b>partial</b> (several expressions, each showing exactly its result or none); <b>pending</b> (blocks, possibly followed by the true last digits); <b>WRONG</b>. Every computed glyph stays a zero-width state until SEAL, the last forward pass, which can only start after every earlier pass finished. SEAL makes only the last digit visible, and REVEAL (Type 8) uncovers right to left from it.</p><p>On 15.2+ REVEAL itself can be cut, so the sealed digits <code>hs0</code>–<code>hs9</code> (and <code>−</code>, point, <code>r</code>, <code>E</code>: 14 glyphs in v2.0) draw as an underlined block crossed by a white X ▮. Until D54 it was a solid block, and a solid block beside a point (<code>▮.5</code>) could pass for an unreadable digit; the cross makes it read as \"not shown\".</p><p>v2.1 adds the barred digits and the division point to that family (30 glyphs). Its <code>ss02</code> ligature runs on hidden glyphs before SEAL, because on HarfBuzz ≥ 12 a cut ligature leaves the ligature glyph plus the leftover components (D55a).</p>",
      "<p>Budgets (ch. 6): 2.6.4 <code>max(64·len, 1024)</code> charging only nested calls; 12 to 15.1 <code>max(4096·len, 65536)</code>, also charging successful context spans ≤ 255, with <code>apply_forward</code> stopping and <code>apply_backward</code> not; 15.2+ <code>max(65536·len, 524288)</code> plus <code>len/16</code> per pass and <code>skipped/32</code>, and <code>apply_backward</code>, the stage loop and nested-record loops all check <code>buffer->successful</code>.</p><p>Claim 6.1 (ARGUED): with one-glyph substitutions an abort can fall between any two, and a single Type 2 or Type 4 reveal would need a hidden form that distinguishes about 10<sup>L</sup> results, beyond 65,536 glyph IDs for L ≥ 5. So intermediate states must be non-numeric. The pre-D50 control font shows 6,198 WRONG on 15.2.0. The v2.1 fonts show 0 in 24 engine sweeps (185,723 budget-cut shapings, with and without <code>ss02</code>; v2.1 verification run, D55).</p><p>D55a: a Type 4 ligature is not abort-atomic on HarfBuzz ≥ 12. <code>ligate_input</code> charges <code>max_ops</code>, and a cut leaves the ligature glyph plus the leftover components. So no ligature may touch visible glyphs.</p>"
    ],
    abortCaption: [
      "This is real: the computer was really stopped at each of these moments and we wrote down what it showed.",
      "Real runs. Each slider step is a range of budgets that all gave the same picture.",
      "Real shapings with the repository's budget-override builds of HarfBuzz 15.2.0, 14.2.1 and 11.0.0 and the shipped Regular font. Every budget inside SEAL and REVEAL was tried; elsewhere up to 1,500 evenly spaced budgets.",
      "Each slider stop is a run of consecutive measured budgets with the same lookup and the same picture. HarfBuzz 11.0.0 charges only nested calls, so <code>129+871=</code> costs it 30 ops and the whole sweep is exhaustive.",
      "Lookup attribution: c_k = ops used with the first k <code>rlig</code> lookups; an abort at budget b lands in the first k with c_k > b (<code>tests/test_abort_engines.py</code>). Classification: <code>test_abort_safety.classify</code>."
    ],
    guards: [
      "<p>A good helper never guesses. If you already wrote <code>2+2= 5</code>, the helpers think \"someone wrote an answer here\" and stay quiet. If it looks like a date or a phone number, they stay quiet too.</p><p>On the left: what an older version drew by mistake. On the right: what the font does now, live.</p>",
      "<p>A calculator font must not add an answer where none is wanted. Dates like <code>2024-12-23=</code>, phone numbers, thousands written <code>1 000</code>, and answers you already wrote (<code>2+2= 5</code>) are left exactly as typed.</p><p>Testers attacked earlier versions with hundreds of tricky lines. On the left is what an older font drew; on the right, the font in this page drawing the same text live.</p>",
      "<p>The guards live in TAG and CONFIRM. A digit followed by spaces spoils the next number (thousands groups). Two ASCII hyphens in one chain mean a date or a phone number. An <code>=</code> followed by any visible glyph and a digit, or by a sign, point, dash or currency sign, is a written answer. Look-alikes (<code>·</code>, <code>√</code>, <code>𝟏</code>, Arabic-Indic digits, superscripts, <code>O</code> or <code>l</code>) are drawn in the same style but never compute.</p><p>A number with a sign in front, like <code>-3+5=</code>, needs a space or a word before it in Regular: <code>Balance -3+5=</code> gives 2, but <code>-3+5=</code> at the very start shows nothing (D54), because a cut-off run could otherwise start with a stray minus.</p>",
      "<p>RT1 (151 inputs), RT4 (185) and RT5 (110) live on as regression tests with the exact expected line for both fonts. Space runs of any length are guarded by two state glyphs, <code>spG</code> and <code>spD</code>, that carry the decision across the run in O(1) per glyph (D40).</p><p>Run splits are outside the font's view: a host that shapes <code>1</code> and <code>29+871=</code> separately makes Regular show 900, while Strict, which needs a <code>=</code> or space start in the same run, shows nothing (see Limits).</p><p>D54 (RT5) added more no-result cases. A signed first operand needs a space or <code>=</code> right before the sign, and a space only counts after a hard boundary: text start, <code>=</code>, a word of 2 or more letters, or <code>, ; : ?</code>. So in Regular <code>-3+5=</code> at the start of a run shows nothing and <code> -3+5=</code> gives 2. Also left alone: <code>7-9=(-2)</code> (written answer), <code>(2+3) -3+5=</code> (sign not licensed), <code>2 = 3+4=</code> (prose equality: digit, spaces, <code>=</code>) and look-alike separators such as <code>1，000+1=</code>. 285 covered glyphs (Greek, Cyrillic, <code>½</code>, <code>Ⅻ</code>, <code>∞</code>, curly quotes and others) are inert: drawn, never a digit, point or separator. The live list below draws them in this font.</p>",
      "<p>The accepted input language is regular and is specified by <code>testlib.Oracle</code> (<code>starts_expression</code> and the guard functions); font and oracle agree on 471,909 lines (Regular) and 471,954 (Strict) in the v2.1 verification run. The pre-D50 font fails 107 of the 185 RT4 lines in Regular and 73 in Strict.</p><p>D54 made the start of a signed chain context-dependent: a new TAG state <code>spS</code> marks a space run right before a tagged sign, and CONFIRM resolves it to a space or to <code>spD</code> (8-letter word look-back; Greek and Cyrillic count as letters). 285 inert covered glyphs and 11 look-alike points and separators join the written-answer guard; glyphs 2,812 → 3,109.</p><p>Documented residuals: <code>2+2=/=5</code> shows 4; an uncovered character (CJK, emoji) is still a hard boundary, so <code>字 -3+5=</code> computes; <code>(2+3) = 5+1=</code> computes (only \"digit, spaces, <code>=</code>\" is prose equality); WebKit splits runs at SHY, ZWSP and elements; CoreText takes <code>é</code> from a fallback font, which ends the run.</p>"
    ],
    guardsCaption: [
      "The right-hand column is drawn by the font right now, in your browser.",
      "Left column: real output of an older font, decoded by the test tools. Right column: live.",
      "\"Older font\": the pre-D50 font in <code>tests/fixtures/d50-control/</code> (RT4 cases) or the pre-rework v1 control in <code>tests/fixtures/v1-control/</code>, shaped with uharfbuzz. \"Live\": this page's font. <code>10−2−3=</code> with the real minus sign U+2212 computes; ASCII hyphens do not.",
      "Inputs from <code>tests/rt4_cases.py</code> and <code>tests/rt1_cases.py</code>; red-team reports in <code>research/RT4-A-misreads.md</code>. The hyphen guard is D52; the written-answer guard D42, D50 A3 and D54; look-alikes D50 A4 and A9; signed-chain licensing, inert covered glyphs and prose equality D54 (<code>tests/rt5_cases.py</code>).",
      "Old outputs are decoded with the control fonts' own display maps; a struck-through segment is a result the old font inserted. All listed lines are in the regression suites run on six HarfBuzz versions and CoreText."
    ],
    proof: [
      "<p>How do we know the font never gets it wrong? We tried it a lot. Hundreds of thousands of sums, on lots of different computers, and we checked every answer with a normal calculator.</p>",
      "<p>The font was checked against an ordinary calculator program on hundreds of thousands of lines: every pair of 1- and 2-digit numbers for every operator, long numbers, chains, tricky text. It was run on six versions of the HarfBuzz engine, on Apple's CoreText, and in Chrome, Firefox, WebKit and Safari.</p>",
      "<p>Each check compares what the font draws with an independent reference (the oracle in <code>testlib.py</code>). Some checks are exhaustive: every operand pair of 1 to 2 digits for all seven operator characters, and more. Another decoder reads only the glyph outlines, so a mistake in the font's own name table can't hide an error.</p>",
      "<p>Coverage is <i>reachable</i> coverage (D44): every one of the 16,776 defined mappings is either observed (13,663) or proven unreachable (3,113), and the test fails if a \"proven unreachable\" mapping is ever observed. Every abort test has a negative control: an older font that must fail, so the test is known to see the bug.</p>",
      "<p>Testing is not proof. The research adder is PROVEN from Lemma 5; the shipped font's correctness is exhaustive below small widths, sampled above, with reachable coverage of every mapping. Corollary 2c (decidable transducer equivalence) gives a formal route that has not been carried out.</p>"
    ],
    proofMore: [
      "<p>The answer was right every single time.</p>",
      "<p>Every test passed. Some tests use broken old versions on purpose, to make sure the tests really notice mistakes.</p>",
      "<p>Abort tests stop the engine on purpose thousands of times. On every engine: 0 wrong.</p>",
      "<p>Engines: HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0 (built from source), uharfbuzz 15.0, CoreText via a Swift harness, Chrome, Firefox, WebKit and Safari. CoreText's glyph streams are identical to HarfBuzz's on 3,154 of 3,154 lines.</p>",
      "<p>Provenance: the orchestrator ran the whole suite on main (da28fda), <code>tests/run_all.sh</code> including real Safari, and it was ALL GREEN. Invariants 318/318. The fonts tested are byte-identical to the v2.1 release build (Version 2.100, <code>SOURCE_DATE_EPOCH</code>). An earlier sub-agent run (D55, edfb505, without Safari) gave the same totals.</p>"
    ],
    limits: [
      "<p>GlyphCalc can't do everything. Very long lines can be too much work. Some programs cut your sum into pieces before the font sees it, and then a piece can look like a different sum. The Strict font would rather show nothing in that case.</p><p>Screen readers can't read the drawn answer: it's only a picture.</p>",
      "<p>The font only sees one piece of text, a \"run\", at a time. If a program splits <code>129+871=</code> into two runs, the font sees <code>29+871=</code> on its own, and the Regular font answers 900. Try the switch. The Strict font refuses unless the sum starts after a space or an <code>=</code>, so it shows nothing.</p><p>Copy and paste, search and screen readers only get what you typed. New in v2.1: exact decimal answers for division (<code>10/3=3.3̅</code>). Coming next: longer divisors, and a visible <code>=?</code> when there's no answer.</p>",
      "<p>Host rules (each found by a test): one font file, never sliced by <code>unicode-range</code>; one line per expression (<code>white-space: nowrap</code>, <code>word-break: keep-all</code>); one plain text node per expression, styled with colour, not size or weight; in a Chrome canvas set <code>textRendering = \"optimizeLegibility\"</code>; keep lines under 10,000 characters; isolate in right-to-left text; <code>font-display: block</code>. In Regular, start a signed chain after a space or a word (<code> -3+5=</code>, <code>Balance -3+5=</code>).</p><p>Not tested yet: DirectWrite (Windows apps, Office), Android, live screen readers. Size limits: <code>+ −</code> 160 digits before the point and 8 after, 2 to 4 operands; <code>×</code> 20 digits each; <code>÷</code> 20 digits by one digit.</p>",
      "<p>Engine limits: CoreText skips every later lookup once a line grows past about 128× its length (<code>1+1=</code> is 48.25×) and runs no GSUB on lines over 10,240 UTF-16 units; HarfBuzz 2.x caps output at <code>max(32·len, 8192)</code>, so 43 or more packed one-digit sums show nothing; Firefox shapes in pieces of 32,760 characters; HarfBuzz ≤ 2.7 reverses right-to-left runs, so Strict never computes in one.</p><p>A short sum now takes 238 µs (v1: 35 µs) because four FETCH passes scan the 169-rod frame; v3's tiered rods measured 14 µs for <code>12+30=</code> on the pre-chain build.</p>",
      "<p>Open: the DirectWrite behaviour of Type 8 lookups with <code>IgnoreLigatures IgnoreMarks</code> and 42-glyph backtracks, and of chain reads up to 175 glyphs away; transducer-equivalence verification (Corollary 2c) not carried out; Claim 6.1 is ARGUED, not PROVEN.</p><p>v3 division by K-digit divisors runs as one Type 8 non-restoring grid (rows 8B, ±4B, ±2B, ±B, correction), because a Type 8 row writes its sign cell last; the transducer alternative needs about 10<sup>2K</sup>/2 states, infeasible for K ≥ 2.</p>"
    ],
    splitCaption: [
      "Tick the box: the line is cut in two. Regular now draws the answer to a different, smaller sum. Strict draws nothing.",
      "With the box ticked, the digits after the cut are a little larger, which makes the browser shape them as a separate run. Regular then computes <code>29+871=</code> and draws 900; Strict shows nothing.",
      "Live: a size change splits the shaping run in Chrome and Firefox (WebKit also splits at every element). This is why the host rules ask for one plain text node per expression, and why untrusted text should use Strict.",
      "Chrome and Firefox compute across plain spans, a colour change and a link, but split at a size change and at <code>&lt;wbr&gt;</code>; WebKit splits at all four, and at SHY and ZWSP (D50). The font cannot see across runs.",
      "Outside the model: the font computes a function of one run. A host-side split changes the input itself, so the promise (D51) is stated for the text the font is given; Strict trades completeness for refusing any expression whose left boundary is not inside the run."
    ]
  };

  /* One line per lookup and level for the step-through. */
  const STEP = {
    GLUE: [
      "Helpers hold hands with their neighbours, so they always work as one team.",
      "Nothing visible changes. This rule matches every pair of neighbours and leaves them as they are, which makes the browser redo the whole sum while you type.",
      "A no-op match on every adjacent pair. It marks the glyphs unsafe-to-break, so Chrome re-shapes the whole expression on every keystroke (D26).",
      "Type 6, 1 rule: identity match on adjacent expression glyphs, spaces included. Without it, a control font fails 32 live-typing cases.",
      "Its only effect is HarfBuzz's unsafe-to-break flag over the span; Chrome's reusing shaper otherwise re-shapes only an edited tail. Matching spaces also makes Firefox shape across them."
    ],
    TAG: [
      "Starting from the end, helpers find the = and put on name tags: \"I'm in the last number\", \"I'm in the first number\".",
      "Reading right to left, the font finds the pattern A + B = and tags each digit with the number it belongs to. It also checks that no answer is already written after the =.",
      "Right to left: tags operands t = 1..4 from the right (xT2_1 is a digit of operand 2), the operators and the =; leaves = alone if a written answer follows it.",
      "Type 8, 84 rules: tags operands, operators and =; guards = followed by a visible glyph, sign, point, = or spaces and a digit that does not start an expression; carries the space-run mark spG leftwards (D40) and marks a space run right before a tagged sign as spS (D54).",
      "Right-sequential: each tag may depend on the whole suffix (the right guard and the chain position are regular properties of it). Numbering from the right keeps FETCH's distance R + t + 2 independent of earlier operands."
    ],
    CONFIRM: [
      "Now going the other way, helpers check that the start of the sum looks right. If it doesn't, they take their tags off.",
      "Left to right, the font checks what comes before the first number. Bad starts, like a date with two dashes, lose their tags and stay plain text.",
      "Checks the left boundary (loose in Regular, strict in Strict), reverts malformed chains and numbers, records the operator, and renames tags to confirmed ones (cd…).",
      "Type 6, 91 rules (Regular), forward: left boundary, revert of malformed chains (two ASCII hyphens, D52), operator and term sign (P plus, N minus, H hyphen), × row kinds; resolves spS to a plain space or to spD, so a signed chain starts only after a licensed space (D54); carries spD rightwards.",
      "The forward pass after TAG's backward pass gives the two-sided decision; rejection reverts to the typed glyphs, so a rejected expression is glyph-for-glyph plain text."
    ],
    PAD_OPERANDS: [
      "Each number gets invisible zeros after it, so all the numbers line up at the dot.",
      "For + and −, each number gets an invisible decimal point and invisible zeros up to 8 places after it, so the columns of every number line up.",
      "Pads every operand's fraction to F = 8 glyphs (vpt, pad), so the decimal points align.",
      "Type 6 calling Type 2, 36 rules: per operand a virtual point vpt_t if none, then pad_t up to 8 fraction glyphs.",
      "Insertion needs Type 2 called from a forward context; aligned fractions let all R = W + F + 1 rods share one fixed-distance read per operand."
    ],
    PAD: [
      "After the =, a long row of empty answer boxes appears. You can't see them.",
      "After the =, the font inserts a row of empty, invisible rods, like the rods of an abacus, ready to hold the answer.",
      "+ −: inserts a sign slot, a stop glyph and 169 rods (160 integer digits, the point, 8 fraction digits). × builds a grid; ÷ pads A to 20 digits and adds result slots.",
      "Type 2, 252 rules: = → eqC sgnSlot stopC slotC×169 for + −; for × A padded to 20, rows of 21 cells per B digit, eqX, topX and 40 rodX.",
      "The only big length change: 1+1= reaches 193 glyphs (48.25×), under CoreText's ≈128× cap after which every later lookup is skipped (D29)."
    ],
    COPY_A: [
      "This step is only for sharing (÷): helpers copy the first number into the answer boxes.",
      "Only used for division: each answer slot copies its digit of the first number.",
      "÷ only: every result slot reads its digit of A from a fixed distance back.",
      "Type 6, 10 rules, ÷ only: slot k reads a_k at a fixed backtrack distance, possible because A was padded to 20 digits.",
      "÷ keeps v1's padded fixed frame (D19): padding makes the offset constant, a direct case of Lemma 5."
    ],
    FETCH: [
      "Each answer box reaches back and grabs its digit from number {t}, and adds it to what it already has.",
      "Each rod looks back a fixed number of steps, finds its digit of number {t} (counting from the right), and adds it to its running total. A number that has been read is hidden from the next pass.",
      "Rod k reads operand {t}'s digit at the fixed distance R + {t} + 2 and adds it to a signed column sum (rvp…). That operand then becomes 'ligature' glyphs (dH…) that the next pass skips.",
      "Type 8 with IgnoreLigatures, 29 rules. Consumed operands (dH*, ptH, padH) are GDEF ligatures and vanish from the view, so operand {t} sits at R + {t} + 2. With no operand {t}, rods only flip from live (L) to exhausted (X).",
      "Lemma 5 in the filtered view: one right-to-left pass fills every column with a context of about R + {t} + 2 glyphs. Ligatures, not marks, because marks lose their advance. Packed 1+1= now costs 25.8% of HarfBuzz 15's op budget."
    ],
    NORMALIZE: [
      "Any box with 10 or more keeps the ones and passes a \"carry 1\" note to the box on its left.",
      "Right to left, each rod turns its total into one digit and a carry for the rod on its left, just like carrying in column addition.",
      "Right to left: column sums become a signed digit and a carry (ne0_p1 is digit 0, carry +1). Rods no operand reached become the blank bq.",
      "Type 8, 31 rules: truncated division of the sum plus the carry read from the already-rewritten right neighbour; unreached rods → bq (a GDEF ligature that SEAL skips).",
      "One right-sequential pass suffices because the carry monoid is aperiodic (one flip-flop, Krohn–Rhodes); the D53 column model bounds the reachable carries."
    ],
    MUL_FILL_A0: [
      "Only for times: each box in the first row grabs a digit of the first number.",
      "Multiplication only: each cell of the first grid row copies one digit of the first number.",
      "× only: row 0 (next to =) reads each digit of A at a fixed distance in a filtered view.",
      "Type 8, IgnoreLigatures IgnoreMarks, 10 rules: row heads are ligatures, other rows' cells marks, so a_k′ is at view distance N + 2 for every cell.",
      "The FETCH trick with the GDEF mark class as well; marks lose advance, which is harmless because grid glyphs are zero-width anyway."
    ],
    MUL_FILL_A: [
      "Only for times: each next row copies the digits from the row beside it.",
      "Multiplication only: every other row copies the first number from the row to its right.",
      "× only: each row copies A from the row to its right, which is already filled because Type 8 runs right to left.",
      "Type 8, 10 rules, no flags: reads at distance N + 2 from the already-filled row.",
      "Right-to-left order makes the right-hand row the earlier one: a raster scan mirrored for Type 8."
    ],
    MUL_CSA: [
      "Only for times: every box multiplies its two digits and adds what its neighbours passed over. No box holds more than 99.",
      "Multiplication only: each cell multiplies its digit of A by its row's digit and adds two numbers from the previous row, keeping the sum as two digits.",
      "× only, carry-save: a×b + the previous row's low digit (same column) + its high digit (column below), at most 99, stored as (low, high).",
      "Type 8, 101 rules: s = low(j−1, k′+1) + a·b + high(j−1, k′) ≤ 99, read at distances N + 1 and N + 2.",
      "Raster-scan lemma; invariant high ≤ a gives carry-in ≤ 9 + a, so 1,350 cell rules are unreachable (D44). Cost O(q·N²) ops on HarfBuzz ≥ 12."
    ],
    MUL_CARRY: [
      "Only for times: the top row passes carry notes along, right to left.",
      "Multiplication only: carries ripple along the top row, like carrying in long multiplication.",
      "× only: the top row's (low, high) pairs become final digits: low + the right cell's high + its carry.",
      "Type 8, 21 rules, over the top row, reading the already-carried right neighbour.",
      "The same one-flip-flop carry as NORMALIZE; lower rows' tails are already final digits."
    ],
    MUL_READ: [
      "Only for times: the answer boxes read the finished digits from the table.",
      "Multiplication only: 40 answer rods each read one column of the grid.",
      "× only: rod c reads column c at the fixed distance 2N + 2 = 42. The top rod reads a cell only when B is too long: no result.",
      "Type 8, IgnoreLigatures IgnoreMarks, 13 rules: in the view, column c is c + 1 glyphs left of = and rod c is 2N + 1 − c right of it.",
      "A 42-glyph backtrack in a filtered view: one of the constructs not yet checked on DirectWrite."
    ],
    LOCAL: [
      "Helpers decide: is the answer a plus number or a minus number?",
      "The font works out whether the answer is positive or negative: the first column from the left that isn't zero decides.",
      "+ −: the sign of the result and the overflow flag; ÷: the quotient digits and the remainder, left to right.",
      "Type 6, 60 rules, forward: sign from the first non-zero column (sg…P / M), overflow flag ovfC (D53), ÷'s remainder transducer.",
      "The sign is a left-to-right property (most significant non-zero digit), hence a forward pass here and backward passes for carries."
    ],
    RIPPLE: [
      "Carry and borrow notes travel to the left until every box holds one plain digit.",
      "Right to left, carries and borrows move along until each rod holds one ordinary digit.",
      "Right to left: carry (+) and borrow (−) in one pass, giving the result's digits (rs… positive, rn… negative).",
      "Type 8, 14 rules: magnitude with borrow; blanking empty rods here (no nested call) keeps nested calls per expression proportional to its digits (D38).",
      "D38: HarfBuzz 2.6.4 charges max(64·len, 1024) nested calls, and one nested call per rod blanked packed lines; Type 8 rules make none."
    ],
    REMAINDER: [
      "For sharing only: write the point and the digits after it, all in one go. Digits that repeat for ever get a bar.",
      "Division only: adds the decimal point and the whole fraction at once (17÷5 = 3.4, 22÷7 = 3.1̅4̅2̅8̅5̅7̅). If nothing is left over, nothing is added.",
      "÷ only: from the divisor d and the last remainder r, writes the hidden point and the fraction digits. Repeating digits are separate barred glyphs (hBar…).",
      "Type 6 calling Type 2 (REM_INSERT), 2 rules: q{d}_{r}_{v} → q{d}_{r}_{v} hDivPt{r} + fraction, in one multiple substitution (36 pairs (d, r) with r ≠ 0), so the fraction is written whole or not at all.",
      "A late insertion, with forward context plus Type 2. The fraction is a constant per (d, r). REM_INSERT grows the buffer, so an abort's reset loses its output and SEAL never runs (D55)."
    ],
    ZEROS: [
      "Zeros at the front go away, and a minus sign is put in front if the answer is below zero.",
      "Leading zeros are blanked and a negative answer gets its minus sign. Each digit becomes its final, still invisible, version.",
      "Blanks leading zeros (and a point with no fraction), puts - before a negative result, turns each digit into a hidden final digit h0–h9. Overflow becomes dead.",
      "Type 6, 14 rules: leading zeros → bq, hMinus on the blank before the first digit, h{v} finals, dead for overflow (never sealed).",
      "Everything is still zero-advance: an abort anywhere up to here shows nothing at all."
    ],
    SEAL: [
      "The = gets a \"done\" sticker. The answer helpers line up, and only the last one shows its face.",
      "The last left-to-right pass: the = is marked done, every answer digit is sealed, and only the very last digit becomes visible.",
      "Turns = into eqDone, seals each hidden result glyph (hs…) and makes only the last one visible. Here REVEAL hasn't run yet, so the sealed digits show as pending blocks ▮.",
      "Type 6, IgnoreLigatures (steps over bq), 3 rules, O(1) per glyph; only the LAST glyph becomes res…, after all before it were sealed. Blocks ▮: what HarfBuzz ≥ 15.2 draws if it stops right here.",
      "The commit point (D33): SEAL is the last forward lookup, so it can only have started if every earlier pass finished. This cut copy equals a 15.2+ abort at REVEAL's first op."
    ],
    REVEAL: [
      "Starting from the last digit, each helper sees its right neighbour showing and shows itself too. The whole answer appears.",
      "Right to left from the visible last digit, each sealed digit becomes visible because its right neighbour is. Now you see the answer.",
      "Type 8, right to left: a sealed glyph whose right neighbour is visible becomes visible. Since D51 it also re-hides the sealed glyphs of an expression whose SEAL was cut.",
      "Type 8, 2 rules, O(1) per glyph (v1 was O(N²)). The D51 rule rsub @SEALED_DIGIT' @HIDDEN_FINAL → h* re-hides a cut SEAL on engines where Type 8 still runs after an abort.",
      "Type 8 reads processed output, so visibility propagates leftwards from the committed end. On ≥ 15.2 it can itself be cut: Claim 6.1."
    ],
    CLOSURE: [
      "A spare rule that does nothing. It's there so the font still works if someone makes it smaller.",
      "Does nothing to the line. It stops font-shrinking tools from throwing away glyphs the font needs.",
      "Type 3 alternate: zero → [zero, every other glyph], and rlig picks alternate 0, a no-op. It makes hb-subset keep the deep pipeline glyphs.",
      "hb-subset's GSUB closure is depth-limited and otherwise drops about 400 deep glyphs, silently losing long results (D34).",
      "A closure witness: every glyph becomes reachable from zero, so a bounded closure keeps the whole state alphabet."
    ]
  };
