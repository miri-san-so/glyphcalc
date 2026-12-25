# v3.4 multiplication checker report

Baseline: git tag v3.3. MEASURED = run on this machine; ESTIMATE = argued.

## Self-test (v3.3 against itself)

### Visible signature and product check (MEASURED, 96.9 s, exhaustive step 25, random lines 5000)

| group | style | features | lines | signature differences | wrong products | oracle not-correct (cand) | oracle not-correct (base) |
|---|---|---|---|---|---|---|---|
| exhaustive * | Regular | plain | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive * | Regular | ss02 | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive * | Strict | plain | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive * | Strict | ss02 | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive × | Regular | plain | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive × | Regular | ss02 | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive × | Strict | plain | 40000 | 0 | 0/40000 | 0 | 0 |
| exhaustive × | Strict | ss02 | 40000 | 0 | 0/40000 | 0 | 0 |
| random | LCD | plain | 5000 | 0 | - | 0 | 0 |
| random | LCD | ss01 | 5000 | 0 | - | 0 | 0 |
| random | LCD | ss02 | 5000 | 0 | - | 0 | 0 |
| random | Regular | plain | 5000 | 0 | - | 0 | 0 |
| random | Regular | ss01 | 5000 | 0 | - | 0 | 0 |
| random | Regular | ss02 | 5000 | 0 | - | 0 | 0 |
| random | Strict | plain | 5000 | 0 | - | 0 | 0 |
| random | Strict | ss01 | 5000 | 0 | - | 0 | 0 |
| random | Strict | ss02 | 5000 | 0 | - | 0 | 0 |
| special | LCD | plain | 135 | 0 | - | 0 | 0 |
| special | LCD | ss01 | 135 | 0 | - | 0 | 0 |
| special | LCD | ss02 | 135 | 0 | - | 0 | 0 |
| special | Regular | plain | 135 | 0 | - | 0 | 0 |
| special | Regular | ss01 | 135 | 0 | - | 0 | 0 |
| special | Regular | ss02 | 135 | 0 | - | 0 | 0 |
| special | Strict | plain | 236 | 0 | - | 0 | 0 |
| special | Strict | ss01 | 236 | 0 | - | 0 | 0 |
| special | Strict | ss02 | 236 | 0 | - | 0 | 0 |

Differences: 0. Wrong products: 0.


Special groups (lines shaped over all styles and feature sets): {'overflow': 480, 'malformed': 552, 'packed': 243, 'prose': 243}


### Negative controls (MEASURED)

| control | shapings | signature differences | oracle outcomes |
|---|---|---|---|
| outline-swap | 12000 | 8760 | {'candidate/correct': 12000, 'baseline/correct': 12000} |
| display-swap | 12000 | 0 | {'candidate/correct': 3240, 'baseline/correct': 12000, 'candidate/WRONG': 8760} |
| v3.2-division | 12000 | 0 | {'candidate/correct': 12000, 'baseline/correct': 12000} |
| v3.2-mul | 6000 | 0 | {'candidate/correct': 6000, 'baseline/correct': 6000} |

Verdict: {"outline-swap caught by signature": true, "display-swap caught by Oracle": true, "display-swap signature equal (as expected)": true}

### Forced-cut sweep (MEASURED)

| version | style | features | cand shapings | WRONG | MISLEADING | FALSE_MARK | correct | no_result | partial | pending | problems | base shapings | base WRONG | base MISLEADING | base FALSE_MARK | base correct | base no_result | base partial | base pending | base problems |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11.0.0 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 11.0.0 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 11.0.0 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 11.0.0 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 14.2.1 | Regular | plain | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 |
| 14.2.1 | Regular | ss02 | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 |
| 14.2.1 | Strict | plain | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 |
| 14.2.1 | Strict | ss02 | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 |
| 15.2.0 | Regular | plain | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 |
| 15.2.0 | Regular | ss02 | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 |
| 15.2.0 | Strict | plain | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 |
| 15.2.0 | Strict | ss02 | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 |
| 2.6.4 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 2.6.4 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 2.6.4 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 2.6.4 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 3.4.0 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 3.4.0 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 3.4.0 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 3.4.0 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |

