(async () => {
  try {
    await document.fonts.load("24px N20", "0123456789+=");
    const host = document.getElementById("host");
    const results = {};
    for (const kind of ["textarea", "editable"]) {
      const field = document.createElement(kind === "textarea" ? "textarea" : "div");
      if (kind !== "textarea") field.contentEditable = "true";
      field.style.cssText = "font-family:N20;font-size:24px;white-space:pre;width:900px;height:110px;display:block;border:1px solid #999;margin:4px";
      const initial = "123+877=\n55555+44445=\n";
      if (kind === "textarea") field.value = initial; else field.textContent = initial;
      host.appendChild(field);
      field.focus();
      void field.offsetHeight;
      if (kind === "textarea") field.setSelectionRange(initial.length, initial.length);
      else window.getSelection().collapse(field.firstChild, initial.length);
      const timings = [];
      for (const character of "99999999999999999999+1=") {
        const startTime = performance.now();
        document.execCommand("insertText", false, character);
        void field.offsetHeight;
        timings.push(Math.round((performance.now() - startTime) * 100) / 100);
      }
      results[kind] = timings.slice(-3);
    }
    return results;
  } catch (error) {
    return { error: String(error) };
  }
})()
