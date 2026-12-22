(() => {
  try {
    const selection = window.getSelection();
    const active = document.activeElement;
    if (active?.tagName === "TEXTAREA" || active?.tagName === "INPUT") return { selectionStart: active.selectionStart, value: active.value };
    return { focusOffset: selection?.focusOffset, text: document.getElementById("editable")?.textContent };
  } catch (error) {
    return { error: String(error) };
  }
})()
