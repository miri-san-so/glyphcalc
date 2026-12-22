(async () => {
  /**
   * Make a random digit string of the given length (no leading zero).
   * @param {number} digitCount length
   * @returns {string}
   */
  function randomDigits(digitCount) {
    try {
      let digits = String(1 + Math.floor(Math.random() * 9));
      for (let index = 1; index < digitCount; index += 1) digits += String(Math.floor(Math.random() * 10));
      return digits;
    } catch (error) {
      return "1";
    }
  }
  /**
   * Lay out lineCount fresh random expressions in a font and time the forced layout.
   * @param {string} familyName CSS family
   * @param {number} lineCount number of expressions
   * @param {number} digitCount operand length
   * @returns {number} milliseconds
   */
  function timeLayout(familyName, lineCount, digitCount) {
    try {
      const host = document.getElementById("host");
      host.textContent = "";
      void host.offsetHeight;
      const fragment = document.createDocumentFragment();
      for (let index = 0; index < lineCount; index += 1) {
        const line = document.createElement("div");
        line.className = "line";
        line.style.fontFamily = familyName;
        line.textContent = `${randomDigits(digitCount)}+${randomDigits(digitCount)}=`;
        fragment.appendChild(line);
      }
      const startTime = performance.now();
      host.appendChild(fragment);
      void host.offsetHeight;
      return performance.now() - startTime;
    } catch (error) {
      return -1;
    }
  }
  try {
    const families = ["N20", "N50", "N100", "N20plain", "N100plain", "Probe"];
    await Promise.all(families.map((familyName) => document.fonts.load(`20px ${familyName}`, "0123456789+=")));
    const configurations = [["N20", 20], ["N20plain", 20], ["N50", 50], ["N100", 100], ["N100plain", 100], ["N20", 5], ["Probe", 20]];
    const results = {};
    for (const [familyName, digitCount] of configurations) {
      timeLayout(familyName, 50, digitCount);
      const samples = [];
      for (let trial = 0; trial < 5; trial += 1) samples.push(timeLayout(familyName, 1000, digitCount));
      samples.sort((first, second) => first - second);
      results[`${familyName} x1000 @${digitCount}d`] = { medianMs: Math.round(samples[2] * 10) / 10, minMs: Math.round(samples[0] * 10) / 10, maxMs: Math.round(samples[4] * 10) / 10 };
    }
    return results;
  } catch (error) {
    return { error: String(error) };
  }
})()
