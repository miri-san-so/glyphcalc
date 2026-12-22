(async () => {
  try {
    await document.fonts.load("24px G", "0123456789+=");
    for (const fieldId of ["area", "line"]) {
      const field = document.getElementById(fieldId);
      field.value = "123+877";
      void field.offsetHeight;
      void field.scrollWidth;
      field.value = "123+877=";
    }
    const editable = document.getElementById("editable");
    editable.textContent = "123+877";
    void editable.offsetHeight;
    editable.firstChild.data = "123+877=";
    return "ok";
  } catch (error) {
    return String(error);
  }
})()
