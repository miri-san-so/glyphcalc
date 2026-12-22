| id | semantic | input | expected | CoreText | HarfBuzz | CT | HB | CT notes |
|---|---|---|---|---|---|---|---|---|
| a1 | Type8 ripple N=1 | `ab` | `[c|b]` | `[c|b]` | `[c|b]` | PASS | PASS | # total glyphs=2 time_ms=0.38 |
| a2 | Type8 ripple N=101 | `a{101}b` | `[c*101|b]` | `[c*101|b]` | `[c*101|b]` | PASS | PASS | # total glyphs=102 time_ms=0.43 |
| a3 | Type8 ripple N=1000 | `a{1000}b` | `[c*1000|b]` | `[c*1000|b]` | `[c*1000|b]` | PASS | PASS | # total glyphs=1001 time_ms=0.71 |
| a4 | Type8 ripple N=5000 | `a{5000}b` | `[c*5000|b]` | `[c*5000|b]` | `[c*5000|b]` | PASS | PASS | # total glyphs=5001 time_ms=1.99 |
| a5 | Type8 broken chain | `aaxab` | `[a*2|x|c|b]` | `[a*2|x|c|b]` | `[a*2|x|c|b]` | PASS | PASS | # total glyphs=5 time_ms=0.42 |
| a6 | Type8 calt off | `aab` | `[a*2|b]` | `[a*2|b]` | `[a*2|b]` | PASS | PASS | # total glyphs=3 time_ms=0.29 |
| a7 | Type8 with tracking | `aab` | `[c*2|b]` | `[c*2|b]` | `[c*2|b]` | PASS | PASS | # total glyphs=3 time_ms=0.43 |
| b1 | Type6 backtrack ripple N=101 | `ba{101}` | `[b|c*101]` | `[b|c*101]` | `[b|c*101]` | PASS | PASS | # total glyphs=102 time_ms=0.44 |
| b2 | Type6 backtrack ripple N=1000 | `ba{1000}` | `[b|c*1000]` | `[b|c*1000]` | `[b|c*1000]` | PASS | PASS | # total glyphs=1001 time_ms=0.83 |
| b3 | Type6 backtrack ripple N=5000 | `ba{5000}` | `[b|c*5000]` | `[b|c*5000]` | `[b|c*5000]` | PASS | PASS | # total glyphs=5001 time_ms=2.34 |
| b4 | Type6 no trigger | `xaa` | `[x|a*2]` | `[x|a*2]` | `[x|a*2]` | PASS | PASS | # total glyphs=3 time_ms=0.37 |
| c1 | ignore, same lookup (blocks) | `za` | `[z|a]` | `[z|a]` | `[z|a]` | PASS | PASS | # total glyphs=2 time_ms=0.49 |
| c2 | ignore, same lookup (passes) | `xa` | `[x|c]` | `[x|c]` | `[x|c]` | PASS | PASS | # total glyphs=2 time_ms=0.39 |
| c3 | ignore, earlier subtable (blocks) | `ye` | `[y|e]` | `[y|e]` | `[y|e]` | PASS | PASS | # total glyphs=2 time_ms=0.41 |
| c4 | ignore, earlier subtable (passes) | `xe` | `[x|f]` | `[x|f]` | `[x|f]` | PASS | PASS | # total glyphs=2 time_ms=0.42 |
| d1 | Type2 insert 21 | `e` | `[f*21]` | `[f*21]` | `[f*21]` | PASS | PASS | # total glyphs=21 time_ms=0.41 |
| d2 | Type2 insert 101 | `g` | `[f*101]` | `[f*101]` | `[f*101]` | PASS | PASS | # total glyphs=101 time_ms=0.47 |
| d3 | Type2 insert 255 | `h` | `[f*255]` | `[f*255]` | `[f*255]` | PASS | PASS | # total glyphs=255 time_ms=0.51 |
| d4 | Type2 insert 256 | `i` | `[f*256]` | `[f*256]` | `[f*256]` | PASS | PASS | # total glyphs=256 time_ms=0.53 |
| d5 | Type2 insert 1000 | `j` | `[f*1000]` | `[f*1000]` | `[f*1000]` | PASS | PASS | # total glyphs=1000 time_ms=1.63 |
| d6 | Type2 x20 of 1000 (20000 glyphs) | `j{20}` | `[f*20000]` | `[f*3000|j*17]` | `[f*20000]` | FAIL | PASS | # total glyphs=3017 time_ms=1.41 |
| d7 | Type2 via chain context | `xk` | `[x|k|m*3]` | `[x|k|m*3]` | `[x|k|m*3]` | PASS | PASS | # total glyphs=5 time_ms=0.42 |
| d8 | Type2 via chain context, no ctx | `yk` | `[y|k]` | `[y|k]` | `[y|k]` | PASS | PASS | # total glyphs=2 time_ms=0.40 |
| d9 | later lookup sees inserted glyphs | `bg` | `[b|c*101]` | `[b|c*101]` | `[b|c*101]` | PASS | PASS | # total glyphs=102 time_ms=0.46 |
| e1 | 120 lookups in LookupList order | `a` | `[s120]` | `[s120]` | `[s120]` | PASS | PASS | # total glyphs=1 time_ms=0.50 |
| e2 | 650 lookups in LookupList order | `a` | `[s650]` | `[s650]` | `[s650]` | PASS | PASS | # total glyphs=1 time_ms=0.84 |
| e3 | LookupList order beats feature-ref order | `p` | `[q]` | `[q]` | `[q]` | PASS | PASS | # total glyphs=1 time_ms=0.46 |
| e4 | calt/liga merged by lookup index (pair1) | `b` | `[d]` | `[d]` | `[d]` | PASS | PASS | # total glyphs=1 time_ms=0.42 |
| e5 | calt/liga merged by lookup index (pair2) | `t` | `[u]` | `[u]` | `[u]` | PASS | PASS | # total glyphs=1 time_ms=0.47 |
| f1 | inline class->class (x a z) | `xaz` | `[x|c|z]` | `[x|c|z]` | `[x|c|z]` | PASS | PASS | # total glyphs=3 time_ms=0.37 |
| f2 | inline class->class (y e w) | `yew` | `[y|f|w]` | `[y|f|w]` | `[y|f|w]` | PASS | PASS | # total glyphs=3 time_ms=0.38 |
| f3 | inline class->class (no lookahead) | `xa` | `[x|a]` | `[x|a]` | `[x|a]` | PASS | PASS | # total glyphs=2 time_ms=0.35 |
| g1 | default features probe | `abdefghiklmnopqrtuvw` | `n/a` | `[s1|s2|s3|s4|s5|s6|h|s8|k|l|s11|s12|o|p|q|r|t|u|v|w]` | `[s1|s2|s3|s4|s5|s6|h|s8|k|l|s11|s12|o|p|q|r|t|u|v|w]` | INFO | INFO | # total glyphs=20 time_ms=0.42 |
| g-calt | feature 'calt' applied by default? | `a` | `n/a` | `[s1]` | `[s1]` | INFO | INFO | # total glyphs=1 time_ms=0.39 |
| g-rlig | feature 'rlig' applied by default? | `b` | `n/a` | `[s2]` | `[s2]` | INFO | INFO | # total glyphs=1 time_ms=0.38 |
| g-ccmp | feature 'ccmp' applied by default? | `d` | `n/a` | `[s3]` | `[s3]` | INFO | INFO | # total glyphs=1 time_ms=0.44 |
| g-liga | feature 'liga' applied by default? | `e` | `n/a` | `[s4]` | `[s4]` | INFO | INFO | # total glyphs=1 time_ms=0.46 |
| g-clig | feature 'clig' applied by default? | `f` | `n/a` | `[s5]` | `[s5]` | INFO | INFO | # total glyphs=1 time_ms=0.42 |
| g-rclt | feature 'rclt' applied by default? | `g` | `n/a` | `[s6]` | `[s6]` | INFO | INFO | # total glyphs=1 time_ms=0.41 |
| g-dlig | feature 'dlig' applied by default? | `h` | `n/a` | `[h]` | `[h]` | INFO | INFO | # total glyphs=1 time_ms=0.39 |
| g-locl | feature 'locl' applied by default? | `i` | `n/a` | `[s8]` | `[s8]` | INFO | INFO | # total glyphs=1 time_ms=0.36 |
| g-salt | feature 'salt' applied by default? | `k` | `n/a` | `[k]` | `[k]` | INFO | INFO | # total glyphs=1 time_ms=0.37 |
| g-ss01 | feature 'ss01' applied by default? | `l` | `n/a` | `[l]` | `[l]` | INFO | INFO | # total glyphs=1 time_ms=0.46 |
| g-rvrn | feature 'rvrn' applied by default? | `m` | `n/a` | `[s11]` | `[s11]` | INFO | INFO | # total glyphs=1 time_ms=0.43 |
| g-kern | feature 'kern' applied by default? | `n` | `n/a` | `[s12]` | `[s12]` | INFO | INFO | # total glyphs=1 time_ms=0.38 |
| g-init | feature 'init' applied by default? | `o` | `n/a` | `[o]` | `[o]` | INFO | INFO | # total glyphs=1 time_ms=0.40 |
| g-isol | feature 'isol' applied by default? | `p` | `n/a` | `[p]` | `[p]` | INFO | INFO | # total glyphs=1 time_ms=0.40 |
| g-frac | feature 'frac' applied by default? | `q` | `n/a` | `[q]` | `[q]` | INFO | INFO | # total glyphs=1 time_ms=0.38 |
| g-pnum | feature 'pnum' applied by default? | `r` | `n/a` | `[r]` | `[r]` | INFO | INFO | # total glyphs=1 time_ms=0.39 |
| g-tnum | feature 'tnum' applied by default? | `t` | `n/a` | `[t]` | `[t]` | INFO | INFO | # total glyphs=1 time_ms=0.37 |
| g-onum | feature 'onum' applied by default? | `u` | `n/a` | `[u]` | `[u]` | INFO | INFO | # total glyphs=1 time_ms=0.40 |
| g-zero | feature 'zero' applied by default? | `v` | `n/a` | `[v]` | `[v]` | INFO | INFO | # total glyphs=1 time_ms=0.39 |
| g-swsh | feature 'swsh' applied by default? | `w` | `n/a` | `[w]` | `[w]` | INFO | INFO | # total glyphs=1 time_ms=0.45 |
| h1 | DFLT-only font, letter | `a` | `[s1]` | `[s1]` | `[s1]` | PASS | PASS | # total glyphs=1 time_ms=0.39 |
| h2 | DFLT-only font, digits only | `1+1` | `[s2|s3|s2]` | `[s2|s3|s2]` | `[s2|s3|s2]` | PASS | PASS | # total glyphs=3 time_ms=0.45 |
| h3 | DFLT-only font, letter+digit | `a1` | `[s1|s2]` | `[s1|s2]` | `[s1|s2]` | PASS | PASS | # total glyphs=2 time_ms=0.38 |
| h4 | latn-only font, letter | `a` | `[s1]` | `[s1]` | `[s1]` | PASS | PASS | # total glyphs=1 time_ms=0.48 |
| h5 | latn-only font, digits only | `1+1` | `[s2|s3|s2]` | `[s2|s3|s2]` | `[s2|s3|s2]` | PASS | PASS | # total glyphs=3 time_ms=0.38 |
| h6 | latn-only font, letter+digit | `a1` | `[s1|s2]` | `[s1|s2]` | `[s1|s2]` | PASS | PASS | # total glyphs=2 time_ms=0.39 |
| h7 | DFLT+latn font, digits only | `1+1` | `[s2|s3|s2]` | `[s2|s3|s2]` | `[s2|s3|s2]` | PASS | PASS | # total glyphs=3 time_ms=0.37 |
| i1 | morx+GSUB: which wins (a) | `a` | `n/a` | `[morxonly]` | `[morxonly]` | INFO | INFO | # total glyphs=1 time_ms=0.42 |
| i2 | morx-only font | `a` | `[morxonly]` | `[morxonly]` | `[morxonly]` | PASS | PASS | # total glyphs=1 time_ms=0.45 |
| i3 | morx(a) + GSUB(b): is GSUB still applied? | `ab` | `n/a` | `[morxonly|b]` | `[morxonly|b]` | INFO | INFO | # total glyphs=2 time_ms=0.44 |
| j1 | Type8 inside Extension (Type 7) | `a{200}b` | `[c*200|b]` | `[c*200|b]` | `[c*200|b]` | PASS | PASS | # total glyphs=201 time_ms=0.47 |
| j2 | Type6 inside Extension (Type 7) | `xe{200}` | `[x|d*200]` | `[x|d*200]` | `[x|d*200]` | PASS | PASS | # total glyphs=201 time_ms=0.44 |
| k1 | 600 chain rules in one lookup | `ab` | `[s599|c]` | `[s599|c]` | `[s599|c]` | PASS | PASS | # total glyphs=2 time_ms=0.37 |