Candidate totals: WRONG 0, MISLEADING 0, FALSE_MARK 0. Skipped versions: []


### Worst op share of multiplication lines (MEASURED; share = ops / engine max_ops)

| font | engine | style | worst share | ops | worst line | share at 999x99999999999= |
|---|---|---|---|---|---|---|
| baseline | 14.2.1 | Regular | 36.97% | 24230 | 999×99999999999= | 36.97 |
| baseline | 14.2.1 | Strict | 36.97% | 24226 | =99×99999999999= | 34.81 |
| baseline | 2.6.4 | Regular | 8.50% | 87 | 9×9999999999999= | 8.5 |
| baseline | 2.6.4 | Strict | 8.30% | 85 | =9×999999999999= | 8.09 |
| candidate | 14.2.1 | Regular | 36.97% | 24230 | 999×99999999999= | 36.97 |
| candidate | 14.2.1 | Strict | 36.97% | 24226 | =99×99999999999= | 34.81 |
| candidate | 2.6.4 | Regular | 8.50% | 87 | 9×9999999999999= | 8.5 |
| candidate | 2.6.4 | Strict | 8.30% | 85 | =9×999999999999= | 8.09 |

### Speed (MEASURED, median of 301 interleaved runs, uharfbuzz, Regular; machine shared with other agents; fonts interleaved run by run)

| line | baseline us | candidate us | change |
|---|---|---|---|
| 7×5= | 321.2 | 320.9 | -0.1% |
| 7391×5026= | 473.6 | 473.7 | +0.0% |
| 739184620×502648193= | 1125.8 | 1126.7 | +0.1% |
| 73918462057391846205×50264819375026481937= | 4429.5 | 4461.5 | +0.7% |
| 73918462057391846205×5= | 388.0 | 389.5 | +0.4% |
| 7×50264819375026481937= | 555.4 | 558.3 | +0.5% |

## Candidate v3.4

### Visible signature and product check (MEASURED, 3971.0 s, exhaustive step 1, random lines 50000)

| group | style | features | lines | signature differences | wrong products | oracle not-correct (cand) | oracle not-correct (base) |
|---|---|---|---|---|---|---|---|
| exhaustive * | Regular | plain | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive * | Regular | ss02 | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive * | Strict | plain | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive * | Strict | ss02 | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive × | Regular | plain | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive × | Regular | ss02 | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive × | Strict | plain | 1000000 | 0 | 0/1000000 | 0 | 0 |
| exhaustive × | Strict | ss02 | 1000000 | 0 | 0/1000000 | 0 | 0 |
| random | LCD | plain | 50000 | 0 | - | 0 | 0 |
| random | LCD | ss01 | 50000 | 0 | - | 0 | 0 |
| random | LCD | ss02 | 50000 | 0 | - | 0 | 0 |
| random | Regular | plain | 50000 | 0 | - | 0 | 0 |
| random | Regular | ss01 | 50000 | 0 | - | 0 | 0 |
| random | Regular | ss02 | 50000 | 0 | - | 0 | 0 |
| random | Strict | plain | 50000 | 0 | - | 0 | 0 |
| random | Strict | ss01 | 50000 | 0 | - | 0 | 0 |
| random | Strict | ss02 | 50000 | 0 | - | 0 | 0 |
| special | LCD | plain | 135 | 0 | - | 0 | 0 |
| special | LCD | ss01 | 135 | 0 | - | 0 | 0 |
| special | LCD | ss02 | 135 | 0 | - | 0 | 0 |
| special | Regular | plain | 135 | 0 | - | 0 | 0 |
| special | Regular | ss01 | 135 | 0 | - | 0 | 0 |
| special | Regular | ss02 | 135 | 0 | - | 0 | 0 |
| special | Strict | plain | 236 | 0 | - | 0 | 0 |
| special | Strict | ss01 | 236 | 0 | - | 0 | 0 |
| special | Strict | ss02 | 236 | 0 | - | 0 | 0 |

Differences: 0. Wrong products: 0.


Special groups (lines shaped over all styles and feature sets): {'overflow': 480, 'malformed': 552, 'packed': 243, 'prose': 243}


### Forced-cut sweep (MEASURED)

