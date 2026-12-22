(async () => {
  try {
    await document.fonts.load("24px G", "0123456789+=");
    await document.fonts.load("24px GR", "0123456789+=");
    const host = document.getElementById("reference");
    host.style.fontFamily = "G";
    host.style.height = "auto";
    const cases = [
      ["textContent set", (element) => { element.textContent = "123+877"; void element.offsetHeight; element.textContent = "123+877="; }],
      ["text node appendData", (element) => { element.textContent = "123+877"; void element.offsetHeight; element.firstChild.appendData("="); }],
      ["append new text node", (element) => { element.textContent = "123+877"; void element.offsetHeight; element.appendChild(document.createTextNode("=")); }],
      ["edit operand (data)", (element) => { element.textContent = "123+877="; void element.offsetHeight; element.firstChild.data = "123+878="; }],
      ["font swap G->GR after", (element) => { element.textContent = "123+877"; void element.offsetHeight; element.textContent = "123+877="; void element.offsetHeight; element.style.fontSize = "25px"; }],
    ];
    for (const [label, mutate] of cases) {
      for (const familyName of ["G", "GR"]) {
        const row = document.createElement("div");
        row.style.cssText = `font-family:${familyName};font-size:24px;white-space:pre`;
        document.body.appendChild(document.createTextNode(`${label} [${familyName}]`));
        document.body.appendChild(row);
        mutate(row);
      }
    }
    return "ok";
  } catch (error) {
    return String(error);
  }
})()
