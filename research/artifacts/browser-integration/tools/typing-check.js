(async () => {
  try {
    await document.fonts.load("16px N100", "0123456789+=");
    const host = document.getElementById("host");
    const field = document.createElement("textarea");
    field.style.cssText = "font-family:N100;font-size:16px;white-space:pre;width:900px;height:300px";
    host.appendChild(field);
    field.focus();
    void field.scrollHeight;
    const operand = "9".repeat(100);
    const timings = {};
    let startTime = performance.now();
    document.execCommand("insertText", false, `${operand}+${operand}`);
    void field.scrollHeight;
    timings.insertWithoutEquals = performance.now() - startTime;
    startTime = performance.now();
    document.execCommand("insertText", false, "=");
    void field.scrollHeight;
    timings.typeEquals = performance.now() - startTime;
    startTime = performance.now();
    field.value = `${operand}+${operand.replace(/9/g, "8")}=`;
    void field.scrollHeight;
    void field.scrollWidth;
    timings.setValueFull = performance.now() - startTime;
    return timings;
  } catch (error) {
    return { error: String(error) };
  }
})()
