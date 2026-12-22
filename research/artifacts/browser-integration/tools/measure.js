(async () => {
  /**
   * Return the x coordinate of a collapsed caret at an offset of a text node.
   * @param {Text} textNode text node
   * @param {number} offset character offset
   * @returns {number|null}
   */
  function caretX(textNode, offset) {
    try {
      const range = document.createRange();
      range.setStart(textNode, offset);
      range.setEnd(textNode, offset);
      const rectangle = range.getClientRects()[0] ?? range.getBoundingClientRect();
      return rectangle ? Math.round(rectangle.left * 10) / 10 : null;
    } catch (error) {
      return String(error);
    }
  }
  /**
   * Width of the range covering one character.
   * @param {Text} textNode text node
   * @param {number} offset character offset
   * @returns {number|null}
   */
  function characterWidth(textNode, offset) {
    try {
      const range = document.createRange();
      range.setStart(textNode, offset);
      range.setEnd(textNode, offset + 1);
      return Math.round(range.getBoundingClientRect().width * 10) / 10;
    } catch (error) {
      return String(error);
    }
  }
  /**
   * Map a point to a caret offset using whichever API the browser has.
   * @param {number} pointX x
   * @param {number} pointY y
   * @returns {string}
   */
  function hitTest(pointX, pointY) {
    try {
      if (document.caretPositionFromPoint) {
        const position = document.caretPositionFromPoint(pointX, pointY);
        return `${position?.offsetNode?.nodeName}:${position?.offset}`;
      }
      const range = document.caretRangeFromPoint(pointX, pointY);
      return `${range?.startContainer?.nodeName}:${range?.startOffset}`;
    } catch (error) {
      return String(error);
    }
  }
  try {
    const editable = document.getElementById("editable");
    const textNode = editable.firstChild;
    const text = textNode.data;
    const caretPositions = [];
    const widths = [];
    for (let offset = 0; offset <= text.length; offset += 1) caretPositions.push(caretX(textNode, offset));
    for (let offset = 0; offset < text.length; offset += 1) widths.push(characterWidth(textNode, offset));
    const box = editable.getBoundingClientRect();
    const middleY = box.top + box.height / 2;
    const hits = [];
    for (let pointX = Math.round(caretPositions[text.length - 2]) - 4; pointX <= box.right - 20; pointX += 12) hits.push(`${pointX}->${hitTest(pointX, middleY)}`);
    const selection = window.getSelection();
    selection.removeAllRanges();
    const fullRange = document.createRange();
    fullRange.selectNodeContents(editable);
    selection.addRange(fullRange);
    const selectedText = selection.toString();
    const lineHeight = editable.getBoundingClientRect().height;
    selection.collapse(textNode, text.length);
    return { text, caretPositions, widths, hits, selectedText, lineHeight, scrollWidth: editable.scrollWidth };
  } catch (error) {
    return { error: String(error) };
  }
})()
