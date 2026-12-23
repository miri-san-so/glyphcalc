# GlyphCalc on Windows: test checklist

Goal: see if the font computes sums in Windows apps. Take a screenshot for each step.
Type `129+871=`. The font should draw `1000` after the `=`, underlined.

## 0. Get ready

1. Copy the whole `glyphcalc` folder to the Windows PC.
2. Open `glyphcalc\fonts`. Right-click `GlyphCalc-Regular.ttf`, choose **Install for all users**.
3. Do the same for `GlyphCalc-Strict.ttf`.
4. Close and reopen any app you want to test (apps load fonts at start).

## 1. Chrome and Edge

1. Open `glyphcalc\tests\windows\windows-test.html` (double-click, or drag it into the browser).
2. If the banner stays on "waiting for fonts" or says FAIL with every row "no result drawn", the fonts did not load from `file://`. Use the fallback:
   open a terminal in the `glyphcalc` folder, run `python -m http.server 8000`, then open
   `http://localhost:8000/tests/windows/windows-test.html`.
3. Expected: green banner "ALL PASS: 58 of 58 rows". The browsers use HarfBuzz, like on the Mac.
4. **Screenshot:** the top of the page (banner and first rows), and the whole page if there is any FAIL. Do it in Chrome and in Edge.

## 2. Notepad (Windows 11 uses DirectWrite)

1. Open `test-lines.txt`, copy all lines, paste them into a new Notepad window.
2. Choose Settings (gear) > Font > Font family **GlyphCalc**. Pick size 24 or more.
3. **Screenshot** the window. Then change to **GlyphCalc Strict** and take a second screenshot.
4. Also type `129+871=` by hand at the end and note if the result shows while you type.

## 3. Word

1. Paste the lines from `test-lines.txt` into a blank document. Set font to GlyphCalc, size 24.
2. **Screenshot 1:** default settings.
3. Select all. Open Font dialog (Ctrl+D) > Advanced. Set **Ligatures** to **Standard and Contextual**, tick **Use Contextual Alternates**. **Screenshot 2.**
4. Set Ligatures to **All**. **Screenshot 3.**
5. Repeat with GlyphCalc Strict if you have time (one screenshot).

## 4. Optional

- WordPad (if present), PowerPoint (same lines, same steps as Word), Firefox (open the html page, same as step 1).

## 5. Send back

- All screenshots, named by step.
- Windows version: press Win+R, type `winver`, screenshot or copy the text.
- App versions: Chrome, Edge, Word (File > Account), Notepad (Settings > About).

## Expected results (Regular font unless noted)

| line | Regular should show | Strict should show | what it tells us |
|---|---|---|---|
| `1+1=` | `1+1=2` | `1+1=` (nothing added) | basic addition |
| `129+871=` | `129+871=1000` | nothing added | the main test |
| `3-5=` | `3-5=-2` | nothing added | negative result |
| `12×9=` | `12×9=108` | nothing added | multiplication |
| `17÷5=` | `17÷5=3.4` | nothing added | division, exact decimal |
| `22÷7=` | `22÷7=3.1̅4̅2̅8̅5̅7̅` (each repeating digit has a bar over it) | nothing added | repeating decimal |
| `7÷0=` | `7÷0=E` | nothing added | division by zero |
| 20 digits + 20 digits | `...=111111111011111111100` | nothing added | long context, Type 8 and growth limits |
| 160 nines + 1 | `...=1` followed by 160 zeros | nothing added | maximum integer width for + and − |
| `1+1= 2+2=` | `1+1=2 2+2=4` | `1+1= 2+2=4` | two sums split by a space |
| `=129+871=` | unchanged (the loose font does not accept a leading `=`) | `=129+871=1000` | the Strict font needs this |
| `total 64+36= ok` | `total 64+36=100 ok` | same | sum inside text |
| `1+2=3` | unchanged | unchanged | must stay untouched |
| `12+30= 7-9= 6×7=` | `...=42 ...=-2 ...=42` | first one nothing, others computed | many sums in one line |
| `7−9=` | `7−9=-2` | nothing added | real minus sign |
| `12*9=` | `12*9=108` | nothing added | asterisk |
| `1 000+1=` | unchanged | unchanged | must stay untouched |
| `12×34=` | `12×34=408` | nothing added | multi-digit multiplication (grid) |
| `512*512=` | `512*512=262144` | nothing added | multi-digit multiplication (grid) |
| 20 digits × 20 digits | `...=9999999999999999999800000000000000000001` | nothing added | full multiplication grid: long backtrack, GDEF mark/ligature views |
| `1.50+2.5=` | `1.50+2.5=4.00` | nothing added | decimals: the result keeps the longest fraction |
| `0.1+0.2=` | `0.1+0.2=0.3` | nothing added | exact decimals |
| `-3+5=` | `-3+5=2` | nothing added | negative first number |
| `22÷7=` with the stylistic set `ss02` on (Word: Font > Advanced > Stylistic set 2; CSS: `font-feature-settings: "ss02"`) | `22÷7=3r1` | nothing added | remainder form (ss02) |
| `1-2+3-4=` | `1-2+3-4=-2` | nothing added | chain of four numbers, left to right |
| `10−2−3=` | `10−2−3=5` | nothing added | chain with real minus signs |
| `10-2-3=` | unchanged | unchanged | must stay untouched (two ASCII hyphens in a row) |
| `2024-12-23=` | unchanged | unchanged | must stay untouched (date) |
| `3-5=-2` | unchanged | unchanged | must stay untouched (answer already written) |
| `2+2= -3+5=` | `2+2=4 -3+5=2` | `2+2= -3+5=2` | two sums, the second one signed |

The same table is in `windows-test.html` with a PASS/FAIL check. Why the Strict column shows "nothing" for lines that start a run: Strict needs a `=` or a space right before the first number.

## Reading the result

- Nothing computes anywhere in Word or Notepad: the app probably ignores `rlig`. Say which settings you tried.
- Short sums work but the 20-digit line does not: a DirectWrite limit.
- Text shows in a plain font (not the 14-segment style): the font is not installed, or the app picked another font.
- Background on what DirectWrite may do: `DIRECTWRITE-NOTES.md`.