| version | style | features | cand shapings | WRONG | MISLEADING | FALSE_MARK | correct | no_result | partial | pending | problems | base shapings | base WRONG | base MISLEADING | base FALSE_MARK | base correct | base no_result | base partial | base pending | base problems |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11.0.0 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 11.0.0 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 11.0.0 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 11.0.0 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 14.2.1 | Regular | plain | 13211 | 0 | 0 | 0 | 3172 | 8819 | 1220 | 0 | 0 | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 |
| 14.2.1 | Regular | ss02 | 13211 | 0 | 0 | 0 | 3172 | 8819 | 1220 | 0 | 0 | 13958 | 0 | 0 | 0 | 3196 | 9542 | 1220 | 0 | 0 |
| 14.2.1 | Strict | plain | 13273 | 0 | 0 | 0 | 3182 | 8871 | 1220 | 0 | 0 | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 |
| 14.2.1 | Strict | ss02 | 13273 | 0 | 0 | 0 | 3182 | 8871 | 1220 | 0 | 0 | 14020 | 0 | 0 | 0 | 3206 | 9594 | 1220 | 0 | 0 |
| 15.2.0 | Regular | plain | 19079 | 0 | 0 | 0 | 3441 | 10748 | 0 | 4890 | 0 | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 |
| 15.2.0 | Regular | ss02 | 19079 | 0 | 0 | 0 | 3441 | 10748 | 0 | 4890 | 0 | 21885 | 0 | 0 | 0 | 3515 | 13480 | 0 | 4890 | 0 |
| 15.2.0 | Strict | plain | 19155 | 0 | 0 | 0 | 3453 | 10811 | 0 | 4891 | 0 | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 |
| 15.2.0 | Strict | ss02 | 19155 | 0 | 0 | 0 | 3453 | 10811 | 0 | 4891 | 0 | 21965 | 0 | 0 | 0 | 3527 | 13547 | 0 | 4891 | 0 |
| 2.6.4 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 2.6.4 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 2.6.4 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 2.6.4 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 3.4.0 | Regular | plain | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 3.4.0 | Regular | ss02 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 | 2807 | 0 | 0 | 0 | 185 | 2496 | 126 | 0 | 0 |
| 3.4.0 | Strict | plain | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |
| 3.4.0 | Strict | ss02 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 | 2830 | 0 | 0 | 0 | 189 | 2515 | 126 | 0 | 0 |

Candidate totals: WRONG 0, MISLEADING 0, FALSE_MARK 0. Skipped versions: []


### Worst op share of multiplication lines (MEASURED; share = ops / engine max_ops)

| font | engine | style | worst share | ops | worst line | share at 999x99999999999= |
|---|---|---|---|---|---|---|
| baseline | 14.2.1 | Regular | 36.97% | 24230 | 999×99999999999= | 36.97 |
| baseline | 14.2.1 | Strict | 36.97% | 24226 | =99×99999999999= | 34.81 |
| baseline | 2.6.4 | Regular | 8.50% | 87 | 9×9999999999999= | 8.5 |
| baseline | 2.6.4 | Strict | 8.30% | 85 | =9×999999999999= | 8.09 |
| candidate | 14.2.1 | Regular | 36.62% | 24000 | 999×99999999999= | 36.62 |
| candidate | 14.2.1 | Strict | 36.61% | 23996 | =99×99999999999= | 34.48 |
| candidate | 2.6.4 | Regular | 8.50% | 87 | 9×9999999999999= | 8.5 |
| candidate | 2.6.4 | Strict | 8.30% | 85 | =9×999999999999= | 8.09 |

### Speed (MEASURED, median of 301 interleaved runs, uharfbuzz, Regular; machine shared with other agents; fonts interleaved run by run)

| line | baseline us | candidate us | change |
|---|---|---|---|
| 7×5= | 285.0 | 116.8 | -59.0% |
| 7391×5026= | 430.4 | 189.6 | -55.9% |
| 739184620×502648193= | 1000.2 | 388.3 | -61.2% |
| 73918462057391846205×50264819375026481937= | 3785.1 | 1206.0 | -68.1% |
| 73918462057391846205×5= | 349.6 | 187.5 | -46.4% |
| 7×50264819375026481937= | 507.4 | 329.4 | -35.1% |
