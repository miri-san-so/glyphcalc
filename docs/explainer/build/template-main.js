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
    ["129+871=", ""], ["512*512=", ""], ["1000/37=", "two-digit divisor"], ["1000/123=", "three-digit divisor"], ["1/97=", "cut after 8 digits"], ["22/7=", "repeating digits"],
    ["17/5=", ""], ["1.5+2.25=", ""], ["Balance -3+5=", "space before a signed chain"], ["12-4+7=", ""],
    ["2024-12-23=", "left alone"], ["2+2=5", "written answer, left alone"]
  ];
  /* Font facts (version, WOFF2 bytes) and per-lookup type, flags and rule counts are generated from the font files. */
  const FONT_FACTS = DATA.fonts;
  const LOOKUP_INFO = DATA.lookupInfo;
  const LOOKUP_COUNT = DATA.lookups.length;
  const FRIENDLY = {
    GLUE: "hold hands", TAG: "name tags", CONFIRM: "check the start", PAD_OPERANDS: "line up the points",
    PAD: "build the rods", COPY_A: "copy (÷ only)", FETCH_1: "read number 1", FETCH_2: "read number 2",
    FETCH_3: "read number 3", FETCH_4: "read number 4", NORMALIZE: "carry", MUL_LOAD_A: "times: load number 1",
    MUL_B_OPEN: "times: open number 2", MUL_REG_READ: "times: read answer",
    LOCAL: "plus or minus", RIPPLE: "settle digits", REMAINDER: "fraction (÷ only)", ZEROS: "tidy zeros",
    SEAL: "seal", REVEAL: "reveal", REVEAL_EQ: "plain =", CLOSURE: "spare",
    EXPAND: "more rods?", UNHIDE: "unhide", FETCH_1L: "long read 1", FETCH_2L: "long read 2", FETCH_3L: "long read 3",
    FETCH_4L: "long read 4", KS_LOADB: "÷: load divisor", KS_LOADA: "÷: load number", KS_DELX: "÷: trim cells",
    KS_NLOAD: "÷: make cells", KS_LZ: "÷: leading zeros", KS_FIN: "÷: nothing left?", KS_DECIDE: "÷: decide",
    KS_STATUS: "÷: bar or cut", KS_SHOW: "÷: show digits", KS_DELM: "÷: finish"
  };
  /* Friendly names of the lookups that come in numbered families (a step for each place of a multiplication or division). */
  const FRIENDLY_FAMILIES = [
    [/^MUL_SHIFT_/, "times: move up"], [/^MUL_XB_/, "times: next digit"], [/^MUL_ACC_/, "times: add"],
    [/^KS_SLIDE/, "÷: slide"], [/^KS_RIPPLE/, "÷: try"], [/^KS_COMMIT/, "÷: take"], [/^KS_SNAP/, "÷: remember"], [/^KS_EQ/, "÷: repeat?"]
  ];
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
  const SHAPING_EXAMPLE = "12+30=";
  const COMPACT_INPUT_LIMIT = 16;
  /* Rod stages by lookup name; k (stages applied) is looked up in DATA.lookups, so a change of the lookup list moves them. */
  const RODS_STAGES = [
    { label: "Empty", lookup: "PAD" }, { label: "Read 871", lookup: "FETCH_1" },
    { label: "Add 129", lookup: "FETCH_2" }, { label: "Carry", lookup: "NORMALIZE" },
    { label: "Hidden", lookup: "ZEROS" }, { label: "Sealed", lookup: "SEAL" },
    { label: "Shown", lookup: "REVEAL" }
  ];
  const RODS_COUNT = 5;
  const EQUAL_NAMES = /^eq(C|Done|Shown)$/;
  const ROD_PLACE = ["1", "10", "100", "1,000", "10,000"];
  const RODS_MAX_WIDTH = 560;
  const RODS_MIN_WIDTH = 300;
  const RODS_HEIGHT = 330;
  const GRID_EXAMPLES = ["512*512=", "12*34="];
  /* The product's width in columns (cells shown, 0 = ones) and the register's cell count (v4.0, D67). */
  const GRID_COLUMNS = { "512*512=": 7, "12*34=": 5 };
  const GRID_CELLS = 41;
  /* What each multiplication lookup does, by name prefix: [simple, tech]. {p} is the place (a digit of B). */
  const GRID_STAGE_INFO = [
    ["PAD", "The row is built: 41 empty boxes after the =. Nothing is multiplied yet.", "PAD writes eqX, 20 mZ marks, mBLT, 20 mBL cells and mEND after the =: one register of 41 cells. B's digits stay in front as bx* (ligatures)."],
    ["MUL_LOAD_A", "The lowest boxes read the digits of the first number.", "MUL_LOAD_A (Type 8): cell k reads a_k at view distance N + 3 and becomes mM{a}_0; the cell above A's top digit becomes the window's top cell; the cells above it become mZ."],
    ["MUL_B_OPEN", "The digits of the second number open up so the row can see them.", "MUL_B_OPEN (Type 1): every bx* becomes mBo{v}, a base glyph that draws v."],
    ["MUL_SHIFT_", "The numbers move up one box: the lowest box is finished and set aside in red.", "MUL_SHIFT_{p} (Type 6): each cell takes a from its right neighbour (A moves up one cell); the bottom cell retires to mF{d}, a final digit."],
    ["MUL_XB_", "Each box in the window is told the next digit of the second number.", "MUL_XB_{p} (Type 6): the open B digit next to eqX is b_{p}; the one before it is used up (mBo to mBd, a ligature). Each window cell becomes mP{b}_{a}_{r}; the top cell of B's last place becomes mL."],
    ["MUL_ACC_", "Every box multiplies, adds what it holds and the carry from its right neighbour, and keeps one digit. The small raised digit is the carry it hands up.", "MUL_ACC_{p} (Type 8, right to left): s = r + a·b + carry from the right neighbour ≤ 99, written mC{carry}_{a}_{digit} (mK at the top). One subtable per carry-in."],
    ["MUL_REG_READ", "When every box is finished, the answer digits are read from the row.", "MUL_REG_READ (Type 8): from mEND leftwards, mF, mK and mZ become the digits xr{d}, each only next to mEND or an xr; eqX becomes eqXV only when every cell is final."],
    ["ZEROS", "The zeros at the front are blanked.", "ZEROS blanks the leading zero digits (bq) and kills a digit next to a cell that is still open (a B of more than 20 digits)."],
    ["REVEAL", "Sealed and revealed: the boxes now draw the answer.", "SEAL and REVEAL draw the digits (res*), only next to a confirmed =."]
  ];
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
    ["17/5=", "ends after one digit"], ["7/8=", "ends after three digits"], ["10/3=", "one digit repeats"],
    ["22/7=", "six digits repeat"], ["1000/37=", "two-digit divisor: three digits repeat"],
    ["1000/123=", "three-digit divisor: five digits repeat"], ["17/250=", "three-digit divisor: ends"],
    ["17/50=", "two-digit divisor: ends"], ["1/12=", "two digits, then one repeating"], ["84/12=", "no fraction at all"],
    ["1/97=", "no end or repeat within 8 digits: cut"], ["100/07=", "a leading zero in the divisor"],
    ["5/00=", "division by zero"], ["1/1250=", "four-digit divisor: ends, no bars"],
    ["1/1234=", "four-digit divisor: cut after 8 digits"], ["1/0001=", "four typed digits, computed by value"],
    ["12345678901234567890/98765432109876543210=", "20 digits by 20 digits"], [`1/${"1".repeat(21)}=`, "21-digit divisor: left alone"]
  ];
  /* Keycap and VS16 (v3.0, RT6): inert covered glyphs, shown live from the undergrad level up with the D54 cases. */
  const GUARD_LIVE_V3 = [
    ["1\u20e3+1=", "keycap on a digit: left alone"], ["1\u20e3000/7=", "keycap inside a number: left alone"],
    ["1\ufe0f000/7=", "VS16 in a number: inert in the font; Chrome and Firefox on macOS draw 1\ufe0f with the emoji font, so 000/7= computes (RT7 F2)"], ["1\ufe0f\u20e3 2+3=", "keycap bullet, then a space: computes"]
  ];
  /* The =? section: live lines; the long one is a 161-digit operand, one over the 160-digit limit of + and −. */
  const QMARK_LONG = `${"9".repeat(161)}+1=`;
  const QMARK_EXAMPLES = [
    ["2+2=", "a result: plain ="], [QMARK_LONG, "161-digit operand, over the limit: =?"],
    ["2+2=5", "a written answer: not an expression, plain ="], [`1/${"1".repeat(21)}=`, "21-digit divisor: not recognised, plain ="]
  ];
  const QMARK_STATE_ORDER = ["result_plain", "result_marked", "pending_marked", "no_result_marked", "unfinished_marked",
    "no_result_unmarked", "unfinished_unmarked", "MISLEADING", "FALSE_MARK"];
  const QMARK_STATE_NAMES = {
    result_plain: "result, plain =", result_marked: "full result, =? still on (HarfBuzz 15.2+)",
    pending_marked: "=? and pending blocks", no_result_marked: "=?, no result", unfinished_marked: "=?, expression cut",
    no_result_unmarked: "bare =, no result", unfinished_unmarked: "bare =, expression cut",
    MISLEADING: "plain = next to blocks", FALSE_MARK: "=? on text that is not an expression"
  };
  const QMARK_STATE_CLASS = {
    result_plain: "k-correct", result_marked: "k-partial", pending_marked: "k-pending", no_result_marked: "k-qmark",
    unfinished_marked: "k-qmark", no_result_unmarked: "k-no_result", unfinished_unmarked: "k-no_result",
    MISLEADING: "k-WRONG", FALSE_MARK: "k-WRONG"
  };
  const QMARK_SET = new Set(DATA.qmark.glyphs);
  const QMARK_SENTINEL = DATA.qmark.sentinel;
  const QMARK_LABEL = "equals with a question mark: no result";
    /* Proof cards and the abort chart are read from tests/reports/*.json by build/proof_figs.py. */
  const PROOF_FIGS = DATA.proof.figures;
  const PROOF_CHART = DATA.proof.chart;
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
    gridStage: 4,
    abortVersion: "15.2.0",
    abortLine: "129+871=",
    abortRun: 0,
    guardFilter: "all",
    proofFont: 0,
    divisionExample: Object.keys(DATA.division)[0]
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
      renderDivisionTable();
      renderTiers();
      renderQmark();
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
   * Return the friendly (kid-level) name of a lookup, including the numbered families.
   * @param {string} lookup - lookup name.
   * @returns {string} friendly name.
   */
  function friendlyName(lookup) {
    try {
      const family = FRIENDLY_FAMILIES.find((item) => item[0].test(lookup));
      return FRIENDLY[lookup] ?? family?.[1] ?? lookup;
    } catch (error) {
      reportError("friendlyName", error);
      return lookup;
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
   * Return the compressed runs of a pipeline stage; a stored 0 means "the same as the stage before" (a no-op lookup).
   * @param {string} example - pipeline example.
   * @param {number} step - stage index k.
   * @returns {Array} runs.
   */
  function stageRuns(example, step) {
    try {
      const stages = DATA.pipe[example].stages;
      let index = Math.max(0, Math.min(stages.length - 1, step));
      while (index > 0 && stages[index] === 0) {
        index -= 1;
      }
      return stages[index];
    } catch (error) {
      reportError("stageRuns", error);
      return [];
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
      (runs ?? []).forEach((run) => {
        const name = DATA.pipeNames[run[0]];
        const visible = run[2] === 1;
        for (let copy = 0; copy < run[1]; copy += 1) {
          glyphs.push({ name, visible, shown: visible ? DATA.pipeShown[run[0]] : "" });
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
   * SVG polygons of the font's =? drawing (stacked:D), from the outline shapes in src/constants.py: "h" a
   * horizontal bar (left, right, centre y, half height), "v" a vertical bar (centre x, bottom, top, half width),
   * "r" a square dot (left, bottom, right, top). Font units, y up; the SVG flips y.
   * @returns {string} SVG child markup.
   */
  function qmarkShapes() {
    try {
      return DATA.qmark.shapes.map((shape) => {
        const [kind, first, second, third, fourth] = shape;
        let points = [];
        if (kind === "h") {
          points = [[first, third], [first + fourth, third + fourth], [second - fourth, third + fourth], [second, third], [second - fourth, third - fourth], [first + fourth, third - fourth]];
        } else if (kind === "v") {
          points = [[first, second], [first + fourth, second + fourth], [first + fourth, third - fourth], [first, third], [first - fourth, third - fourth], [first - fourth, second + fourth]];
        } else {
          points = [[first, second], [third, second], [third, fourth], [first, fourth]];
        }
        return `<polygon points="${points.map((point) => `${point[0]},${-point[1]}`).join(" ")}"/>`;
      }).join("");
    } catch (error) {
      reportError("qmarkShapes", error);
      return "";
    }
  }

  /**
   * Inline HTML drawing of the =? mark, one cell wide like the font's glyph.
   * @returns {string} HTML.
   */
  function qmarkHtml() {
    try {
      return `<svg class="qm" viewBox="0 -800 ${DATA.qmark.advance} 1000" role="img" aria-label="${QMARK_LABEL}">${qmarkShapes()}</svg>`;
    } catch (error) {
      reportError("qmarkHtml", error);
      return "=?";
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
        if (QMARK_SET.has(glyph.name)) {
          return qmarkHtml();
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
   * Label of a font as the page loads it: name, version and WOFF2 size, from the generated font facts.
   * @param {string} style - "regular" or "strict".
   * @returns {string} label text.
   */
  function fontLabel(style) {
    try {
      const facts = FONT_FACTS?.[style];
      const name = style === "strict" ? "Strict" : "Regular";
      return facts ? `GlyphCalc ${name} ${facts.version} · woff2 · ${formatNumber(facts.page_woff2_bytes)} bytes` : `GlyphCalc ${name}`;
    } catch (error) {
      reportError("fontLabel", error);
      return "GlyphCalc";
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
        label.textContent = fontLabel(strict ? "strict" : "regular");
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
      const titles = ["what the keyboard sent: characters", "after cmap: one glyph per character", `after TAG, lookup 2 of ${LOOKUP_COUNT}`, `after CONFIRM, lookup 3 of ${LOOKUP_COUNT}`];
      title.textContent = titles[state.shapeStage];
      if (state.shapeStage === 0) {
        lane.innerHTML = Array.from("12+30=").map((character) => `<div class="cell"><span class="big">${escapeHtml(character)}</span><span class="small">U+${character.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}</span></div>`).join("");
        return;
      }
      const stageIndex = [0, 0, 2, 3][state.shapeStage];
      const current = expandStage(stageRuns(SHAPING_EXAMPLE, stageIndex));
      const previous = state.shapeStage >= 2 ? expandStage(stageRuns(SHAPING_EXAMPLE, stageIndex === 2 ? 0 : 2)) : null;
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
      return step > 0 && DATA.pipe[example].stages[step] === 0;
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
      let template = STEP[lookup]?.[state.level] ?? "";
      const longFetch = /^FETCH_(\d)L$/.exec(lookup);
      const family = /^(MUL_SHIFT|MUL_XB|MUL_ACC|KS_SLIDE|KS_RIPPLE|KS_COMMIT|KS_SNAP|KS_EQ)_?(\d+)(?:_(\d+))?$/.exec(lookup);
      if (longFetch) {
        template = STEP.FETCH_L[state.level].replaceAll("{t}", longFetch[1]);
      } else if (lookup.startsWith("FETCH_")) {
        template = STEP.FETCH[state.level].replaceAll("{t}", lookup.slice(-1));
      } else if (family) {
        template = STEP[family[1]][state.level].replaceAll("{p}", family[2]).replaceAll("{i}", family[3] ?? "");
      }
      const rules = LOOKUP_INFO[lookup]?.[2] ?? 0;
      return template.replaceAll("{rules}", `${formatNumber(rules)} rule${rules === 1 ? "" : "s"}`);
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
      const current = expandStage(stageRuns(state.pipeExample, step));
      const previous = step > 0 ? expandStage(stageRuns(state.pipeExample, step - 1)) : null;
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
        return `<span class="${classes}">${escapeHtml(state.level <= LEVEL_KID ? friendlyName(lookup) : lookup)}</span>`;
      }).join("");
      const strip = byId("pipe-strip");
      const nowPill = strip.querySelector(".now");
      if (nowPill) {
        strip.scrollTop = Math.max(0, nowPill.getBoundingClientRect().top - strip.getBoundingClientRect().top + strip.scrollTop - 60);
      } else {
        strip.scrollTop = 0;
      }
      const line = byId("pipe-line");
      if (step === 0) {
        line.textContent = STEP_ZERO[state.level];
      } else {
        const lookup = DATA.lookups[step - 1];
        const prefix = isNoop(state.pipeExample, step) ? NOOP_PREFIX[state.level] : "";
        line.innerHTML = `<span class="lk">${escapeHtml(state.level <= LEVEL_KID ? friendlyName(lookup) : lookup)}</span>${escapeHtml(prefix + stepText(lookup)).replaceAll(BLOCK, pendingHtml())}`;
      }
      const visibleCount = current.filter((glyph) => glyph.visible).length;
      const parts = [`<span>after <b>${step}</b> of ${LOOKUP_COUNT} lookups</span>`, `<span><b>${formatNumber(current.length)}</b> glyphs, <b>${visibleCount}</b> drawn</span>`];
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
   * Return the stage index k (lookups applied) right after a named lookup.
   * @param {string} lookup - lookup name.
   * @returns {number} k, 1 … LOOKUP_COUNT (0 if the lookup is not in the list).
   */
  function stageAfter(lookup) {
    try {
      return DATA.lookups.indexOf(lookup) + 1;
    } catch (error) {
      reportError("stageAfter", error);
      return 0;
    }
  }

  /**
   * Distance from the = to the ones rod of 129+871=, read from the finished stream (the last visible result
   * digit), so the short frame of v3 (and any later frame) is decoded without a hard-coded offset.
   * @returns {number} offset in glyphs.
   */
  function onesRodOffset() {
    try {
      const glyphs = expandStage(stageRuns(RODS_EXAMPLE, LOOKUP_COUNT));
      const equalIndex = glyphs.findIndex((glyph) => EQUAL_NAMES.test(glyph.name));
      let last = -1;
      glyphs.forEach((glyph, index) => {
        if (/^res\d$/.test(glyph.name)) {
          last = index;
        }
      });
      return last - equalIndex;
    } catch (error) {
      reportError("onesRodOffset", error);
      return 0;
    }
  }

  /**
   * Return the five displayed rod names (ten thousands … ones) of a pipeline stage of 129+871=.
   * @param {number} stageIndex - stage index k.
   * @returns {string[]} rod names, left to right.
   */
  function rodNames(stageIndex) {
    try {
      const glyphs = expandStage(stageRuns(RODS_EXAMPLE, stageIndex));
      const equalIndex = glyphs.findIndex((glyph) => EQUAL_NAMES.test(glyph.name));
      const offset = onesRodOffset();
      const names = [];
      for (let rod = RODS_COUNT - 1; rod >= 0; rod -= 1) {
        names.push(glyphs[equalIndex + offset - rod]?.name ?? "");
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
      let names = rodNames(stageAfter(stage.lookup));
      if (stage.lookup === "NORMALIZE" && state.rodsNormalized >= 0) {
        const before = rodNames(stageAfter(stage.lookup) - 1);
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
        readout.innerHTML = `<span>after <b>${escapeHtml(stage.lookup)}</b> (lookup ${lookupIndex} of ${LOOKUP_COUNT})${escapeHtml(nameText)}</span>`;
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

  /* ---------- section 5: the multiplication register ---------- */

  /**
   * Decode a register cell or product rod glyph.
   * @param {string} name - internal glyph name.
   * @returns {{cls: string, html: string}} cell classes and inner HTML.
   */
  function gridCell(name) {
    try {
      let match = /^mM(\d)_(\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">${match[1]}</span>${match[2] !== "0" ? `<span class="s">holds ${match[2]}</span>` : ""}` };
      }
      match = /^m[PL](\d)_(\d)_(\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">${match[2]}×${match[1]}</span>${match[3] !== "0" ? `<span class="s">+ ${match[3]}</span>` : ""}` };
      }
      match = /^mC(\d)_(\d)_(\d)$/.exec(name);
      if (match) {
        const carry = match[1] !== "0" ? `<span class="hi">${match[1]}</span>` : "";
        return { cls: "on", html: `<span class="v">${carry}${match[3]}</span>` };
      }
      match = /^mK(\d)_(\d)$/.exec(name);
      if (match) {
        const carry = match[1] !== "0" ? `<span class="hi">${match[1]}</span>` : "";
        return { cls: "on fin", html: `<span class="v">${carry}${match[2]}</span>` };
      }
      match = /^mF(\d)$/.exec(name);
      if (match) {
        return { cls: "on fin", html: `<span class="v">${match[1]}</span>` };
      }
      match = /^xr(\d)$/.exec(name);
      if (match) {
        return { cls: "on fin", html: `<span class="v">${match[1]}</span>` };
      }
      match = /^mB([od])(\d)$/.exec(name);
      if (match) {
        return { cls: match[1] === "o" ? "on" : "empty", html: `<span class="v">×${match[2]}</span>${match[1] === "d" ? `<span class="s">used</span>` : ""}` };
      }
      match = /^bx[LMTU](\d)$/.exec(name);
      if (match) {
        return { cls: "on", html: `<span class="v">×${match[1]}</span>` };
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
      if (name === "bq" || name === "mBL" || name === "mBLT") {
        return { cls: "empty", html: `<span class="s">·</span>` };
      }
      return { cls: "empty", html: "" };
    } catch (error) {
      reportError("gridCell", error);
      return { cls: "", html: "" };
    }
  }

  /**
   * Return the description of a multiplication stage (a lookup name), with the place number filled in.
   * @param {string} lookup - lookup name.
   * @returns {{simple: string, tech: string}} texts.
   */
  function gridStageInfo(lookup) {
    try {
      const item = GRID_STAGE_INFO.find((entry) => lookup === entry[0] || (entry[0].endsWith("_") && lookup.startsWith(entry[0])));
      const place = /_(\d+)$/.exec(lookup)?.[1] ?? "";
      return { simple: (item?.[1] ?? "").replaceAll("{p}", place), tech: (item?.[2] ?? "").replaceAll("{p}", place) };
    } catch (error) {
      reportError("gridStageInfo", error);
      return { simple: "", tech: "" };
    }
  }

  /**
   * Render the multiplication register of the chosen product and stage: one row of cells, column c is the glyph
   * c + 2 from the end (mEND is last), and the digits of B sit in front.
   * @returns {void}
   */
  function renderGrid() {
    try {
      const view = byId("grid-view");
      if (!view) {
        return;
      }
      const entry = DATA.grid[state.gridExample];
      state.gridStage = Math.max(0, Math.min(entry.stages.length - 1, state.gridStage));
      const lookup = entry.stages[state.gridStage];
      const names = entry.names[lookup];
      const previous = state.gridStage > 0 ? entry.names[entry.stages[state.gridStage - 1]] : null;
      const columns = GRID_COLUMNS[state.gridExample];
      const showNames = state.level >= LEVEL_TECH;
      const kid = state.level <= LEVEL_KID;
      const cellHtml = (index) => {
        const name = names[index];
        const decoded = gridCell(name);
        const changed = previous && previous[index] !== name ? " changed" : "";
        const nameLine = showNames ? `<span class="s">${escapeHtml(name)}</span>` : "";
        return `<div class="mc ${decoded.cls}${changed}" title="${escapeHtml(`${name}: ${describeGlyph(name).meaning}`)}">${decoded.html}${nameLine}</div>`;
      };
      const digits = [];
      names.forEach((name, index) => {
        if (/^(mB[od]|bx[LMTU])\d$/.test(name)) {
          digits.push(index);
        }
      });
      const parts = [`<div></div>`];
      for (let column = columns - 1; column >= 0; column -= 1) {
        parts.push(`<div class="hd">${kid ? (column === 0 ? "ones" : "") : `<span class="long">col </span>${column}`}</div>`);
      }
      parts.push(`<div class="rl">${kid ? "number 2" : "B digits"}</div>`);
      for (let column = columns - 1; column >= 0; column -= 1) {
        const position = digits.length - 1 - column;
        parts.push(position >= 0 && position < digits.length ? cellHtml(digits[digits.length - 1 - column]) : `<div></div>`);
      }
      parts.push(`<div class="sep"></div>`);
      parts.push(`<div class="rl">${kid ? "the row" : "register"}</div>`);
      for (let column = columns - 1; column >= 0; column -= 1) {
        parts.push(cellHtml(names.length - 2 - column));
      }
      view.style.gridTemplateColumns = `auto repeat(${columns}, minmax(${showNames ? 64 : 36}px, 1fr))`;
      view.innerHTML = parts.join("");
      const info = gridStageInfo(lookup);
      const line = byId("grid-line");
      const lookupIndex = DATA.lookups.indexOf(lookup) + 1;
      line.innerHTML = `<span class="lk">${escapeHtml(kid ? friendlyName(lookup) : lookup)}</span>${escapeHtml(kid ? info.simple : `${info.tech} (lookup ${lookupIndex} of ${LOOKUP_COUNT})`)}`;
      const slider = byId("grid-step");
      slider.max = String(entry.stages.length - 1);
      slider.value = String(state.gridStage);
      slider.setAttribute("aria-valuetext", lookup);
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
   * @param {number} stage - index into the product's stages.
   * @returns {void}
   */
  function setGridStage(stage) {
    try {
      state.gridStage = Math.max(0, Math.min(DATA.grid[state.gridExample].stages.length - 1, stage));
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
        let extra = token.slice(base.length);
        let baseHtml = escapeHtml(base);
        if (extra.startsWith(QMARK_SENTINEL) && base.endsWith("=")) {
          baseHtml = escapeHtml(base.slice(0, -1)) + qmarkHtml();
          extra = extra.slice(QMARK_SENTINEL.length);
        }
        const extraHtml = Array.from(extra).map((character) => (character === BLOCK ? pendingHtml() : `<span class="res">${escapeHtml(character)}</span>`)).join("");
        return baseHtml + extraHtml;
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
      const seen = full ? info.full : run[4];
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
      const marks = info.qmark ?? {};
      const marked = (marks.no_result_marked ?? 0) + (marks.pending_marked ?? 0) + (marks.unfinished_marked ?? 0);
      const bare = (marks.no_result_unmarked ?? 0) + (marks.unfinished_unmarked ?? 0);
      const qmarkLine = state.level >= LEVEL_NAMES_SHOWN ? `<span>each = without its result: ${qmarkHtml()} ${formatNumber(marked)} times, bare = ${formatNumber(bare)} (cut before CONFIRM finished); plain = next to blocks ${formatNumber(marks.MISLEADING ?? 0)}</span>` : "";
      byId("abort-keys").innerHTML = OUTCOME_ORDER.map((key) => `<span><i class="k-${key}"></i>${escapeHtml(OUTCOME_NAMES[key])}${key === "pending" ? ` ${pendingHtml()}` : ""} ${formatNumber(totals[key] ?? 0)}</span>`).join("") + `<span>${formatNumber(totalCount)} budgets tried${info.exhaustive ? " (every budget)" : " (sampled; every one in SEAL and REVEAL)"}</span>` + qmarkLine;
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
      const cases = state.level >= LEVEL_D54_CASES ? GUARD_LIVE.concat(GUARD_LIVE_D54, GUARD_LIVE_V3) : GUARD_LIVE;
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
      const coverage = DATA.proof.coverage;
      byId("proof-coverage").innerHTML = `<span class="k-correct" style="flex-grow:${coverage.observed}"></span><span class="k-unreach" style="flex-grow:${coverage.unreachable}"></span>`;
      byId("proof-coverage-keys").innerHTML = `<span><i class="k-correct"></i>observed in tests ${formatNumber(coverage.observed)}</span><span><i class="k-unreach"></i>proven unreachable ${formatNumber(coverage.unreachable)}</span><span>of ${formatNumber(coverage.defined)} defined mappings; reachable coverage ${formatNumber(Math.round(100 * coverage.observed / coverage.reachable))}%</span>`;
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
      renderQmark();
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
   * Draw the chips of the long-division table.
   * @returns {void}
   */
  function renderDivisionChips() {
    try {
      setHtmlIfChanged(byId("division-chips"), Object.keys(DATA.division).map((example, index) => `<button class="chip" type="button" id="division-ex-${index}" data-example="${escapeHtml(example)}" ${ATTR_PRESSED}="false">${escapeHtml(example)}</button>`).join(""));
    } catch (error) {
      reportError("renderDivisionChips", error);
    }
  }

  /**
   * Render the walk of the serial long division (v4.0, D68): one row per place of the register, decoded from the real
   * stream (build/grid_extra.py). The working number of a place is the previous remainder times 10 plus the digit it
   * brings down; the font's trial subtractions find the digit and leave the remainder.
   * @returns {void}
   */
  function renderDivisionTable() {
    try {
      const table = DATA.division[state.divisionExample];
      if (!table) {
        return;
      }
      const tech = state.level >= LEVEL_TECH;
      const kid = state.level <= LEVEL_KID;
      const heads = kid ? ["step", "bring down", "number", "goes in", "left over"] : ["place", "down", "working", "digit", "remainder"];
      if (tech) {
        heads.push("token");
      }
      const rows = table.phases.map((phase) => {
        const name = kid ? `${phase.place - table.skipped}` : (phase.kind === "integer" ? `int ${phase.place}` : `frac ${phase.place - 20}`);
        const cells = [name, String(phase.down), phase.working, String(phase.digit), phase.remainder];
        if (tech) {
          cells.push(`kstk${phase.token}`);
        }
        return `<tr${phase.kind === "fraction" ? ` class="hid"` : ""}>${cells.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`;
      }).join("");
      setHtmlIfChanged(byId("division-table"), `<thead><tr>${heads.map((head) => `<th scope="col">${escapeHtml(head)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody>`);
      const drawn = byId("division-drawn");
      if (drawn && drawn.textContent !== state.divisionExample) {
        drawn.textContent = state.divisionExample;
      }
      const note = byId("division-note");
      if (note) {
        note.textContent = `${formatNumber(table.glyphs)} glyphs after shaping; ${table.phases.length} of the 28 places shown (the first ${table.skipped} bring down only zeros), read back from the glyph stream after each place's last trial and checked against the division.`;
      }
      document.querySelectorAll("#division-chips .chip").forEach((chip) => chip.setAttribute(ATTR_PRESSED, String(chip.dataset.example === state.divisionExample)));
    } catch (error) {
      reportError("renderDivisionTable", error);
    }
  }

  /**
   * Handle the long-division chips.
   * @param {Event} event - click event.
   * @returns {void}
   */
  function onDivisionChip(event) {
    try {
      const chip = event.target.closest?.(".chip");
      if (!chip) {
        return;
      }
      state.divisionExample = chip.dataset.example;
      renderDivisionTable();
    } catch (error) {
      reportError("onDivisionChip", error);
    }
  }

  /**
   * Shorten a very long input for a table cell.
   * @param {string} text - input line.
   * @returns {string} display text.
   */
  function compactInput(text) {
    try {
      return text.length > COMPACT_INPUT_LIMIT ? `${text.slice(0, 4)}…${text.slice(-5)} (${text.length})` : text;
    } catch (error) {
      reportError("compactInput", error);
      return text;
    }
  }

  /**
   * Render the tier comparison: v2.1's single 169-rod frame against v3.0's short frame (measured by build/part_tiers.py).
   * @returns {void}
   */
  function renderTiers() {
    try {
      const tiers = DATA.tiers;
      const kid = state.level <= LEVEL_KID;
      const heads = kid ? ["sum", "helpers before", "helpers now"] : ["input", `glyphs ${tiers.baseline} → now`, `HarfBuzz ${tiers.probe} ops`, "median µs"].map((head, index) => (index === 0 ? "input (length)" : head));
      const rows = tiers.rows.map((row) => {
        const ratio = row.ops[1] > 0 ? row.ops[0] / row.ops[1] : 0;
        const cells = kid ? [compactInput(row.input), formatNumber(row.glyphs[0]), formatNumber(row.glyphs[1])]
          : [compactInput(row.input), `${formatNumber(row.glyphs[0])} → ${formatNumber(row.glyphs[1])}`, `${formatNumber(row.ops[0])} → ${formatNumber(row.ops[1])} ÷${ratio.toFixed(1)}`, `${Math.round(row.microseconds[0])} → ${Math.round(row.microseconds[1])}`];
        return `<tr>${cells.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`;
      }).join("");
      setHtmlIfChanged(byId("tier-table"), `<thead><tr>${heads.map((head) => `<th scope="col">${escapeHtml(head)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody>`);
    } catch (error) {
      reportError("renderTiers", error);
    }
  }

  /**
   * Render the =? section: live lines in the real font, and the state of every = over the forced-abort sweeps.
   * @returns {void}
   */
  function renderQmark() {
    try {
      setHtmlIfChanged(byId("qmark-live"), QMARK_EXAMPLES.map((item) => `<figure><div class="scroll-x qmark-scroll"><div class="drawn" dir="ltr">${escapeHtml(item[0])}</div></div><figcaption>${escapeHtml(item[1])}</figcaption></figure>`).join(""));
      document.querySelectorAll("#qmark-live .qmark-scroll").forEach((box) => {
        box.scrollLeft = box.scrollWidth;
      });
      const summary = DATA.proof.qmark;
      const states = summary.states;
      setHtmlIfChanged(byId("qmark-stack"), QMARK_STATE_ORDER.map((key) => (states[key] ? `<span class="${QMARK_STATE_CLASS[key]}" style="flex-grow:${states[key]}" title="${escapeHtml(`${QMARK_STATE_NAMES[key]}: ${formatNumber(states[key])}`)}"></span>` : "")).join(""));
      const keys = QMARK_STATE_ORDER.filter((key) => state.level >= LEVEL_NAMES_SHOWN || states[key]).map((key) => `<span><i class="${QMARK_STATE_CLASS[key]}"></i>${escapeHtml(QMARK_STATE_NAMES[key])} ${formatNumber(states[key] ?? 0)}</span>`);
      const gaps = Object.entries(summary.gaps).map(([lookup, count]) => `${lookup} ${formatNumber(count)}`).join(", ");
      keys.push(`<span>${summary.sweeps} sweeps; a bare = is left only by cuts in ${escapeHtml(gaps)}</span>`);
      setHtmlIfChanged(byId("qmark-keys"), keys.join(""));
      const lines = summary.lines;
      const font = state.proofFont === 1 ? "Strict" : "Regular";
      const harfbuzz = lines[font].harfbuzz;
      const coretext = lines[font].coretext;
      const note = byId("qmark-lines");
      if (note) {
        note.textContent = `${font}: HarfBuzz 15.0 suites ${formatNumber(harfbuzz.lines)} lines, ${formatNumber(harfbuzz.marks_seen)} of ${formatNumber(harfbuzz.marks_expected)} expected =? marks seen, ${formatNumber(harfbuzz.marks_next_to_result)} next to a result; CoreText ${formatNumber(coretext.lines)} lines, ${formatNumber(coretext.marks_seen)} of ${formatNumber(coretext.marks_expected)}, ${formatNumber(coretext.marks_next_to_result)} next to a result.`;
      }
    } catch (error) {
      reportError("renderQmark", error);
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
      byId("division-chips")?.addEventListener(EVENT_CLICK, onDivisionChip);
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
      renderDivisionChips();
      const pipeSlider = byId("pipe-step");
      if (pipeSlider) {
        pipeSlider.max = String(LOOKUP_COUNT);
      }
      applyHeroFont();
      wire();
      watchAnimatedSections();
      document.fonts?.load?.('1em "GlyphCalc Strict"').catch((error) => reportError("fonts.load", error));
      document.fonts?.ready?.then(() => {
        document.querySelectorAll("#qmark-live .qmark-scroll").forEach((box) => {
          box.scrollLeft = box.scrollWidth;
        });
      }).catch((error) => reportError("fonts.ready", error));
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
