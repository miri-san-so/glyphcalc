# v4 long-division judgement calls: orchestrator decisions (2026-12-25)

Rule: extend v3.4's own behaviour; never show a mark or digit that isn't true.

- J1 remainder 0 with a 4-20 digit divisor: integer only, no fraction (as v3.4 whole quotients).
- J2 decimal that ends within 8 fraction digits: show it exactly, no cut marker (stop at remainder 0).
  `1/100000000=0.00000001` has no marker. A decimal that doesn't end within 8 digits: 8 truncated digits + cut marker,
  no repetend bars for 4-20 digit divisors even if the period is short (bars stay for 1-3 digit divisors only).
- J3 all-zero divisor of any typed length up to 20: `E` (as x/0, /000).
- J4 more than 20 typed divisor digits (leading zeros included): nothing (typed length counts, as v3.4).
  A 4-20 typed-digit divisor with leading zeros computes by value (`/0001` now divides by 1).
- J5 truncated digits all zero: show `0.00000000…` (true, and marked).
- J7 `=?` behaviour: unchanged from v3.4.
