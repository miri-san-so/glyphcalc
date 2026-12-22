(async () => {
  /**
   * Load one font file via the FontFace API and measure a sample string.
   * @param {string} fileName font file under ../fonts/
   * @param {string} sampleText text to measure
   * @returns {Promise<object>}
   */
  async function probeFont(fileName, sampleText) {
    const familyName = `F_${fileName.replace(/[^A-Za-z0-9]/g, "_")}`;
    try {
      const startTime = performance.now();
      const fontFace = new FontFace(familyName, `url(../fonts/${fileName})`);
      document.fonts.add(fontFace);
      try {
        await fontFace.load();
      } catch (loadError) {
        return { fileName, status: fontFace.status, error: String(loadError?.message ?? loadError) };
      }
      const loadMs = Math.round(performance.now() - startTime);
      const row = document.createElement("div");
      row.innerHTML = `<span>${fileName}</span> <span class=sample style="font-family:${familyName}">${sampleText}</span>`;
      document.getElementById("host").appendChild(row);
      const width = Math.round(row.querySelector(".sample").getBoundingClientRect().width);
      return { fileName, status: fontFace.status, loadMs, widthEm: Math.round((width / 50) * 100) / 100 };
    } catch (error) {
      return { fileName, error: String(error) };
    }
  }
  try {
    const plan = [
      ["probe-calt.ttf", "12+3="], ["probe-calt-space.woff2", "12+3="], ["stress-L1000.ttf", "12+3="], ["stress-L3000.ttf", "12+3="], ["stress-L3000.woff2", "12+3="],
      ["stress-L3000big.ttf", "12+3="], ["stress-L10000.ttf", "12+3="], ["stress-L10000.woff2", "12+3="], ["stress-G30000.ttf", "12+3="], ["stress-G65000.ttf", "12+3="], ["stress-G65000.woff2", "12+3="],
      ["stress-N1.ttf", "1="], ["stress-N10.ttf", "1="], ["stress-N20.ttf", "1="], ["stress-N63.ttf", "1="], ["stress-N64.ttf", "1="], ["stress-N64.woff2", "1="], ["stress-N65.ttf", "1="], ["stress-N100.ttf", "1="],
      ["probe-colr0.ttf", "12+3="], ["probe-colr1.ttf", "12+3="], ["GlyphCalc-N20.ttf", "129+871="], ["GlyphCalc-N20.woff2", "129+871="], ["GlyphCalc-N20-noGSUB.ttf", "129+871="], ["GlyphCalc-N100.woff2", "129+871="],
    ];
    const results = [];
    for (const [fileName, sampleText] of plan) results.push(await probeFont(fileName, sampleText));
    return results;
  } catch (error) {
    return { error: String(error) };
  }
})()
