(() => {
  try {
    const target = document.getElementById(location.hash.slice(1) || "editable");
    target?.focus();
    document.getElementById("reference").textContent = new URLSearchParams(location.search).get("ref") ?? "";
    return document.activeElement?.id;
  } catch (error) {
    return String(error);
  }
})()
