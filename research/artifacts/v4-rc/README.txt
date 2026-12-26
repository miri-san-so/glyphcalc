v4-rc combined build (v4-mul b374834 + v4-div d0f63b8 + v4-check feb752a; v4-layout 7369ebd), SOURCE_DATE_EPOCH=1798000000

Build (MEASURED): 9,552 glyph IDs, 170 layout fillers, 3 laps; residues F 3, F/S 8, M 7, M/P 14, D/C 24, D/S 4, D 4.
  428 lookups, 373 top-level (rlig 367; v3.4 48). Subtables Regular 1,385, Strict 1,386, LCD 1,385 (limit 2,048).
  GSUB 376,956 B (Strict 380,288). WOFF2 Regular 66,064 B, Strict 66,956 B, LCD 66,304 B. Build 99 s, peak RSS 859 MB.

Walk set (MEASURED, test_glyph_blocks --baseline-dir v3.4, glyph_blocks.txt): 17 / 17; prose walks exactly v3.4's
  lookups in every style, plain, ss01, ss02. Peak RSS 324 MB.

test_invariants (MEASURED, invariants.txt, run alone): 426 / 426 PASS, 317 s, peak RSS 2.12 GB.
  Sanitizer: GSUB dropped after 7 extra full aliased walks, 14.29% of the binding limit, all 3 styles (under 25%).
  SANITIZER 7 WALKS, DECISION PENDING: below the >= 8 walk convention; raised with the user by the lead.

time_ops against the v3.4 release fonts (MEASURED, two runs): 129+871= +2..+3%, 1.5+2= +3%, 2+3+4= +3..+4%,
  20-digit - +2%, 17/5= 0%, 1000/37= -26..-27%, 1000/123= -23..-24%, 7*5= -60%, hello world +40% (+0.65 us),
  a x 400 +8% (+2.2 us), fox x 10 +2%, Total line +1%. Absolute overhead at most +2.2 us on every non-x line (gate 3 us).
  Against v4-merge80 (time_ops-merge80.txt): the same within 1 to 2%.

Layout share (MEASURED, tp.py / tp_calc.py, 60 interleaved rounds; control = v4-merge80 plus 319 always-skipped copies
  of one lookup, so rlig has 367 entries like the RC):
  hello world +11% (+0.23 us), a x 400 +3.2% (+0.9 us), fox +1.2%, 129+871= +1.9%, 20-digit - +1.4%, 2+3+4= +1.9%,
  1.5+2= +1.8%, 17/5= -3.8%.
  KNOWN AND ACCEPTED (lead): a x 400 +3.2% and hello world +0.23 us over the control. a x 400 has 0 subtable false
  passes (emulated), so it is not a residue effect; the dummies probably under-state the real lookups' skip cost
  (INFERRED).

Subtable false passes (emulated, false_pass.py / fp_detail.py; v3.4 / natural-order combined / RC):
  129+871= 59 / 15,512 / 201; 1.5+2= 59 / 14,394 / 185; 2+3+4= 60 / 17,200 / 416; 20-digit - 49 / 21,952 / 264;
  7*5= 42 / 16,145 / 1,014 (mZ in MUL_XB_*, as v4-mul alone); 17/5= 45 / 6,680 / 73; hello world 0 / 4,235 / 0;
  a x 400 0 / 154,000 / 0. Largest remaining: hpad2 and padH (36 each, SEAL, UNHIDE, FETCH_3/4/4L). No further
  split (lead's decision).

Merge notes: layout_lane_modules has both lanes (mul_register, then the division module on the serial path);
  measure_sanitizer_budget.find_drop_point keeps v4-div's bound (one version, threshold unchanged); DECISION-LOG D67
  then D68. There was no D/S stub to drop on v4-rc.
