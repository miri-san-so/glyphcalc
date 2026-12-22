(async () => {
  /**
   * Build an expression with random operands.
   * @param {number} digitCount operand length
   * @returns {string}
   */
  function expression(digitCount) {
    try {
      const randomDigits = () => Array.from({ length: digitCount }, (unused, index) => String(index === 0 ? 1 + Math.floor(Math.random() * 9) : Math.floor(Math.random() * 10))).join("");
      return `${randomDigits()}+${randomDigits()}=`;
    } catch (error) {
      return "1+1=";
    }
  }
  /**
   * Time single-character insertions at the end of a textarea/contenteditable holding lineCount expressions.
   * @param {string} familyName font family
   * @param {string} kind "textarea" or "editable"
   * @param {number} lineCount lines of content
   * @param {number} digitCount operand length
   * @returns {{medianMs: number}}
   */
  function timeTyping(familyName, kind, lineCount, digitCount) {
    try {
      const host = document.getElementById("host");
      host.textContent = "";
      const field = document.createElement(kind === "textarea" ? "textarea" : "div");
      if (kind !== "textarea") field.contentEditable = "true";
      field.style.cssText = `font-family:${familyName};font-size:16px;white-space:pre;width:900px;height:300px;overflow:auto`;
      const lines = Array.from({ length: lineCount }, () => expression(digitCount));
      if (kind === "textarea") field.value = lines.join("\n") + "\n";
      else field.textContent = lines.join("\n") + "\n";
      host.appendChild(field);
      field.focus();
      void field.offsetHeight;
      if (kind === "textarea") field.setSelectionRange(field.value.length, field.value.length);
      else window.getSelection().collapse(field.firstChild, field.firstChild.length);
      const samples = [];
      const typed = `${"9".repeat(digitCount)}+${"1".repeat(digitCount)}=`;
      for (const character of typed) {
        const startTime = performance.now();
        document.execCommand("insertText", false, character);
        void field.offsetHeight;
        void field.getBoundingClientRect();
        samples.push(performance.now() - startTime);
      }
      const worstIndex = samples.indexOf(Math.max(...samples)); const equalsCost = Math.round(samples[samples.length - 1] * 100) / 100; samples.sort((first, second) => first - second);
      return { medianMs: Math.round(samples[Math.floor(samples.length / 2)] * 100) / 100, maxMs: Math.round(samples[samples.length - 1] * 100) / 100, worstIndex, equalsKeystrokeMs: equalsCost, keystrokes: samples.length };
    } catch (error) {
      return { error: String(error) };
    }
  }
  try {
    await Promise.all(["N20", "N100", "N100plain"].map((familyName) => document.fonts.load(`16px ${familyName}`, "0123456789+=")));
    const results = {};
    for (const [familyName, kind, lineCount, digitCount] of [["N20", "textarea", 1, 20], ["N20", "textarea", 300, 20], ["N20", "editable", 300, 20], ["N100", "textarea", 1, 100], ["N100", "textarea", 100, 100], ["N100", "editable", 100, 100], ["N100plain", "textarea", 100, 100]]) {
      results[`${familyName} ${kind} ${lineCount} lines @${digitCount}d`] = timeTyping(familyName, kind, lineCount, digitCount);
    }
    return results;
  } catch (error) {
    return { error: String(error) };
  }
})()
