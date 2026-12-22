(() => {
  /**
   * Find line-break positions of each candidate inside a zero-width box.
   * @param {string} styleText extra CSS for the box
   * @returns {Array<{text: string, breaksBefore: number[]}>}
   */
  function probeBreaks(styleText) {
    try {
      const host = document.getElementById("host");
      return CANDIDATE_EXPRESSIONS.map((expressionText) => {
        try {
          const box = document.createElement("div");
          box.className = "box";
          box.style.cssText = styleText;
          box.textContent = expressionText;
          host.appendChild(box);
          const textNode = box.firstChild;
          const breaksBefore = [];
          let previousTop = null;
          for (let offset = 0; offset < expressionText.length; offset += 1) {
            const range = document.createRange();
            range.setStart(textNode, offset);
            range.setEnd(textNode, offset + 1);
            const rectangle = range.getClientRects()[0];
            const top = rectangle ? Math.round(rectangle.top) : null;
            if (previousTop !== null && top !== null && top > previousTop + 2) breaksBefore.push(offset);
            if (top !== null) previousTop = top;
          }
          box.remove();
          return { text: expressionText.replace(/[^\x20-\x7e]/g, (character) => `<U+${character.codePointAt(0).toString(16).toUpperCase()}>`), breaksBefore };
        } catch (error) {
          return { text: expressionText, error: String(error) };
        }
      });
    } catch (error) {
      return [{ error: String(error) }];
    }
  }
  try {
    return { normal: probeBreaks(""), anywhere: probeBreaks("overflow-wrap:anywhere").map((entry) => entry.breaksBefore.length), breakAll: probeBreaks("word-break:break-all").map((entry) => entry.breaksBefore.length) };
  } catch (error) {
    return { error: String(error) };
  }
})()
