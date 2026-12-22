(() => {
  try {
    const editable = document.getElementById("editable");
    editable.textContent = "12345678=";
    const selection = window.getSelection();
    selection.collapse(editable.firstChild, 9);
    const offsets = [];
    for (let step = 0; step < 3; step += 1) {
      selection.modify("move", "backward", "character");
      offsets.push(selection.focusOffset);
    }
    selection.modify("extend", "forward", "character");
    selection.modify("extend", "forward", "character");
    const extended = selection.toString();
    selection.collapse(editable.firstChild, 9);
    selection.modify("move", "left", "word");
    const wordLeft = selection.focusOffset;
    return { offsets, extended, wordLeft };
  } catch (error) {
    return { error: String(error) };
  }
})()
