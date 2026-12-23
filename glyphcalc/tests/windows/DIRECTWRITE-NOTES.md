# DirectWrite notes for GlyphCalc

Short brief. SOURCED = a page I read or a search result I saw (URL given). INFERRED = my reasoning, not
confirmed. UNKNOWN = nothing found. Nothing here was tested on Windows. The Windows test kit exists to settle it.

## Answers

| Question | Answer | Tag |
|---|---|---|
| Is `rlig` on by default for Latin text in DirectWrite? | Not confirmed. Microsoft's Latin ("standard scripts") page lists the default shaping features as ccmp, liga, clig, then dist, kern, mark, mkmk. **`rlig`, `calt`, `rclt` and `locl` are not on that page at all.** Microsoft's Arabic and Syriac pages do apply `rlig` (for mandatory ligatures such as lam-alef), so `rlig` is a known feature, but for complex scripts. The page is written about Uniscribe, not DirectWrite. | SOURCED for the list: https://learn.microsoft.com/en-us/typography/script-development/standard ; `rlig` in Arabic: https://learn.microsoft.com/en-us/typography/script-development/arabic. Whether DirectWrite also runs `rlig` for Latin: UNKNOWN |
| Correction to `research/02` | `research/02` section 6 says this page lists rlig and calt among the defaults. The page text I fetched does not. Treat "rlig on by default in DirectWrite" as INFERRED only. | SOURCED (page text) |
| Does DirectWrite handle GSUB lookup Type 8 (reverse chaining)? | No Microsoft statement found. Wine's DirectWrite clone only added Type 8 in June 2020, which hints that Windows apps rely on it, but is not proof. | SOURCED (indirect): https://www.winehq.org/pipermail/wine-cvs/2020-June/145193.html ; Windows itself UNKNOWN |
| Long backtrack/lookahead (~340 glyphs)? | The OpenType spec sets no limit on the length of the context. No DirectWrite limit is published. | INFERRED / UNKNOWN |
| Does Windows 11 Notepad use DirectWrite? | Yes. Microsoft's Murray Sargent says the new Notepad creates a RichEdit "RichEditD2DPT" window, which uses DirectWrite for text. | SOURCED: https://devblogs.microsoft.com/math-in-office/windows-11-notepad/ |
| Does Notepad apply default OpenType features (so `rlig`)? | Not documented. DirectWrite is what lets editors such as Notepad++ show font ligatures, so default ligature features run there, but nothing says which tags. | SOURCED (indirect): https://stegriff.co.uk/upblog/enable-ligatures-and-emoji-in-notepad-plus-plus/ ; tag set UNKNOWN |
| What does Word use, and what does "Ligatures: Standard Only" turn on? | Word 2010+ has Font > Advanced > Ligatures (None, Standard Only, Standard and Contextual, Historical and Discretionary, All) and "Use Contextual Alternates". Microsoft does not say which tags each option maps to. Type Network says `rlig` and `clig` normally "work under the hood", which suggests `rlig` is not behind the user switch. Which shaper Word uses today: no primary source found. | SOURCED for the dialog: https://learn.microsoft.com/en-us/office/vba/api/word.font.ligatures ; https://typenetwork.com/articles/opentype-at-work-standard-ligatures ; tag mapping and shaper UNKNOWN |
| Limits on glyph growth (one glyph becoming ~170 via Type 2), nesting, op budgets? | Nothing published. HarfBuzz has an op budget and CoreText has a 128x growth cap (our own tests). DirectWrite may have similar caps. | UNKNOWN |

## What this means for the test

- If `rlig` is not applied, no calculator shows: the Word "Standard and Contextual" and "All" settings and
  the "Use Contextual Alternates" box are worth trying (they may turn on `liga`/`clig`/`calt`, which the font
  does not use, so a failure there is still plausible).
- If sums compute in Notepad but not Word (or the reverse), that points to different shapers or defaults.
- If short sums work and the 20+20 digit sum does not, that points to a Type 8 / context length / growth limit.
- A font that registers the program under `calt`, `liga` or `ccmp` as well would be the fix if `rlig` is
  ignored (see `research/02`, section 7). That is a font change, not part of this kit.

## Sources

- https://learn.microsoft.com/en-us/typography/script-development/standard
- https://learn.microsoft.com/en-us/typography/script-development/arabic
- https://devblogs.microsoft.com/math-in-office/windows-11-notepad/
- https://www.winehq.org/pipermail/wine-cvs/2020-June/145193.html
- https://learn.microsoft.com/en-us/office/vba/api/word.font.ligatures
- https://typenetwork.com/articles/opentype-at-work-standard-ligatures
