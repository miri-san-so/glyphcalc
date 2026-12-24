"""RT8-N: read the PDFs of pdf_attack.py with PDFium (Chrome's PDF engine, via pypdfium2) and pypdf.

For every engine and style it compares default against shared: PDFium page renders (pixel hash), PDFium text, PDFium
search for "1000", and pypdf text.

Usage: PYTHONPATH=<dir with pypdfium2, pypdf> python3 second_readers.py PDF_DIR
"""

import hashlib
import json
import os
import sys

RENDER_SCALE = 2


def pdfium_read(pdf_path):
    """Return PDFium's text lines, per-page render hashes and "1000" search hits.

    Args:
        pdf_path: PDF file.
    """
    try:
        import pypdfium2 as pdfium

        document = pdfium.PdfDocument(pdf_path)
        lines = []
        hashes = []
        hits = 0
        for page_index in range(len(document)):
            page = document[page_index]
            text_page = page.get_textpage()
            lines.extend(line for line in text_page.get_text_bounded().splitlines() if line.strip())
            searcher = text_page.search("1000")
            while searcher.get_next():
                hits += 1
            bitmap = page.render(scale=RENDER_SCALE)
            hashes.append(hashlib.sha256(bytes(bitmap.buffer)).hexdigest())
            bitmap.to_pil().save(pdf_path[:-4] + f"-pdfium-p{page_index + 1}.png") if hasattr(bitmap, "to_pil") and _has_pil() else None
        return {"lines": lines, "render": hashes, "hits_1000": hits}
    except Exception as error:
        raise RuntimeError(f"pdfium_read({pdf_path}) failed: {error}") from error


def _has_pil():
    """Return True if Pillow is importable."""
    try:
        import PIL  # noqa: F401
        return True
    except Exception:
        return False


def pypdf_lines(pdf_path):
    """Return pypdf's extracted text lines.

    Args:
        pdf_path: PDF file.
    """
    try:
        from pypdf import PdfReader

        reader = PdfReader(pdf_path)
        return [line for page in reader.pages for line in (page.extract_text() or "").splitlines() if line.strip()]
    except Exception as error:
        raise RuntimeError(f"pypdf_lines({pdf_path}) failed: {error}") from error


def main():
    """Compare default and shared PDFs under PDFium and pypdf."""
    try:
        pdf_dir = sys.argv[1]
        rows = []
        detail = {}
        for style in ("Regular", "Strict"):
            for engine in ("chrome", "webkit", "firefox"):
                default_path = os.path.join(pdf_dir, f"default-{style}-{engine}.pdf")
                shared_path = os.path.join(pdf_dir, f"shared-{style}-{engine}.pdf")
                default_pdfium = pdfium_read(default_path)
                shared_pdfium = pdfium_read(shared_path)
                default_pypdf = pypdf_lines(default_path)
                shared_pypdf = pypdf_lines(shared_path)
                row = {
                    "style": style, "engine": engine,
                    "pdfium_text_equal": default_pdfium["lines"] == shared_pdfium["lines"],
                    "pdfium_render_equal": default_pdfium["render"] == shared_pdfium["render"],
                    "pdfium_hits_1000": [default_pdfium["hits_1000"], shared_pdfium["hits_1000"]],
                    "pypdf_text_equal": default_pypdf == shared_pypdf,
                }
                detail[f"{style}/{engine}"] = {"pdfium_default": default_pdfium["lines"],
                                               "pdfium_shared": shared_pdfium["lines"],
                                               "pypdf_default": default_pypdf, "pypdf_shared": shared_pypdf}
                rows.append(row)
                print(json.dumps(row))
        with open(os.path.join(pdf_dir, "second_readers.json"), "w", encoding="utf-8") as handle:
            json.dump({"rows": rows, "detail": detail}, handle, ensure_ascii=False, indent=1)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
