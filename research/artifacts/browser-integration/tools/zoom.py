"""Crop horizontal bands from screenshots and stack them, enlarged, into one sheet."""
import sys
from PIL import Image


def build_sheet(output_path, band_specs, scale):
    """band_specs: list of (path, top, bottom, left, right)."""
    try:
        crops = []
        for path, top, bottom, left, right in band_specs:
            crop = Image.open(path).crop((left, top, right, bottom))
            crops.append(crop.resize((crop.width * scale, crop.height * scale), Image.NEAREST))
        sheet = Image.new("RGB", (max(c.width for c in crops), sum(c.height + 6 for c in crops)), "#888")
        offset = 0
        for crop in crops:
            sheet.paste(crop, (0, offset))
            offset += crop.height + 6
        sheet.save(output_path)
    except Exception as error:
        print("build_sheet failed", error)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    output = arguments[0]
    scale_factor = int(arguments[1])
    specs = []
    for spec in arguments[2:]:
        path, top, bottom, left, right = spec.split(",")
        specs.append((path, int(top), int(bottom), int(left), int(right)))
    build_sheet(output, specs, scale_factor)
