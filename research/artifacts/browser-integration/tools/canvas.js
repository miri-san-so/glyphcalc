(async () => {
  try {
    await document.fonts.load("30px S", "0123456789+= ");
    await document.fonts.load("30px G", "0123456789+=");
    const context = document.getElementById("board").getContext("2d");
    context.font = "30px S";
    context.fillText("12 3+4=", 5, 40);
    const probeWidth = context.measureText("12 3+4=").width;
    context.font = "30px G";
    context.fillText("129+871=", 5, 100);
    const prototypeWidth = context.measureText("129+871=").width;
    context.letterSpacing = "1px";
    context.fillText("129+871=", 360, 100);
    return { probeWidthEm: probeWidth / 30, prototypeWidthEm: prototypeWidth / 30 };
  } catch (error) {
    return { error: String(error) };
  }
})()
