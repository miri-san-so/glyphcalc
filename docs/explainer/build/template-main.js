  const DATA = JSON.parse(document.getElementById("gc-data").textContent);
  const LEVEL_KEYS = ["age5", "age10", "highschool", "undergrad", "phd"];
  const LEVEL_NAMES = ["Age 5", "Age 10", "High school", "Undergrad (CS)", "PhD"];
  const STORAGE_KEY = "glyphcalc-explainer-level";
  const DEFAULT_LEVEL = 2;
  const LEVEL_KID = 1;
  const LEVEL_NAMES_SHOWN = 2;
  const LEVEL_TECH = 3;
  const CLASS_HIDE = "lv-hide";
  const ATTR_PRESSED = "aria-pressed";
  const EVENT_INPUT = "input";
  const EVENT_CHANGE = "change";
  const EVENT_CLICK = "click";
  const BLOCK = "▮";
  /* The font's pending block (D54): the digit cell cut into four solid triangles by a white X, over the result underline. */
  const PENDING_TRIANGLES = "1,0 9,0 5,6|1,14 9,14 5,8|0,1 0,13 4,7|10,1 10,13 6,7";
  const PENDING_LABEL = "pending block";
  const PLAY_LABEL = "Play";
  const PAUSE_LABEL = "Pause";
  const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const NUMBER_FORMAT = new Intl.NumberFormat("en-US");

  const PRESETS = [
    ["129+871=", ""], ["512*512=", ""], ["17/5=", ""], ["22/7=", "repeating digits"], ["1.5+2.25=", ""], ["Balance -3+5=", "space before a signed chain"], ["12-4+7=", ""],
    ["2024-12-23=", "left alone"], ["2+2=5", "written answer, left alone"]
  ];
  const FONT_LABELS = {
    regular: "GlyphCalc Regular 2.100 · woff2 · 36,240 bytes",
    strict: "GlyphCalc Strict 2.100 · woff2 · 36,624 bytes"
  };
  const LOOKUP_INFO = {
    GLUE: ["6", "", 1], TAG: ["8", "", 84], CONFIRM: ["6", "", 91], PAD_OPERANDS: ["6", "", 36], PAD: ["2", "", 252],
    COPY_A: ["6", "", 10], FETCH_1: ["8", "IgnoreLigatures", 29], FETCH_2: ["8", "IgnoreLigatures", 29],
    FETCH_3: ["8", "IgnoreLigatures", 29], FETCH_4: ["8", "IgnoreLigatures", 29], NORMALIZE: ["8", "", 31],
    MUL_FILL_A0: ["8", "IgnoreLigatures IgnoreMarks", 10], MUL_FILL_A: ["8", "", 10], MUL_CSA: ["8", "", 101],
    MUL_CARRY: ["8", "", 21], MUL_READ: ["8", "IgnoreLigatures IgnoreMarks", 13], LOCAL: ["6", "", 60],
    RIPPLE: ["8", "", 14], REMAINDER: ["6", "", 2], ZEROS: ["6", "", 14], SEAL: ["6", "IgnoreLigatures", 3],
    REVEAL: ["8", "", 2], CLOSURE: ["3", "", 1]
  };
  const FRIENDLY = {
    GLUE: "hold hands", TAG: "name tags", CONFIRM: "check the start", PAD_OPERANDS: "line up the points",
    PAD: "build the rods", COPY_A: "copy (÷ only)", FETCH_1: "read number 1", FETCH_2: "read number 2",
    FETCH_3: "read number 3", FETCH_4: "read number 4", NORMALIZE: "carry", MUL_FILL_A0: "grid: fill row 0",
    MUL_FILL_A: "grid: copy rows", MUL_CSA: "grid: add up", MUL_CARRY: "grid: carry", MUL_READ: "grid: read",
    LOCAL: "plus or minus", RIPPLE: "settle digits", REMAINDER: "fraction (÷ only)", ZEROS: "tidy zeros",
    SEAL: "seal", REVEAL: "reveal", CLOSURE: "spare"
  };
  const KIND_WORDS = {
    typed: "tagged", "operand-read": "already read", frame: "empty rod", rod: "rod", pad: "padding", blank: "blank",
    "result-hidden": "hidden answer", "result-sealed": "sealed", "result-visible": "answer", grid: "grid cell",
    other: "helper"
  };
  const STEP_ZERO = [
    "Nothing has happened yet: each letter you typed is just its picture.",
    "The input: one glyph per character you typed. No rule has run yet.",
    "Stage 0: the cmap glyphs of the typed characters, before any lookup.",
    "k = 0: cmap output only; GSUB has not run.",
    "k = 0: the cmap image of the code point string; the identity prefix of the cascade."
  ];
  const NOOP_PREFIX = ["(Nothing to do for this sum.) ", "(No change for this sum.) ", "(No change here.) ", "(No-op for this input.) ", "(Identity on this input.) "];
  const RODS_EXAMPLE = "129+871=";
  const RODS_STAGES = [
    { k: 5, label: "Empty", lookup: "PAD" }, { k: 7, label: "Read 871", lookup: "FETCH_1" },
    { k: 8, label: "Add 129", lookup: "FETCH_2" }, { k: 11, label: "Carry", lookup: "NORMALIZE" },
    { k: 20, label: "Hidden", lookup: "ZEROS" }, { k: 21, label: "Sealed", lookup: "SEAL" },
    { k: 22, label: "Shown", lookup: "REVEAL" }
  ];
  const RODS_BEFORE_NORMALIZE = 10;
  const RODS_COUNT = 5;
  const ROD_ONES_OFFSET = 162;
  const ROD_PLACE = ["1", "10", "100", "1,000", "10,000"];
  const RODS_MAX_WIDTH = 560;
  const RODS_MIN_WIDTH = 300;
  const RODS_HEIGHT = 330;
  const GRID_EXAMPLES = ["512*512=", "12*34="];
  const GRID_COLUMNS = { "512*512=": 7, "12*34=": 5 };
  const GRID_CELLS = 21;
  const GRID_STAGES = [
    { k: 5, lookup: "PAD", simple: "The table is built. Each row knows only its own digit of the second number.", tech: "PAD inserts the row heads bx*, 21 blank cells per row (B digit baked in), eqX, topX and 40 rods." },
    { k: 12, lookup: "MUL_FILL_A0", simple: "The first row (next to =) fetches the digits of the first number.", tech: "MUL_FILL_A0: row 0 reads a_k′ at view distance N + 2 (IgnoreLigatures IgnoreMarks)." },
    { k: 13, lookup: "MUL_FILL_A", simple: "Every other row copies those digits from the row beside it.", tech: "MUL_FILL_A: each row copies A from the already-filled row to its right." },
    { k: 14, lookup: "MUL_CSA", simple: "Every cell multiplies and adds what the row before handed over. A small raised digit is the cell's tens.", tech: "MUL_CSA: s = low(j−1, k′+1) + a·b + high(j−1, k′) ≤ 99, stored as (low, high); raised digit = high." },
    { k: 15, lookup: "MUL_CARRY", simple: "The top row passes its carries along, right to left. Red digits are final.", tech: "MUL_CARRY: top row digit = low + right neighbour's high + its carry (xc_digit_carry_high)." },
    { k: 16, lookup: "MUL_READ", simple: "The answer rods read the bottom of each column: the right end of each lower row, then the top row.", tech: "MUL_READ: rod c reads column c at distance 2N + 2 = 42 in the filtered view (row tails for low columns, top row above)." },
    { k: 22, lookup: "REVEAL", simple: "Sealed and revealed: the rods are now the drawn answer.", tech: "ZEROS blanks leading zero rods (bq), SEAL and REVEAL draw the digits (res*)." }
  ];
  const ABORT_FULL = {
    "129+871=": "129+871=1000", "512*512=": "512*512=262144", "129+871= 3-5= 17/5=": "129+871=1000 3-5=-2 17/5=3.4"
  };
  const OUTCOME_NAMES = { correct: "correct", no_result: "no result", partial: "partial", pending: "pending", WRONG: "WRONG" };
  const OUTCOME_ORDER = ["correct", "partial", "no_result", "pending", "WRONG"];
  const GUARD_FILTERS = [["all", "All"], ["written", "Written answers"], ["lookalike", "Look-alikes"], ["format", "Number formats"], ["spaces", "Spaces and signs"]];
  const GUARD_V1_KIND = { "2+2= 5": "written", "1 000+1=": "format", "0x10+1=": "format", "l29+871=": "lookalike" };
  const GUARD_KIND_LABEL = { written: "written answer", lookalike: "look-alike", format: "number format", spaces: "sign or space" };
  const GUARD_LIVE = [
    ["2024-12-23=", "ASCII hyphens: a date, left alone"], ["555-123-4567=", "phone number, left alone"],
    ["10-2-3=", "two ASCII hyphens: left alone"], ["10−2−3=", "U+2212 minus: computes"],
    ["2024−12−23=", "U+2212 minus: a real subtraction"]
  ];
  /* D54 no-result cases, shown live from the undergrad level up. */
  const GUARD_LIVE_D54 = [
    ["-3+5=", "signed chain at the very start: left alone in Regular"], [" -3+5=", "a space before the sign: computes"],
    ["7-9=(-2)", "written answer in brackets"], ["(2+3) -3+5=", "sign after a bracket: not licensed"],
    ["2 = 3+4=", "prose equality: digit, spaces, ="], ["1，000+1=", "full-width comma: a look-alike separator"]
  ];
  const LEVEL_D54_CASES = 3;
  /* Section "Dividing, with a bar": live lines in the real font; the captions describe the input, the font draws the answer. */
  const DIVIDE_EXAMPLES = [
    ["17/5=", "ends after one digit"], ["15/5=", "no fraction at all"], ["7/8=", "ends after three digits"],
    ["10/3=", "one digit repeats"], ["1/6=", "a digit, then one repeating"], ["22/7=", "six digits repeat"]
  ];
  const PROOF_FIGS = [
    { num: ["471,909 / 471,909", "471,954 / 471,954"], label: "lines shaped on HarfBuzz 15.0, all correct, 0 aborts (includes 224,700 exhaustive cases, 10,431 exhaustive chains and 20,920 decimal-division lines)", src: "tests/reports/harfbuzz-*.json" },
    { num: ["13,663 / 13,663", "13,663 / 13,663"], label: "reachable rule mappings observed; 3,113 more of the 16,776 are proven unreachable", src: "coverage-*.json (D44, D55)" },
    { num: ["12 / 12", "12 / 12"], label: "HarfBuzz builds 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 × both fonts PASS (on 2.6.4, 2 packed lines per font are blank over the HarfBuzz 2.x output cap, a documented limit; worst sanitizer budget 8.07%)", src: "hb-versions.json" },
    { num: ["3,163 / 3,163", "3,163 / 3,163"], label: "CoreText (macOS) lines correct; glyph streams identical to HarfBuzz on 3,154 / 3,154", src: "coretext-*.json" },
    { num: ["100 · 98 · 89 · 89", "100 · 98 · 89 · 89"], label: "browser test rows passed in Chrome, Firefox, WebKit and Safari (plus 2, 9 and 9 rows of documented known limits); PDF text 27 / 27 and 18 / 18 on Chrome, WebKit and Firefox", src: "browsers.json, pdf-text.json" },
    { num: ["61,149 / 61,149", "61,186 / 61,186"], label: "lines decoded from glyph outlines alone, with no glyph names or tables; barred and plain digits 8 / 8 distinct", src: "outline-decoder.json" },
    { num: ["151 + 185 + 110", "151 + 185 + 110"], label: "red-team inputs (RT1, RT4, RT5) kept as regression tests with the exact expected line", src: "tests/rt1_cases.py, rt4_cases.py, rt5_cases.py" },
    { num: ["0 wrong", "0 wrong"], label: "in 24 forced-abort sweeps (185,723 budget-cut shapings; six engines × two fonts, with and without ss02) on the real HarfBuzz 2.6.4 to 15.2.0", src: "abort-engines.json" },
    { num: ["1,096 · 6,198", "1,096 · 6,198"], label: "wrong results the abort tests catch in two older control fonts, as they must", src: "abort-safety-v1-control.json, abort-engines-control.json" }
  ];
  const PROOF_CHART = [
    { name: "uharfbuzz 15.0", sub: "burner-lookup sweep", data: [[158, 5004, 29, 0, 0], [143, 4987, 29, 0, 0]] },
    { name: "HarfBuzz 2.6.4–11.0.0", sub: "same on each of 4", data: [[120, 4710, 283, 0, 0], [73, 5008, 283, 0, 0]] },
    { name: "HarfBuzz 14.2.1", sub: "real engine", data: [[3164, 19264, 2489, 0, 0], [3432, 20329, 2489, 0, 0]] },
    { name: "HarfBuzz 15.2.0", sub: "real engine", data: [[1205, 18009, 0, 10902, 0], [903, 18524, 0, 11978, 0]] },
    { name: "HarfBuzz 15.2.0, ss02", sub: "remainder form", data: [[78, 3461, 0, 1462, 0], [78, 3512, 0, 1462, 0]] }
  ];
  const PROOF_CHART_KEYS = ["correct", "no_result", "partial", "pending", "WRONG"];

  const state = {
    level: DEFAULT_LEVEL,
    pipeExample: "129+871=",
    pipeStep: 8,
    pipeTimer: 0,
    shapeStage: 0,
    rodsStage: 2,
    rodsNormalized: -1,
    rodsTimer: 0,
    rodsWidth: -1,
    resizeFrame: 0,
    gridExample: "512*512=",
    gridStage: 3,
    abortVersion: "15.2.0",
    abortLine: "129+871=",
    abortRun: 0,
    guardFilter: "all",
    proofFont: 0
  };
  const glyphCache = new Map();
  /* Last HTML written to each container: identical HTML is never written again, so unchanged GlyphCalc text is
     never re-laid-out (every layout of a GlyphCalc line runs the font's whole GSUB program). */
  const htmlCache = new WeakMap();
  /* Sections whose animations stop as soon as they scroll out of view or the tab is hidden. */
  const ANIMATED_SECTIONS = ["pipeline", "rods"];
  const GLOSSARY = DATA.glossary.map((entry) => ({ pattern: new RegExp(entry[0]), meaning: entry[1], kind: entry[2] }));

  /**
   * Write HTML into an element only when it differs from what this script last wrote there.
   * @param {Element|null} element - target container.
   * @param {string} html - new inner HTML.
   * @returns {boolean} true when the element was rewritten.
   */
  function setHtmlIfChanged(element, html) {
    try {
      if (!element || htmlCache.get(element) === html) {
        return false;
      }
      element.innerHTML = html;
      htmlCache.set(element, html);
      return true;
    } catch (error) {
      console.error("setHtmlIfChanged", error);
      return false;
    }
  }

  /**
   * Log an error from a named place without breaking the page.
   * @param {string} where - function name.
   * @param {unknown} error - the caught error.
   * @returns {void}
   */
  function reportError(where, error) {
    try {
      console.error(`[explainer] ${where}:`, error);
    } catch (ignored) {
      /* console unavailable */
    }
  }

  /**
   * Escape a value for HTML text or attribute content.
   * @param {unknown} value - value to escape.
   * @returns {string} escaped text.
   */
  function escapeHtml(value) {
    try {
      return String(value ?? "").replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[character]));
    } catch (error) {
      reportError("escapeHtml", error);
      return "";
    }
  }

  /**
   * Shorthand for document.getElementById.
   * @param {string} id - element id.
   * @returns {HTMLElement|null} element.
   */
  function byId(id) {
    try {
      return document.getElementById(id);
    } catch (error) {
      reportError("byId", error);
      return null;
    }
  }

  /**
   * Format an integer with thousands separators.
   * @param {number} value - number.
   * @returns {string} formatted number.
   */
  function formatNumber(value) {
    try {
      return NUMBER_FORMAT.format(value);
    } catch (error) {
      reportError("formatNumber", error);
      return String(value);
    }
  }

  /**
   * Read the stored reading level, if any.
   * @returns {number|null} level index or null.
   */
  function readStoredLevel() {
    try {
      const stored = window.localStorage?.getItem(STORAGE_KEY);
      const parsed = stored === null || stored === undefined ? NaN : Number(stored);
      return Number.isInteger(parsed) && parsed >= 0 && parsed < LEVEL_KEYS.length ? parsed : null;
    } catch (error) {
      return null;
    }
  }

  /**
   * Store the reading level.
   * @param {number} level - level index.
   * @returns {void}
   */
  function storeLevel(level) {
    try {
      window.localStorage?.setItem(STORAGE_KEY, String(level));
    } catch (error) {
      /* storage blocked: the level just is not remembered */
    }
  }

  /**
   * Return the level named by the URL hash (#age5 … #phd), if any.
   * @returns {number|null} level index or null.
   */
  function hashLevel() {
    try {
      const index = LEVEL_KEYS.indexOf(window.location.hash.replace("#", ""));
      return index >= 0 ? index : null;
    } catch (error) {
      reportError("hashLevel", error);
      return null;
    }
  }

  /**
   * Return the five-level text of an entry for the current level.
   * @param {string} key - TEXT key.
   * @returns {string} HTML string (authored, not data).
   */
  function levelText(key) {
    try {
      return (TEXT[key]?.[state.level] ?? "").replaceAll(BLOCK, pendingHtml());
    } catch (error) {
      reportError("levelText", error);
      return "";
    }
  }

  /**
   * Rewrite every level-dependent text block.
   * @returns {void}
   */
  function renderLevelTexts() {
    try {
      document.querySelectorAll("[data-text]").forEach((element) => {
        setHtmlIfChanged(element, levelText(element.dataset.text));
      });
      document.querySelectorAll("#level-ticks span").forEach((element, index) => {
        element.classList.toggle("on", index === state.level);
      });
    } catch (error) {
      reportError("renderLevelTexts", error);
    }
  }

  /**
   * Set the reading level and redraw everything that depends on it.
   * @param {number} level - level index.
   * @param {boolean} fromUser - true when the reader moved the slider (store and update the hash).
   * @returns {void}
   */
  function setLevel(level, fromUser) {
    try {
      state.level = Math.max(0, Math.min(LEVEL_KEYS.length - 1, level));
      const slider = byId("level");
      if (slider) {
        slider.value = String(state.level);
        slider.setAttribute("aria-valuetext", LEVEL_NAMES[state.level]);
      }
      renderLevelTexts();
      renderShaping();
      renderPipeline();
      renderRods();
      renderGrid();
      renderAbort();
      renderGuardLive();
      if (fromUser) {
        storeLevel(state.level);
        if (window.history?.replaceState) {
          window.history.replaceState(null, "", `#${LEVEL_KEYS[state.level]}`);
        }
      }
    } catch (error) {
      reportError("setLevel", error);
    }
  }

  /**
   * Handle the level slider.
   * @param {Event} event - input event.
   * @returns {void}
   */
  function onLevelInput(event) {
    try {
      setLevel(Number(event.target.value), true);
    } catch (error) {
      reportError("onLevelInput", error);
    }
  }

  /**
   * Handle a hash change to #age5 … #phd.
   * @returns {void}
   */
  function onHashChange() {
    try {
      const level = hashLevel();
      if (level !== null && level !== state.level) {
        setLevel(level, false);
        storeLevel(level);
      }
    } catch (error) {
      reportError("onHashChange", error);
    }
  }

  /**
   * Describe an internal glyph name from the glossary (cached).
   * @param {string} name - internal glyph name.
   * @returns {{meaning: string, kind: string}} description.
   */
  function describeGlyph(name) {
    try {
      if (!glyphCache.has(name)) {
        const entry = GLOSSARY.find((item) => item.pattern.test(name));
        glyphCache.set(name, entry ? { meaning: entry.meaning, kind: entry.kind } : { meaning: "", kind: "other" });
      }
      return glyphCache.get(name);
    } catch (error) {
      reportError("describeGlyph", error);
      return { meaning: "", kind: "other" };
    }
  }

  /**
   * Expand a run-length stage ([name, count, visible, shown]) into one item per glyph.
   * @param {Array} runs - compressed stage.
   * @returns {Array<{name: string, visible: boolean, shown: string}>} glyphs.
   */
  function expandStage(runs) {
    try {
      const glyphs = [];
      runs.forEach((run) => {
        for (let copy = 0; copy < run[1]; copy += 1) {
          glyphs.push({ name: run[0], visible: run[2] === 1, shown: run[3] });
        }
      });
      return glyphs;
    } catch (error) {
      reportError("expandStage", error);
      return [];
    }
  }

  /**
   * Mark which glyphs changed between two stages (by position when the length is equal, else by name).
   * @param {Array} current - expanded current stage.
   * @param {Array|null} previous - expanded previous stage.
   * @returns {boolean[]} changed flags.
   */
  function changedFlags(current, previous) {
    try {
      if (!previous) {
        return current.map(() => false);
      }
      if (previous.length === current.length) {
        return current.map((glyph, index) => glyph.name !== previous[index].name);
      }
      const known = new Set(previous.map((glyph) => glyph.name));
      return current.map((glyph) => !known.has(glyph.name));
    } catch (error) {
      reportError("changedFlags", error);
      return [];
    }
  }

  /**
   * Return true if a glyph is part of a result (sealed or visible).
   * @param {string} name - internal glyph name.
   * @returns {boolean} result flag.
   */
  function isResultGlyph(name) {
    try {
      return /^(res|hs)/.test(name);
    } catch (error) {
      reportError("isResultGlyph", error);
      return false;
    }
  }

  /**
   * SVG polygons of the font's pending block: four triangles cut by a white X, plus the result underline.
   * @returns {string} SVG child markup in a 10 × 17 box.
   */
  function pendingShapes() {
    try {
      const triangles = PENDING_TRIANGLES.split("|").map((points) => `<polygon points="${points}"/>`).join("");
      return `${triangles}<rect x="-0.5" y="15.4" width="11" height="1.3"/>`;
    } catch (error) {
      reportError("pendingShapes", error);
      return "";
    }
  }

  /**
   * Inline HTML drawing of one pending block, sized to the surrounding text.
   * @returns {string} HTML.
   */
  function pendingHtml() {
    try {
      return `<svg class="pend" viewBox="-0.5 0 11 17" role="img" aria-label="${PENDING_LABEL}">${pendingShapes()}</svg>`;
    } catch (error) {
      reportError("pendingHtml", error);
      return escapeHtml(BLOCK);
    }
  }

  /**
   * The pending block as an SVG group for the rods drawing.
   * @param {number} left - x of the cell's left edge.
   * @param {number} top - y of the cell's top edge.
   * @param {number} scale - size factor (1 = 10 × 17 units).
   * @returns {string} SVG markup.
   */
  function pendingSvgGroup(left, top, scale) {
    try {
      return `<g transform="translate(${left} ${top}) scale(${scale})" style="fill:var(--accent)" aria-label="${PENDING_LABEL}">${pendingShapes()}</g>`;
    } catch (error) {
      reportError("pendingSvgGroup", error);
      return "";
    }
  }

  /**
   * Build the "on screen" line of a stage: visible glyphs, results styled.
   * @param {Array} glyphs - expanded stage.
   * @returns {string} HTML.
   */
  function seenLineHtml(glyphs) {
    try {
      return glyphs.filter((glyph) => glyph.visible).map((glyph) => {
        if (glyph.shown === BLOCK) {
          return pendingHtml();
        }
        return isResultGlyph(glyph.name) ? `<span class="res">${escapeHtml(glyph.shown)}</span>` : escapeHtml(glyph.shown);
      }).join("");
    } catch (error) {
      reportError("seenLineHtml", error);
      return "";
    }
  }

  /* ---------- hero ---------- */

  /**
   * Draw the preset chips under the live field.
   * @returns {void}
   */
  function renderPresets() {
    try {
      const container = byId("preset-chips");
      if (!container) {
        return;
      }
      container.innerHTML = PRESETS.map((preset, index) => `<button class="chip" type="button" id="preset-${index}" data-expr="${escapeHtml(preset[0])}">${escapeHtml(preset[0])}${preset[1] ? ` <span style="font-family:var(--sans);font-size:13px;color:var(--muted)">${escapeHtml(preset[1])}</span>` : ""}</button>`).join("");
    } catch (error) {
      reportError("renderPresets", error);
    }
  }

  /**
   * Put a preset into the live field. The font, not this code, draws the result.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onPresetClick(event) {
    try {
      const button = event.target.closest?.("[data-expr]");
      const field = byId("demo-input");
      if (!button || !field) {
        return;
      }
      field.value = button.dataset.expr;
      field.dispatchEvent(new Event(EVENT_INPUT, { bubbles: true }));
      field.focus({ preventScroll: true });
    } catch (error) {
      reportError("onPresetClick", error);
    }
  }

  /**
   * Switch the live field between the Regular and Strict font files and the ss01 bead display.
   * @returns {void}
   */
  function applyHeroFont() {
    try {
      const field = byId("demo-input");
      const strict = byId("font-strict")?.checked === true;
      const beads = byId("font-beads")?.checked === true;
      const remainderForm = byId("font-remform")?.checked === true;
      field?.classList.toggle("strict", strict);
      field?.classList.toggle("beads", beads);
      field?.classList.toggle("remform", remainderForm);
      const label = byId("font-label");
      if (label) {
        label.textContent = strict ? FONT_LABELS.strict : FONT_LABELS.regular;
      }
      byId("strict-hint")?.classList.toggle(CLASS_HIDE, !strict);
    } catch (error) {
      reportError("applyHeroFont", error);
    }
  }

  /* ---------- section 2: characters to glyphs ---------- */

  /**
   * Render the characters / glyphs / first rules lane for 12+30=.
   * @returns {void}
   */
  function renderShaping() {
    try {
      const lane = byId("shape-lane");
      const title = byId("shape-lane-title");
      if (!lane || !title) {
        return;
      }
      const stages = DATA.pipe["12+30="].stages;
      const titles = ["what the keyboard sent: characters", "after cmap: one glyph per character", "after TAG, lookup 2 of 23", "after CONFIRM, lookup 3 of 23"];
      title.textContent = titles[state.shapeStage];
      if (state.shapeStage === 0) {
        lane.innerHTML = Array.from("12+30=").map((character) => `<div class="cell"><span class="big">${escapeHtml(character)}</span><span class="small">U+${character.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}</span></div>`).join("");
        return;
      }
      const stageIndex = [0, 0, 2, 3][state.shapeStage];
      const current = expandStage(stages[stageIndex]);
      const previous = state.shapeStage >= 2 ? expandStage(stages[stageIndex === 2 ? 0 : 2]) : null;
      const changed = changedFlags(current, previous);
      lane.innerHTML = current.map((glyph, index) => `<div class="cell${changed[index] ? " changed" : ""}" title="${escapeHtml(describeGlyph(glyph.name).meaning)}"><span class="big">${escapeHtml(glyph.shown)}</span><span class="small">${escapeHtml(glyph.name)}</span></div>`).join("");
    } catch (error) {
      reportError("renderShaping", error);
    }
  }

  /**
   * Handle the shaping stage radios.
   * @param {Event} event - change event.
   * @returns {void}
   */
  function onShapeStage(event) {
    try {
      state.shapeStage = Number(event.target.value) || 0;
      renderShaping();
    } catch (error) {
      reportError("onShapeStage", error);
    }
  }

  /* ---------- section 3: pipeline ---------- */

  /**
   * Return true when stage k equals stage k-1 for an example (the lookup did nothing).
   * @param {string} example - example key.
   * @param {number} step - stage index (1..23).
   * @returns {boolean} no-op flag.
   */
  function isNoop(example, step) {
    try {
      const stages = DATA.pipe[example].stages;
      return step > 0 && JSON.stringify(stages[step]) === JSON.stringify(stages[step - 1]);
    } catch (error) {
      reportError("isNoop", error);
      return false;
    }
  }

  /**
   * Return the step text for a lookup at the current level.
   * @param {string} lookup - lookup name.
   * @returns {string} plain text.
   */
  function stepText(lookup) {
    try {
      if (lookup.startsWith("FETCH_")) {
        return STEP.FETCH[state.level].replaceAll("{t}", lookup.slice(-1));
      }
      return STEP[lookup]?.[state.level] ?? "";
    } catch (error) {
      reportError("stepText", error);
      return "";
    }
  }

  /**
   * Render one tile (a glyph or a run of identical glyphs) at the current level.
   * @param {{name: string, visible: boolean, shown: string, count: number, changed: boolean}} run - tile data.
   * @returns {string} HTML.
   */
  function tileHtml(run) {
    try {
      const info = describeGlyph(run.name);
      const result = isResultGlyph(run.name);
      const classes = ["tile", run.visible ? "" : "hidden", result ? "result" : "", run.changed ? "changed" : ""].filter(Boolean).join(" ");
      const title = state.level >= LEVEL_NAMES_SHOWN ? `${run.name}: ${info.meaning}` : (KIND_WORDS[info.kind] ?? KIND_WORDS.other);
      let main = "";
      let sub = "";
      if (run.visible) {
        main = run.shown;
        sub = state.level >= LEVEL_NAMES_SHOWN ? run.name : "";
      } else if (state.level >= LEVEL_NAMES_SHOWN) {
        sub = run.name;
      } else {
        main = "·";
        sub = state.level === 0 ? "helper" : (KIND_WORDS[info.kind] ?? KIND_WORDS.other);
      }
      const count = run.count > 1 ? `<span class="ct">×${run.count}</span>` : "";
      const mainHtml = main === BLOCK ? pendingHtml() : escapeHtml(main);
      return `<div class="${classes}" title="${escapeHtml(title)}">${main ? `<span class="gl">${mainHtml}</span>` : ""}${sub ? `<span class="nm">${escapeHtml(sub)}</span>` : ""}${count}</div>`;
    } catch (error) {
      reportError("tileHtml", error);
      return "";
    }
  }

  /**
   * Render the pipeline step-through for the chosen example and step.
   * @returns {void}
   */
  function renderPipeline() {
    try {
      const example = DATA.pipe[state.pipeExample];
      const step = state.pipeStep;
      const current = expandStage(example.stages[step]);
      const previous = step > 0 ? expandStage(example.stages[step - 1]) : null;
      const changed = changedFlags(current, previous);
      const runs = [];
      current.forEach((glyph, index) => {
        const last = runs[runs.length - 1];
        if (last && last.name === glyph.name && last.visible === glyph.visible && last.changed === changed[index]) {
          last.count += 1;
        } else {
          runs.push({ name: glyph.name, visible: glyph.visible, shown: glyph.shown, count: 1, changed: changed[index] });
        }
      });
      byId("pipe-tiles").innerHTML = runs.map(tileHtml).join("");
      byId("pipe-seen").innerHTML = seenLineHtml(current);
      byId("pipe-strip").innerHTML = DATA.lookups.map((lookup, index) => {
        const classes = ["lk-pill", index < step - 1 ? "done" : "", index === step - 1 ? "now" : "", isNoop(state.pipeExample, index + 1) ? "noop" : ""].filter(Boolean).join(" ");
        return `<span class="${classes}">${escapeHtml(state.level <= LEVEL_KID ? FRIENDLY[lookup] : lookup)}</span>`;
      }).join("");
      const line = byId("pipe-line");
      if (step === 0) {
        line.textContent = STEP_ZERO[state.level];
      } else {
        const lookup = DATA.lookups[step - 1];
        const prefix = isNoop(state.pipeExample, step) ? NOOP_PREFIX[state.level] : "";
        line.innerHTML = `<span class="lk">${escapeHtml(state.level <= LEVEL_KID ? FRIENDLY[lookup] : lookup)}</span>${escapeHtml(prefix + stepText(lookup)).replaceAll(BLOCK, pendingHtml())}`;
      }
      const visibleCount = current.filter((glyph) => glyph.visible).length;
      const parts = [`<span>after <b>${step}</b> of 23 lookups</span>`, `<span><b>${formatNumber(current.length)}</b> glyphs, <b>${visibleCount}</b> drawn</span>`];
      if (step > 0 && state.level >= LEVEL_TECH) {
        const info = LOOKUP_INFO[DATA.lookups[step - 1]];
        parts.push(`<span>Type <b>${escapeHtml(info[0])}</b>${info[1] ? `, ${escapeHtml(info[1])}` : ""}; ${info[2]} rule${info[2] === 1 ? "" : "s"}</span>`);
      }
      byId("pipe-readout").innerHTML = parts.join("");
      const slider = byId("pipe-step");
      slider.value = String(step);
      slider.setAttribute("aria-valuetext", step === 0 ? "input, no lookup yet" : `after ${DATA.lookups[step - 1]}`);
      document.querySelectorAll("#pipe-chips .chip").forEach((chip) => chip.setAttribute(ATTR_PRESSED, String(chip.dataset.example === state.pipeExample)));
    } catch (error) {
      reportError("renderPipeline", error);
    }
  }

  /**
   * Draw the example chips of the pipeline.
   * @returns {void}
   */
  function renderPipeChips() {
    try {
      byId("pipe-chips").innerHTML = Object.keys(DATA.pipe).map((example, index) => `<button class="chip" type="button" id="pipe-ex-${index}" data-example="${escapeHtml(example)}" ${ATTR_PRESSED}="false">${escapeHtml(example)}</button>`).join("");
    } catch (error) {
      reportError("renderPipeChips", error);
    }
  }

  /**
   * Stop the pipeline autoplay.
   * @returns {void}
   */
  function stopPipePlay() {
    try {
      if (state.pipeTimer) {
        window.clearInterval(state.pipeTimer);
        state.pipeTimer = 0;
      }
      const button = byId("pipe-play");
      if (button) {
        button.textContent = PLAY_LABEL;
      }
    } catch (error) {
      reportError("stopPipePlay", error);
    }
  }

  /**
   * Move the pipeline to a step.
   * @param {number} step - stage index 0..23.
   * @returns {void}
   */
  function setPipeStep(step) {
    try {
      state.pipeStep = Math.max(0, Math.min(DATA.lookups.length, step));
      renderPipeline();
    } catch (error) {
      reportError("setPipeStep", error);
    }
  }

  /**
   * Advance the autoplay by one step, stopping at the end.
   * @returns {void}
   */
  function pipeTick() {
    try {
      if (state.pipeStep >= DATA.lookups.length) {
        stopPipePlay();
        return;
      }
      setPipeStep(state.pipeStep + 1);
    } catch (error) {
      reportError("pipeTick", error);
    }
  }

  /**
   * Toggle the pipeline autoplay.
   * @returns {void}
   */
  function onPipePlay() {
    try {
      if (state.pipeTimer) {
        stopPipePlay();
        return;
      }
      if (REDUCED_MOTION) {
        setPipeStep(DATA.lookups.length);
        return;
      }
      if (state.pipeStep >= DATA.lookups.length) {
        setPipeStep(0);
      }
      state.pipeTimer = window.setInterval(pipeTick, 1100);
      byId("pipe-play").textContent = PAUSE_LABEL;
    } catch (error) {
      reportError("onPipePlay", error);
    }
  }

  /**
   * Handle clicks on the pipeline example chips.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onPipeChip(event) {
    try {
      const chip = event.target.closest?.("[data-example]");
      if (!chip) {
        return;
      }
      state.pipeExample = chip.dataset.example;
      renderPipeline();
    } catch (error) {
      reportError("onPipeChip", error);
    }
  }

  /* ---------- section 4: rods ---------- */

  /**
   * Decode a rod glyph name into a display state.
   * @param {string} name - internal glyph name.
   * @returns {{state: string, value: number, carry: number}} rod state.
   */
  function decodeRod(name) {
    try {
      const signed = (text) => (text === "0" ? 0 : (text.startsWith("n") ? -1 : 1) * Number(text.slice(1)));
      let match = /^rv(p\d+|n\d+|0)_[LX]$/.exec(name);
      if (match) {
        return { state: "sum", value: signed(match[1]), carry: 0 };
      }
      match = /^ne(p\d+|n\d+|0)_(p\d+|n\d+|0)$/.exec(name);
      if (match) {
        return { state: "digit", value: signed(match[1]), carry: signed(match[2]) };
      }
      match = /^sg(p\d+|n\d+|0)[PM]$/.exec(name);
      if (match) {
        return { state: "digit", value: signed(match[1]), carry: 0 };
      }
      match = /^r[sn](\d)_\d$/.exec(name);
      if (match) {
        return { state: "digit", value: Number(match[1]), carry: 0 };
      }
      match = /^h(\d)$/.exec(name);
      if (match) {
        return { state: "hidden", value: Number(match[1]), carry: 0 };
      }
      match = /^hs(\d)$/.exec(name);
      if (match) {
        return { state: "sealed", value: Number(match[1]), carry: 0 };
      }
      match = /^res(\d)$/.exec(name);
      if (match) {
        return { state: "visible", value: Number(match[1]), carry: 0 };
      }
      if (name === "bq") {
        return { state: "blank", value: 0, carry: 0 };
      }
      return { state: "empty", value: 0, carry: 0 };
    } catch (error) {
      reportError("decodeRod", error);
      return { state: "empty", value: 0, carry: 0 };
    }
  }

  /**
   * Return the five displayed rod names (ten thousands … ones) of a pipeline stage of 129+871=.
   * @param {number} stageIndex - stage index k.
   * @returns {string[]} rod names, left to right.
   */
  function rodNames(stageIndex) {
    try {
      const glyphs = expandStage(DATA.pipe[RODS_EXAMPLE].stages[stageIndex]);
      const equalIndex = glyphs.findIndex((glyph) => /^eq(C|Done)$/.test(glyph.name));
      const names = [];
      for (let rod = RODS_COUNT - 1; rod >= 0; rod -= 1) {
        names.push(glyphs[equalIndex + ROD_ONES_OFFSET - rod]?.name ?? "");
      }
      return names;
    } catch (error) {
      reportError("rodNames", error);
      return [];
    }
  }

  /**
   * SVG for one soroban bead.
   * @param {number} centerX - bead centre x.
   * @param {number} top - bead top y.
   * @param {string} style - inline style (fill, stroke).
   * @param {number} halfWidth - half the bead's width.
   * @returns {string} SVG markup.
   */
  function beadSvg(centerX, top, style, halfWidth) {
    try {
      const inner = Math.round(halfWidth * 0.42);
      const points = [[centerX - halfWidth, top + 11], [centerX - inner, top], [centerX + inner, top], [centerX + halfWidth, top + 11], [centerX + inner, top + 22], [centerX - inner, top + 22]];
      return `<polygon points="${points.map((point) => point.join(",")).join(" ")}" style="${style}"/>`;
    } catch (error) {
      reportError("beadSvg", error);
      return "";
    }
  }

  /**
   * SVG for one rod with its beads, value label and the glyph it puts on screen.
   * @param {number} centerX - rod centre x.
   * @param {{state: string, value: number}} rod - decoded rod.
   * @param {number} place - place index (0 ones … 4 ten thousands).
   * @param {number} halfWidth - half a bead's width.
   * @returns {string} SVG markup.
   */
  function rodSvg(centerX, rod, place, halfWidth) {
    try {
      const top = 46;
      const beam = 124;
      const bottom = 264;
      const live = rod.state === "sum" || rod.state === "digit" || rod.state === "hidden" || rod.state === "sealed" || rod.state === "visible";
      const shownValue = Math.max(0, Math.min(9, Math.abs(rod.value)));
      const heaven = live && shownValue >= 5;
      const earth = live ? shownValue % 5 : 0;
      const overfull = rod.state === "sum" && Math.abs(rod.value) > 9;
      let activeFill = "fill:var(--ink);stroke:var(--ink)";
      if (rod.state === "visible") {
        activeFill = "fill:var(--accent);stroke:var(--accent)";
      } else if (rod.state === "hidden" || rod.state === "sealed") {
        activeFill = "fill:var(--faint);stroke:var(--faint);stroke-dasharray:3 2";
      }
      const idle = "fill:var(--panel);stroke:var(--faint);stroke-width:1.2";
      const parts = [];
      parts.push(`<line x1="${centerX}" y1="${top}" x2="${centerX}" y2="${bottom}" style="stroke:var(--ink);stroke-width:2${live ? "" : ";stroke-dasharray:4 4;opacity:.5"}"/>`);
      parts.push(beadSvg(centerX, heaven ? beam - 24 : top + 2, heaven ? activeFill : idle, halfWidth));
      for (let bead = 0; bead < 4; bead += 1) {
        const active = bead < earth;
        const position = active ? beam + 2 + bead * 23 : bottom - 23 * (4 - bead);
        parts.push(beadSvg(centerX, position, active ? activeFill : idle, halfWidth));
      }
      let label = "";
      if (rod.state === "sum" || rod.state === "digit") {
        label = String(rod.value);
      } else if (rod.state === "hidden" || rod.state === "sealed" || rod.state === "visible") {
        label = String(rod.value);
      } else if (rod.state === "blank") {
        label = "blank";
      } else {
        label = "empty";
      }
      const labelStyle = overfull ? "fill:var(--accent);font-weight:600" : (live ? "fill:var(--ink)" : "fill:var(--faint)");
      parts.push(`<text x="${centerX}" y="30" text-anchor="middle" style="${labelStyle};font-size:${live ? 22 : 14}px">${escapeHtml(label)}</text>`);
      if (overfull) {
        parts.push(`<text x="${centerX}" y="288" text-anchor="middle" style="fill:var(--accent);font-size:13px">too full</text>`);
      }
      let screen = "";
      if (rod.state === "sealed") {
        screen = pendingSvgGroup(centerX - 8, 284, 1.6);
      } else if (rod.state === "visible") {
        screen = `<text x="${centerX}" y="306" text-anchor="middle" style="fill:var(--accent);font-size:26px;text-decoration:underline">${rod.value}</text>`;
      }
      parts.push(screen);
      parts.push(`<text x="${centerX}" y="326" text-anchor="middle" style="fill:var(--muted);font-size:13px">${ROD_PLACE[place]}</text>`);
      return parts.join("");
    } catch (error) {
      reportError("rodSvg", error);
      return "";
    }
  }

  /**
   * Render the rods of the selected stage (and, during the carry animation, how far it has got).
   * @returns {void}
   */
  function renderRods() {
    try {
      const svg = byId("rods-svg");
      if (!svg) {
        return;
      }
      const stage = RODS_STAGES[state.rodsStage];
      let names = rodNames(stage.k);
      if (stage.lookup === "NORMALIZE" && state.rodsNormalized >= 0) {
        const before = rodNames(RODS_BEFORE_NORMALIZE);
        names = names.map((name, index) => (RODS_COUNT - 1 - index < state.rodsNormalized ? name : before[index]));
      }
      const rods = names.map(decodeRod);
      const available = svg.parentElement?.clientWidth ?? RODS_MAX_WIDTH;
      state.rodsWidth = available;
      const width = Math.round(Math.max(RODS_MIN_WIDTH, Math.min(RODS_MAX_WIDTH, available)));
      const spacing = (width - 20) / RODS_COUNT;
      const startX = 10 + spacing / 2;
      const halfWidth = Math.min(27, Math.floor(spacing * 0.42));
      svg.setAttribute("viewBox", `0 0 ${width} ${RODS_HEIGHT}`);
      const parts = [`<desc id="rods-desc">Five result rods of 129+871= after ${escapeHtml(stage.lookup)}.</desc>`];
      parts.push(`<line x1="10" y1="124" x2="${width - 10}" y2="124" style="stroke:var(--ink);stroke-width:5"/>`);
      parts.push(`<rect x="10" y="44" width="${width - 20}" height="222" rx="3" style="fill:none;stroke:var(--ink);stroke-width:2"/>`);
      rods.forEach((rod, index) => {
        parts.push(rodSvg(startX + index * spacing, rod, RODS_COUNT - 1 - index, halfWidth));
      });
      rods.forEach((rod, index) => {
        if (rod.state === "digit" && rod.carry !== 0 && index > 0) {
          const fromX = startX + index * spacing - 12;
          const toX = startX + (index - 1) * spacing + 16;
          parts.push(`<path d="M${fromX} 92 Q${(fromX + toX) / 2} 70 ${toX} 92" style="fill:none;stroke:var(--accent);stroke-width:2.5"/>`);
          parts.push(`<path d="M${toX} 92 l9 -2 l-5 -7 z" style="fill:var(--accent)"/>`);
          parts.push(`<text x="${(fromX + toX) / 2}" y="68" text-anchor="middle" style="fill:var(--accent);font-size:15px;font-weight:600">${rod.carry > 0 ? "+" : ""}${rod.carry}</text>`);
        }
      });
      svg.innerHTML = parts.join("");
      const readout = byId("rods-readout");
      if (readout) {
        const lookupIndex = DATA.lookups.indexOf(stage.lookup) + 1;
        const nameText = state.level >= LEVEL_NAMES_SHOWN ? ` · ${names.join(" ")}` : "";
        readout.innerHTML = `<span>after <b>${escapeHtml(stage.lookup)}</b> (lookup ${lookupIndex} of 23)${escapeHtml(nameText)}</span>`;
      }
      document.querySelectorAll("#rods-stages input").forEach((input, index) => {
        input.checked = index === state.rodsStage;
      });
    } catch (error) {
      reportError("renderRods", error);
    }
  }

  /**
   * Draw the rod stage radios.
   * @returns {void}
   */
  function renderRodStages() {
    try {
      byId("rods-stages").innerHTML = RODS_STAGES.map((stage, index) => `<input type="radio" name="rods-stage" id="rods-stage-${index}" value="${index}"${index === state.rodsStage ? " checked" : ""}><label for="rods-stage-${index}">${escapeHtml(stage.label)}</label>`).join("");
    } catch (error) {
      reportError("renderRodStages", error);
    }
  }

  /**
   * Stop the rod animation.
   * @returns {void}
   */
  function stopRods() {
    try {
      if (state.rodsTimer) {
        window.clearTimeout(state.rodsTimer);
        state.rodsTimer = 0;
      }
      state.rodsNormalized = -1;
    } catch (error) {
      reportError("stopRods", error);
    }
  }

  /**
   * Handle the rod stage radios.
   * @param {Event} event - change event.
   * @returns {void}
   */
  function onRodStage(event) {
    try {
      stopRods();
      state.rodsStage = Number(event.target.value) || 0;
      renderRods();
    } catch (error) {
      reportError("onRodStage", error);
    }
  }

  /**
   * Play the rods: read, add, carry one rod at a time from the right, then seal and reveal.
   * @returns {void}
   */
  function onRodsPlay() {
    try {
      stopRods();
      const normalizeIndex = RODS_STAGES.findIndex((stage) => stage.lookup === "NORMALIZE");
      const sequence = [];
      for (let index = 0; index < normalizeIndex; index += 1) {
        sequence.push({ stage: index, normalized: -1 });
      }
      for (let rod = 0; rod <= RODS_COUNT; rod += 1) {
        sequence.push({ stage: normalizeIndex, normalized: rod });
      }
      for (let index = normalizeIndex + 1; index < RODS_STAGES.length; index += 1) {
        sequence.push({ stage: index, normalized: -1 });
      }
      if (REDUCED_MOTION) {
        state.rodsStage = RODS_STAGES.length - 1;
        renderRods();
        return;
      }
      let position = 0;
      const advance = () => {
        try {
          const frame = sequence[position];
          state.rodsStage = frame.stage;
          state.rodsNormalized = frame.normalized;
          renderRods();
          position += 1;
          state.rodsTimer = position < sequence.length ? window.setTimeout(advance, frame.normalized >= 0 ? 750 : 1000) : 0;
          if (position >= sequence.length) {
            state.rodsNormalized = -1;
          }
        } catch (error) {
          reportError("onRodsPlay.advance", error);
        }
      };
      advance();
    } catch (error) {
      reportError("onRodsPlay", error);
    }
  }

  /* ---------- section 5: grid ---------- */

  /**
   * Decode a grid cell or product rod glyph.
   * @param {string} name - internal glyph name.
   * @returns {{cls: string, html: string}} cell classes and inner HTML.
   */
  function gridCell(name) {
    try {
      let match = /^xb(?:Lb|Lt|Mb|Mt|T|U)(\d)$/.exec(name);
      if (match) {
        return { cls: "", html: `<span class="v">·</span><span class="s">×${match[1]}</span>` };
      }
      match = /^xf[RQP]_(\d)_(\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">${match[1]}×${match[2]}</span>` };
      }
      match = /^xs[RQP]_(\d)_(\d)$/.exec(name);
      if (match) {
        const high = match[2] !== "0" ? `<span class="hi">${match[2]}</span>` : "";
        return { cls: "on", html: `<span class="v">${high}${match[1]}</span>` };
      }
      match = /^xc_(\d)_(\d)_(\d)$/.exec(name);
      if (match) {
        return { cls: "on fin", html: `<span class="v">${match[1]}</span>${match[2] !== "0" ? `<span class="s">carry ${match[2]}</span>` : ""}` };
      }
      match = /^xr(\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">${match[1]}</span>` };
      }
      match = /^h(\d)$/.exec(name);
      if (match) {
        return { cls: "", html: `<span class="v">${match[1]}</span><span class="s">hidden</span>` };
      }
      match = /^hs(\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">${pendingHtml()}</span>` };
      }
      match = /^res(\d)$/.exec(name);
      if (match) {
        return { cls: "vis", html: `<span class="v">${match[1]}</span>` };
      }
      if (name === "bq") {
        return { cls: "empty", html: `<span class="s">·</span>` };
      }
      return { cls: "empty", html: "" };
    } catch (error) {
      reportError("gridCell", error);
      return { cls: "", html: "" };
    }
  }

  /**
   * Render the multiplication grid of the chosen product and stage.
   * @returns {void}
   */
  function renderGrid() {
    try {
      const view = byId("grid-view");
      if (!view) {
        return;
      }
      const stage = GRID_STAGES[state.gridStage];
      const names = DATA.grid[state.gridExample][String(stage.k)];
      const previousStage = state.gridStage > 0 ? GRID_STAGES[state.gridStage - 1] : null;
      const previous = previousStage ? DATA.grid[state.gridExample][String(previousStage.k)] : null;
      const columns = GRID_COLUMNS[state.gridExample];
      const heads = [];
      names.forEach((name, index) => {
        if (/^bx[LMTU]\d$/.test(name)) {
          heads.push(index);
        }
      });
      const rowCount = heads.length;
      const showNames = state.level >= LEVEL_TECH;
      const cellHtml = (index) => {
        const name = names[index];
        const decoded = gridCell(name);
        const changed = previous && previous[index] !== name ? " changed" : "";
        const nameLine = showNames ? `<span class="s">${escapeHtml(name)}</span>` : "";
        return `<div class="mc ${decoded.cls}${changed}" title="${escapeHtml(`${name}: ${describeGlyph(name).meaning}`)}">${decoded.html}${nameLine}</div>`;
      };
      const parts = [`<div></div>`];
      for (let column = columns - 1; column >= 0; column -= 1) {
        parts.push(`<div class="hd">${state.level <= LEVEL_KID ? (column === 0 ? "ones" : "") : `<span class="long">col </span>${column}`}</div>`);
      }
      for (let row = 0; row < rowCount; row += 1) {
        const head = heads[rowCount - 1 - row];
        const digit = names[head].slice(-1);
        parts.push(`<div class="rl">${state.level <= LEVEL_KID ? `× ${digit}` : `<span class="long">row ${row} · </span>×${digit}`}</div>`);
        for (let column = columns - 1; column >= 0; column -= 1) {
          const cellIndex = column - row;
          parts.push(cellIndex >= 0 && cellIndex < GRID_CELLS ? cellHtml(head + 1 + (GRID_CELLS - 1 - cellIndex)) : `<div></div>`);
        }
      }
      parts.push(`<div class="sep"></div>`);
      parts.push(`<div class="rl">${state.level <= LEVEL_KID ? "answer" : "rods"}</div>`);
      for (let column = columns - 1; column >= 0; column -= 1) {
        parts.push(cellHtml(names.length - 1 - column));
      }
      view.style.gridTemplateColumns = `auto repeat(${columns}, minmax(${showNames ? 64 : 36}px, 1fr))`;
      view.innerHTML = parts.join("");
      const line = byId("grid-line");
      const lookupIndex = DATA.lookups.indexOf(stage.lookup) + 1;
      line.innerHTML = `<span class="lk">${escapeHtml(state.level <= LEVEL_KID ? FRIENDLY[stage.lookup] : stage.lookup)}</span>${escapeHtml(state.level <= LEVEL_KID ? stage.simple : `${stage.tech} (lookup ${lookupIndex} of 23)`)}`;
      const slider = byId("grid-step");
      slider.value = String(state.gridStage);
      slider.setAttribute("aria-valuetext", stage.lookup);
      document.querySelectorAll("#grid-chips .chip").forEach((chip) => chip.setAttribute(ATTR_PRESSED, String(chip.dataset.example === state.gridExample)));
    } catch (error) {
      reportError("renderGrid", error);
    }
  }

  /**
   * Draw the product chips of the grid section.
   * @returns {void}
   */
  function renderGridChips() {
    try {
      byId("grid-chips").innerHTML = GRID_EXAMPLES.map((example, index) => `<button class="chip" type="button" id="grid-ex-${index}" data-example="${escapeHtml(example)}" ${ATTR_PRESSED}="false">${escapeHtml(example)}</button>`).join("");
    } catch (error) {
      reportError("renderGridChips", error);
    }
  }

  /**
   * Handle the grid product chips.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onGridChip(event) {
    try {
      const chip = event.target.closest?.("[data-example]");
      if (!chip) {
        return;
      }
      state.gridExample = chip.dataset.example;
      renderGrid();
    } catch (error) {
      reportError("onGridChip", error);
    }
  }

  /**
   * Move the grid to a stage.
   * @param {number} stage - index into GRID_STAGES.
   * @returns {void}
   */
  function setGridStage(stage) {
    try {
      state.gridStage = Math.max(0, Math.min(GRID_STAGES.length - 1, stage));
      renderGrid();
    } catch (error) {
      reportError("setGridStage", error);
    }
  }

  /* ---------- section 6: abort ---------- */

  /**
   * Return the abort record of the selected version and line.
   * @returns {object} record with cost, prefix, totals and runs.
   */
  function abortInfo() {
    try {
      return DATA.abort[state.abortVersion][state.abortLine];
    } catch (error) {
      reportError("abortInfo", error);
      return null;
    }
  }

  /**
   * Render a line as seen, splitting each expression into typed text and drawn result.
   * @param {string} typed - input line.
   * @param {string} seen - visible line.
   * @returns {string} HTML.
   */
  function seenAgainstTyped(typed, seen) {
    try {
      const typedTokens = typed.split(" ");
      const seenTokens = seen.split(" ");
      return seenTokens.map((token, index) => {
        const base = typedTokens[index] ?? "";
        if (!token.startsWith(base)) {
          return escapeHtml(token);
        }
        const extra = token.slice(base.length);
        const extraHtml = Array.from(extra).map((character) => (character === BLOCK ? pendingHtml() : `<span class="res">${escapeHtml(character)}</span>`)).join("");
        return escapeHtml(base) + extraHtml;
      }).join(" ");
    } catch (error) {
      reportError("seenAgainstTyped", error);
      return escapeHtml(seen);
    }
  }

  /**
   * Pick the default stop for a sweep: the first pending REVEAL stop if any, else the full budget.
   * @param {Array} runs - abort runs.
   * @returns {number} run index.
   */
  function defaultAbortRun(runs) {
    try {
      const pending = runs.findIndex((run) => run[2] === "REVEAL" && run[3] === "pending");
      if (pending >= 0) {
        return pending;
      }
      const partial = runs.findIndex((run) => run[3] === "partial");
      return partial >= 0 ? partial : runs.length - 1;
    } catch (error) {
      reportError("defaultAbortRun", error);
      return 0;
    }
  }

  /**
   * Render the abort sweep view for the selected engine, line and stop.
   * @returns {void}
   */
  function renderAbort() {
    try {
      const info = abortInfo();
      if (!info) {
        return;
      }
      const runs = info.runs;
      const slider = byId("abort-run");
      slider.max = String(runs.length);
      state.abortRun = Math.max(0, Math.min(runs.length, state.abortRun));
      slider.value = String(state.abortRun);
      const full = state.abortRun >= runs.length;
      const run = full ? null : runs[state.abortRun];
      const seen = full ? ABORT_FULL[state.abortLine] : run[4];
      const outcome = full ? "correct" : run[3];
      const lookup = full ? "" : run[2];
      const prefix = info.prefix;
      byId("abort-ribbon").innerHTML = DATA.lookups.map((name, index) => {
        const cost = prefix[index + 1] - prefix[index];
        if (cost <= 0) {
          return "";
        }
        const classes = [full || prefix[index + 1] <= run[0] ? "past" : "", !full && name === lookup ? "now" : ""].filter(Boolean).join(" ");
        return `<span class="${classes}" style="flex-grow:${cost}" title="${escapeHtml(`${name}: ${formatNumber(cost)} ops`)}"></span>`;
      }).join("");
      byId("abort-cost").textContent = `${formatNumber(info.cost)} ops in all`;
      byId("abort-seen").innerHTML = seenAgainstTyped(state.abortLine, seen);
      const budget = full ? "no limit" : (run[0] === run[1] ? `budget ${formatNumber(run[0])} ops` : `budgets ${formatNumber(run[0])}–${formatNumber(run[1])} ops`);
      const where = full ? "shaping finished" : `stopped inside <b>${escapeHtml(lookup)}</b>`;
      const measured = full ? "" : `<span>${formatNumber(run[5])} shaping${run[5] === 1 ? "" : "s"} measured</span>`;
      byId("abort-readout").innerHTML = `<span class="outcome ${escapeHtml(outcome)}">${escapeHtml(OUTCOME_NAMES[outcome] ?? outcome)}</span><span>${where}</span><span>${budget}</span>${measured}`;
      slider.setAttribute("aria-valuetext", full ? "no limit, correct" : `${lookup}, ${OUTCOME_NAMES[outcome] ?? outcome}`);
      const totals = info.totals;
      const totalCount = OUTCOME_ORDER.reduce((sum, key) => sum + (totals[key] ?? 0), 0);
      byId("abort-stack").innerHTML = OUTCOME_ORDER.map((key) => (totals[key] ? `<span class="k-${key}" style="flex-grow:${totals[key]}"></span>` : "")).join("");
      byId("abort-keys").innerHTML = OUTCOME_ORDER.map((key) => `<span><i class="k-${key}"></i>${escapeHtml(OUTCOME_NAMES[key])}${key === "pending" ? ` ${pendingHtml()}` : ""} ${formatNumber(totals[key] ?? 0)}</span>`).join("") + `<span>${formatNumber(totalCount)} budgets tried${info.exhaustive ? " (every budget)" : " (sampled; every one in SEAL and REVEAL)"}</span>`;
      document.querySelectorAll("#abort-versions input").forEach((input) => {
        input.checked = input.value === state.abortVersion;
      });
      document.querySelectorAll("#abort-lines .chip").forEach((chip) => chip.setAttribute(ATTR_PRESSED, String(chip.dataset.line === state.abortLine)));
    } catch (error) {
      reportError("renderAbort", error);
    }
  }

  /**
   * Draw the engine radios and line chips of the abort section.
   * @returns {void}
   */
  function renderAbortControls() {
    try {
      byId("abort-versions").innerHTML = Object.keys(DATA.abort).map((version, index) => `<input type="radio" name="abort-version" id="abort-v-${index}" value="${escapeHtml(version)}"${version === state.abortVersion ? " checked" : ""}><label for="abort-v-${index}">HarfBuzz ${escapeHtml(version)}</label>`).join("");
      byId("abort-lines").innerHTML = Object.keys(DATA.abort[state.abortVersion]).map((line, index) => `<button class="chip" type="button" id="abort-line-${index}" data-line="${escapeHtml(line)}" ${ATTR_PRESSED}="false">${escapeHtml(line)}</button>`).join("");
    } catch (error) {
      reportError("renderAbortControls", error);
    }
  }

  /**
   * Reset the stop to the default after a change of engine or line.
   * @returns {void}
   */
  function resetAbortRun() {
    try {
      state.abortRun = defaultAbortRun(abortInfo().runs);
      renderAbort();
    } catch (error) {
      reportError("resetAbortRun", error);
    }
  }

  /**
   * Handle the engine radios.
   * @param {Event} event - change event.
   * @returns {void}
   */
  function onAbortVersion(event) {
    try {
      state.abortVersion = event.target.value;
      resetAbortRun();
    } catch (error) {
      reportError("onAbortVersion", error);
    }
  }

  /**
   * Handle the line chips.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onAbortLine(event) {
    try {
      const chip = event.target.closest?.("[data-line]");
      if (!chip) {
        return;
      }
      state.abortLine = chip.dataset.line;
      resetAbortRun();
    } catch (error) {
      reportError("onAbortLine", error);
    }
  }

  /**
   * Move the abort stop.
   * @param {number} run - run index (runs.length = no limit).
   * @returns {void}
   */
  function setAbortRun(run) {
    try {
      state.abortRun = run;
      renderAbort();
    } catch (error) {
      reportError("setAbortRun", error);
    }
  }

  /* ---------- section 7: guards ---------- */

  /**
   * Return the misread category of a gallery entry.
   * @param {{input: string, note: string, era: string}} entry - gallery entry.
   * @returns {string} category key.
   */
  function guardKind(entry) {
    try {
      if (entry.era === "v1") {
        return GUARD_V1_KIND[entry.input] ?? "format";
      }
      if (entry.note.startsWith("RT4-A10") || entry.note.startsWith("RT4-A2") || entry.note.startsWith("RT4-A3")) {
        return "written";
      }
      if (entry.note.startsWith("RT4-A4") || entry.note.startsWith("RT4-A9")) {
        return "lookalike";
      }
      return "spaces";
    } catch (error) {
      reportError("guardKind", error);
      return "spaces";
    }
  }

  /**
   * Show spaces in a typed or decoded line as a faint open-box sign.
   * @param {string} text - text.
   * @returns {string} HTML.
   */
  function markSpaces(text) {
    try {
      return escapeHtml(text).replaceAll(" ", `<span style="color:var(--faint)">␣</span>`);
    } catch (error) {
      reportError("markSpaces", error);
      return "";
    }
  }

  /**
   * Render what an older font drew, with the inserted (wrong) part struck through.
   * @param {string} typed - input line.
   * @param {string} before - older font's visible line.
   * @returns {string} HTML.
   */
  function beforeHtml(typed, before) {
    try {
      const typedChars = Array.from(typed);
      const beforeChars = Array.from(before);
      const pieces = [];
      let typedIndex = 0;
      beforeChars.forEach((character) => {
        const inserted = !(typedIndex < typedChars.length && typedChars[typedIndex] === character);
        if (!inserted) {
          typedIndex += 1;
        }
        const last = pieces[pieces.length - 1];
        if (last && last.inserted === inserted) {
          last.text += character;
        } else {
          pieces.push({ inserted, text: character });
        }
      });
      return pieces.map((piece) => (piece.inserted ? `<span class="bad">${escapeHtml(piece.text)}</span>` : markSpaces(piece.text))).join("");
    } catch (error) {
      reportError("beforeHtml", error);
      return escapeHtml(before);
    }
  }

  /**
   * Render the misread gallery for the chosen filter.
   * @returns {void}
   */
  function renderGuards() {
    try {
      byId("guard-filters").innerHTML = GUARD_FILTERS.map((filter, index) => `<button class="chip" type="button" id="guard-f-${index}" data-filter="${filter[0]}" ${ATTR_PRESSED}="${filter[0] === state.guardFilter}" style="font-family:var(--sans)">${escapeHtml(filter[1])}</button>`).join("");
      const rows = DATA.gallery.filter((entry) => state.guardFilter === "all" || guardKind(entry) === state.guardFilter);
      setHtmlIfChanged(byId("guard-rows"), rows.map((entry) => `<tr><td data-label="typed"><div class="in">${markSpaces(entry.input)}</div><div class="why">${escapeHtml(GUARD_KIND_LABEL[guardKind(entry)])}</div></td><td data-label="older font drew"><div class="was">${beforeHtml(entry.input, entry.before)}</div><div class="why">${entry.era === "v1" ? "v1 control font" : "pre-D50 font"}</div></td><td data-label="this font, live"><span class="now" dir="ltr">${escapeHtml(entry.input)}</span></td></tr>`).join(""));
    } catch (error) {
      reportError("renderGuards", error);
    }
  }

  /**
   * Render the live dates and phone numbers row.
   * @returns {void}
   */
  function renderGuardLive() {
    try {
      const cases = state.level >= LEVEL_D54_CASES ? GUARD_LIVE.concat(GUARD_LIVE_D54) : GUARD_LIVE;
      setHtmlIfChanged(byId("guard-live"), cases.map((item) => `<figure><div class="drawn" dir="ltr" style="font-size:28px">${escapeHtml(item[0])}</div><figcaption>${escapeHtml(item[1])}</figcaption></figure>`).join(""));
    } catch (error) {
      reportError("renderGuardLive", error);
    }
  }

  /**
   * Handle the gallery filter chips.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onGuardFilter(event) {
    try {
      const chip = event.target.closest?.("[data-filter]");
      if (!chip) {
        return;
      }
      state.guardFilter = chip.dataset.filter;
      renderGuards();
      byId(chip.id)?.focus({ preventScroll: true });
    } catch (error) {
      reportError("onGuardFilter", error);
    }
  }

  /* ---------- section 8: proof ---------- */

  /**
   * Render the verification figures and charts for the chosen font.
   * @returns {void}
   */
  function renderProof() {
    try {
      const font = state.proofFont;
      byId("proof-figs").innerHTML = PROOF_FIGS.map((fig) => `<div class="fig"><div class="num">${escapeHtml(fig.num[font])}</div><div class="lbl">${escapeHtml(fig.label)}</div><div class="src">${escapeHtml(fig.src)}</div></div>`).join("");
      byId("proof-chart").innerHTML = PROOF_CHART.map((row) => {
        const counts = row.data[font];
        const total = counts.reduce((sum, value) => sum + value, 0);
        const bars = counts.map((value, index) => (value ? `<span class="k-${PROOF_CHART_KEYS[index]}" style="flex-grow:${value}" title="${escapeHtml(`${OUTCOME_NAMES[PROOF_CHART_KEYS[index]]}: ${formatNumber(value)}`)}"></span>` : "")).join("");
        return `<div class="chart-row"><div><div class="nm">${escapeHtml(row.name)}</div><div class="sub">${escapeHtml(row.sub)} · ${formatNumber(total)} aborts · <b>${formatNumber(counts[4])} wrong</b></div></div><div class="stack">${bars}</div></div>`;
      }).join("");
      byId("proof-keys").innerHTML = PROOF_CHART_KEYS.map((key) => `<span><i class="k-${key}"></i>${escapeHtml(OUTCOME_NAMES[key])}${key === "pending" ? ` ${pendingHtml()}` : ""}</span>`).join("");
      byId("proof-coverage").innerHTML = `<span class="k-correct" style="flex-grow:13663"></span><span class="k-unreach" style="flex-grow:3113"></span>`;
      byId("proof-coverage-keys").innerHTML = `<span><i class="k-correct"></i>observed in tests 13,663</span><span><i class="k-unreach"></i>proven unreachable 3,113</span><span>of 16,776 defined mappings; reachable coverage 100%</span>`;
    } catch (error) {
      reportError("renderProof", error);
    }
  }

  /**
   * Handle the Regular / Strict switch of the figures.
   * @param {Event} event - change event.
   * @returns {void}
   */
  function onProofFont(event) {
    try {
      state.proofFont = Number(event.target.value) || 0;
      renderProof();
    } catch (error) {
      reportError("onProofFont", error);
    }
  }

  /* ---------- section 9: run split ---------- */

  /**
   * Render the run-split demo: one text node, or a size change that makes the browser split the run.
   * @returns {void}
   */
  function renderSplit() {
    try {
      const line = byId("split-line");
      if (!line) {
        return;
      }
      const split = byId("split-toggle")?.checked === true;
      const strict = byId("split-strict")?.checked === true;
      line.classList.toggle("strict", strict);
      line.classList.toggle("show-cut", split);
      line.textContent = "";
      if (split) {
        line.append(document.createTextNode("1"));
        const cut = document.createElement("span");
        cut.className = "cut";
        cut.textContent = "29+871=";
        line.append(cut);
      } else {
        line.append(document.createTextNode("129+871="));
      }
    } catch (error) {
      reportError("renderSplit", error);
    }
  }

  /**
   * Draw the division examples live in the real font; the ss02 box switches the font's remainder form on.
   * @returns {void}
   */
  function renderDivide() {
    try {
      const holder = byId("divide-live");
      if (!holder) {
        return;
      }
      holder.classList.toggle("remform", byId("divide-ss02")?.checked === true);
      setHtmlIfChanged(holder, DIVIDE_EXAMPLES.map((item) => `<figure><div class="drawn" dir="ltr">${escapeHtml(item[0])}</div><figcaption>${escapeHtml(item[1])}</figcaption></figure>`).join(""));
    } catch (error) {
      reportError("renderDivide", error);
    }
  }

  /**
   * Stop every running animation.
   * @returns {void}
   */
  function stopAnimations() {
    try {
      stopPipePlay();
      stopRods();
    } catch (error) {
      reportError("stopAnimations", error);
    }
  }

  /**
   * Stop an animation when its section scrolls out of view, and all of them when the tab is hidden.
   * Animations only ever start from a click, so nothing runs while the reader is away.
   * @returns {void}
   */
  function watchAnimatedSections() {
    try {
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
          stopAnimations();
        }
      });
      if (!("IntersectionObserver" in window)) {
        return;
      }
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            return;
          }
          if (entry.target.id === "pipeline") {
            stopPipePlay();
          } else if (entry.target.id === "rods") {
            stopRods();
          }
        });
      });
      ANIMATED_SECTIONS.forEach((id) => {
        const section = byId(id);
        if (section) {
          observer.observe(section);
        }
      });
    } catch (error) {
      reportError("watchAnimatedSections", error);
    }
  }

  /* ---------- wiring ---------- */

  /**
   * Redraw the rods when the panel width changes (the SVG is drawn at its real pixel size).
   * @returns {void}
   */
  function onResize() {
    try {
      const width = byId("rods-svg")?.parentElement?.clientWidth ?? 0;
      if (width === state.rodsWidth) {
        return;
      }
      window.cancelAnimationFrame(state.resizeFrame ?? 0);
      state.resizeFrame = window.requestAnimationFrame(renderRods);
    } catch (error) {
      reportError("onResize", error);
    }
  }

  /**
   * Attach every event listener.
   * @returns {void}
   */
  function wire() {
    try {
      byId("level")?.addEventListener(EVENT_INPUT, onLevelInput);
      window.addEventListener("hashchange", onHashChange);
      byId("preset-chips")?.addEventListener(EVENT_CLICK, onPresetClick);
      document.querySelectorAll("input[name='font-choice'], #font-beads, #font-remform").forEach((input) => input.addEventListener(EVENT_CHANGE, applyHeroFont));
      document.querySelectorAll("input[name='shape-stage']").forEach((input) => input.addEventListener(EVENT_CHANGE, onShapeStage));
      byId("pipe-chips")?.addEventListener(EVENT_CLICK, onPipeChip);
      byId("pipe-step")?.addEventListener(EVENT_INPUT, (event) => { stopPipePlay(); setPipeStep(Number(event.target.value)); });
      byId("pipe-prev")?.addEventListener(EVENT_CLICK, () => { stopPipePlay(); setPipeStep(state.pipeStep - 1); });
      byId("pipe-next")?.addEventListener(EVENT_CLICK, () => { stopPipePlay(); setPipeStep(state.pipeStep + 1); });
      byId("pipe-play")?.addEventListener(EVENT_CLICK, onPipePlay);
      byId("rods-stages")?.addEventListener(EVENT_CHANGE, onRodStage);
      byId("rods-play")?.addEventListener(EVENT_CLICK, onRodsPlay);
      byId("grid-chips")?.addEventListener(EVENT_CLICK, onGridChip);
      byId("grid-step")?.addEventListener(EVENT_INPUT, (event) => setGridStage(Number(event.target.value)));
      byId("grid-prev")?.addEventListener(EVENT_CLICK, () => setGridStage(state.gridStage - 1));
      byId("grid-next")?.addEventListener(EVENT_CLICK, () => setGridStage(state.gridStage + 1));
      byId("abort-versions")?.addEventListener(EVENT_CHANGE, onAbortVersion);
      byId("abort-lines")?.addEventListener(EVENT_CLICK, onAbortLine);
      byId("abort-run")?.addEventListener(EVENT_INPUT, (event) => setAbortRun(Number(event.target.value)));
      byId("abort-prev")?.addEventListener(EVENT_CLICK, () => setAbortRun(Math.max(0, state.abortRun - 1)));
      byId("abort-next")?.addEventListener(EVENT_CLICK, () => setAbortRun(Math.min(abortInfo().runs.length, state.abortRun + 1)));
      byId("guard-filters")?.addEventListener(EVENT_CLICK, onGuardFilter);
      document.querySelectorAll("input[name='proof-font']").forEach((input) => input.addEventListener(EVENT_CHANGE, onProofFont));
      document.querySelectorAll("#split-toggle, input[name='split-font']").forEach((input) => input.addEventListener(EVENT_CHANGE, renderSplit));
      byId("divide-ss02")?.addEventListener(EVENT_CHANGE, renderDivide);
    } catch (error) {
      reportError("wire", error);
    }
  }

  /**
   * Build the page: controls, first render, level from the hash or storage.
   * @returns {void}
   */
  function init() {
    try {
      renderPresets();
      renderPipeChips();
      renderRodStages();
      renderGridChips();
      renderAbortControls();
      state.abortRun = defaultAbortRun(abortInfo().runs);
      renderGuards();
      renderGuardLive();
      renderProof();
      renderSplit();
      renderDivide();
      applyHeroFont();
      wire();
      watchAnimatedSections();
      document.fonts?.load?.('1em "GlyphCalc Strict"').catch((error) => reportError("fonts.load", error));
      window.addEventListener("resize", onResize);
      const fromHash = hashLevel();
      const level = fromHash ?? readStoredLevel() ?? DEFAULT_LEVEL;
      setLevel(level, false);
      if (fromHash !== null) {
        storeLevel(fromHash);
      }
    } catch (error) {
      reportError("init", error);
    }
  }

  init();
