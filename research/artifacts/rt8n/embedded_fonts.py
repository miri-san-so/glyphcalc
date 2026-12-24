"""Dump the embedded font programs (FontFile2) of a PDF and summarize their post and cmap tables.

Usage: python3 embedded_fonts.py PDF OUT_DIR
"""

import io
import os
import sys

from fontTools.ttLib import TTFont


def embedded_programs(pdf_path):
    """Yield (base font name, font program bytes) for every FontFile2 in the PDF.

    Args:
        pdf_path: PDF file.
    """
    try:
        from pdfminer.pdfdocument import PDFDocument
        from pdfminer.pdfparser import PDFParser
        from pdfminer.pdftypes import resolve1

        programs = []
        with open(pdf_path, "rb") as handle:
            document = PDFDocument(PDFParser(handle))
            for xref in document.xrefs:
                for object_id in xref.get_objids():
                    try:
                        value = resolve1(document.getobj(object_id))
                    except Exception:
                        continue
                    if isinstance(value, dict) and "FontFile2" in value:
                        stream = resolve1(value["FontFile2"])
                        programs.append((str(value.get("FontName")), stream.get_data(), int(resolve1(value.get("Flags", 0)))))
        return programs
    except Exception as error:
        raise RuntimeError(f"embedded_programs({pdf_path}) failed: {error}") from error


def main():
    """Print a summary per embedded font and save each program."""
    try:
        pdf_path, out_dir = sys.argv[1], sys.argv[2]
        os.makedirs(out_dir, exist_ok=True)
        for index, (font_name, data, flags) in enumerate(embedded_programs(pdf_path)):
            out_path = os.path.join(out_dir, f"{os.path.basename(pdf_path)}.{index}.ttf")
            with open(out_path, "wb") as handle:
                handle.write(data)
            font = TTFont(io.BytesIO(data))
            tables = sorted(font.keys())
            post_format = font["post"].formatType if "post" in font else None
            order = font.getGlyphOrder()
            cmaps = [(table.platformID, table.platEncID, table.format, len(table.cmap)) for table in font["cmap"].tables] if "cmap" in font else []
            print(font_name, "flags", flags, "glyphs", len(order), "post", post_format, "cmaps", cmaps,
                  "names sample", order[:12], "tables", tables)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
