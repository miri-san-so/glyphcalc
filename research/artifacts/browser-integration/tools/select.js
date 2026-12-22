(() => {
  try {
    const editable = document.getElementById("editable");
    editable.textContent = "12345678=";
    const reference = document.getElementById("reference");
    reference.style.fontFamily = "Z";
    reference.setAttribute("contenteditable", "true");
    reference.textContent = "12345678=";
    const selection = window.getSelection();
    selection.removeAllRanges();
    const range = document.createRange();
    range.setStart(editable.firstChild, 7);
    range.setEnd(editable.firstChild, 9);
    selection.addRange(range);
    const zeroRange = document.createRange();
    zeroRange.setStart(reference.firstChild, 8);
    zeroRange.setEnd(reference.firstChild, 9);
    const zeroWidth = Math.round(zeroRange.getBoundingClientRect().width * 10) / 10;
    return { zeroWidthEqualsClusterWidth: zeroWidth, referenceScrollWidth: reference.scrollWidth };
  } catch (error) {
    return { error: String(error) };
  }
})()
