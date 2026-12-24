"""RT8-N attack 1: PDF text and PDF rendering of the shared-names font against the default (unique-names) font.

For each font set (default, shared) and style (Regular, Strict) it builds one HTML page with many lines (results,
decimals with bars, the cut marker, `=?`, signs, long numbers, prose, ss01, ss02), prints it with Chrome (Skia,
tagged), WebKit (WKWebView createPDF, Quartz) and Firefox (BiDi print, Quartz on macOS), then:

  - extracts text with PDFKit (`PDFDocument.string`), plain pdfminer, and the ActualText-aware pdfminer extractor
    of tests/test_pdf_text.py;
  - searches each PDF with PDFKit for "1000" and for the typed "129+871=";
  - rasterizes every page with CoreGraphics (CGPDFDocument) at 2x and compares the shared PDF's pixels with the
    default PDF's pixels (a font whose glyphs were looked up by NAME in the PDF would draw the wrong glyph).

Usage:
    python3 pdf_attack.py --default-dir DIR --shared-dir DIR --out-dir DIR

Writes OUT/report.json, the HTML pages, the PDFs, and PNG renders of each page.
"""

import argparse
import asyncio
import hashlib
import html
import json
import os
import sys
import tempfile

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_pdf_text as pdf_text  # noqa: E402
from testlib import constants  # noqa: E402

FONT_FAMILY = "GlyphCalcRt8"
LONG_SEVENS = "7" * (constants.DEFAULT_MAX_DIGITS + 1)
LINES = {
    "Regular": [
        ("plain", "129+871="),
        ("plain", "The bill was 129+871= dollars in total."),
        ("plain", "3-5="),
        ("plain", "Balance -3+5= today"),
        ("plain", "7\u22129="),
        ("plain", "6\u00d77="),
        ("plain", "512*512="),
        ("plain", "17/5="),
        ("plain", "10/3="),
        ("plain", "1/7="),
        ("plain", "22/7="),
        ("plain", "1000/37="),
        ("plain", "1/97="),
        ("plain", "17/50="),
        ("plain", "1.5+2.25="),
        ("plain", "0.1+0.2="),
        ("plain", "sum -1.25+0.5\u22123+9.99999999="),
        ("plain", "1-2+3-4="),
        ("plain", "99999999999999999999+1="),
        ("small", "12345678901234567890123456789012345678901234567890+1="),
        ("small", "12345678901234567890*98765432109876543210="),
        ("plain", "3\u00d7" + LONG_SEVENS + "= end"),
        ("plain", "x=? 2+2=5"),
        ("plain", "2+2= 5"),
        ("plain", "12+30= 7-9= 6\u00d77="),
        ("plain", "hello world 1000"),
        ("ss01", "129+871="),
        ("ss01", "6\u00d77="),
        ("ss02", "17/5="),
        ("ss02", "1000/37="),
        ("ss02", "22/7="),
    ],
    "Strict": [
        ("plain", "=129+871="),
        ("plain", "The bill was =129+871= dollars."),
        ("plain", "=3-5="),
        ("plain", "=-3+5="),
        ("plain", "=10/3="),
        ("plain", "=1000/37="),
        ("plain", "=1/97="),
        ("plain", "=1.5+2.25="),
        ("plain", "=99999999999999999999+1="),
        ("plain", "=3\u00d7" + LONG_SEVENS + "= end"),
        ("plain", "129+871="),
        ("plain", "hello world 1000"),
        ("ss01", "=129+871="),
        ("ss02", "=17/5="),
    ],
}
CLASS_STYLES = {
    "plain": "",
    "small": "font-size: 12px;",
    "ss01": 'font-feature-settings: "ss01" 1;',
    "ss02": 'font-feature-settings: "ss02" 1;',
}
RENDER_SCALE = 2.0
SEARCH_TERMS = ("1000", "129+871=", "871")


def build_page(font_path, style, page_path):
    """Write the HTML page of one style with the given font embedded as a data: URL.

    Args:
        font_path: WOFF2 file.
        style: "Regular" or "Strict".
        page_path: destination HTML.
    """
    try:
        import base64

        with open(font_path, "rb") as handle:
            font_data = base64.b64encode(handle.read()).decode()
        rows = "\n".join(f'<p class="{kind}">{html.escape(text)}</p>' for kind, text in LINES[style])
        class_rules = "\n".join(f"p.{kind} {{ {rule} }}" for kind, rule in CLASS_STYLES.items())
        document = (
            '<!DOCTYPE html><html><head><meta charset="utf-8"><style>\n'
            f'@font-face {{ font-family: "{FONT_FAMILY}"; '
            f'src: url(data:font/woff2;base64,{font_data}) format("woff2"); font-display: block; }}\n'
            f'p {{ font-family: "{FONT_FAMILY}"; font-size: 22px; white-space: pre; margin: 4px 0; }}\n'
            f"{class_rules}\n</style></head><body>{rows}</body></html>"
        )
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(document)
    except Exception as error:
        raise RuntimeError(f"build_page({font_path}, {style}) failed: {error}") from error


def pdfkit_info(pdf_path):
    """Return PDFKit's text, page count and search hit counts for SEARCH_TERMS.

    Args:
        pdf_path: PDF file.
    """
    try:
        import Quartz
        from Foundation import NSURL

        document = Quartz.PDFDocument.alloc().initWithURL_(NSURL.fileURLWithPath_(pdf_path))
        text = document.string() or ""
        hits = {}
        for term in SEARCH_TERMS:
            found = document.findString_withOptions_(term, 0) or []
            hits[term] = len(found)
        return {"text": text, "pages": document.pageCount(), "search_hits": hits}
    except Exception as error:
        raise RuntimeError(f"pdfkit_info({pdf_path}) failed: {error}") from error


def render_pages(pdf_path, png_prefix):
    """Rasterize every page with CoreGraphics and return the SHA-256 of each page's RGBA bytes.

    Args:
        pdf_path: PDF file.
        png_prefix: path prefix for the PNG files written (one per page).
    """
    try:
        import Quartz
        from Foundation import NSURL

        document = Quartz.CGPDFDocumentCreateWithURL(NSURL.fileURLWithPath_(pdf_path))
        digests = []
        for page_number in range(1, Quartz.CGPDFDocumentGetNumberOfPages(document) + 1):
            page = Quartz.CGPDFDocumentGetPage(document, page_number)
            box = Quartz.CGPDFPageGetBoxRect(page, Quartz.kCGPDFMediaBox)
            width = int(box.size.width * RENDER_SCALE)
            height = int(box.size.height * RENDER_SCALE)
            color_space = Quartz.CGColorSpaceCreateDeviceRGB()
            context = Quartz.CGBitmapContextCreate(None, width, height, 8, width * 4, color_space,
                                                   Quartz.kCGImageAlphaPremultipliedLast)
            Quartz.CGContextSetRGBFillColor(context, 1, 1, 1, 1)
            Quartz.CGContextFillRect(context, Quartz.CGRectMake(0, 0, width, height))
            Quartz.CGContextScaleCTM(context, RENDER_SCALE, RENDER_SCALE)
            Quartz.CGContextDrawPDFPage(context, page)
            image = Quartz.CGBitmapContextCreateImage(context)
            provider_data = Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image))
            digests.append(hashlib.sha256(bytes(provider_data)).hexdigest())
            png_url = NSURL.fileURLWithPath_(f"{png_prefix}-p{page_number}.png")
            destination = Quartz.CGImageDestinationCreateWithURL(png_url, "public.png", 1, None)
            Quartz.CGImageDestinationAddImage(destination, image, None)
            Quartz.CGImageDestinationFinalize(destination)
        return digests
    except Exception as error:
        raise RuntimeError(f"render_pages({pdf_path}) failed: {error}") from error


def font_dictionaries(pdf_path):
    """Return a summary of each font resource in the PDF (Subtype, BaseFont, Encoding, CIDToGIDMap, ToUnicode).

    Args:
        pdf_path: PDF file.
    """
    try:
        from pdfminer.pdfdocument import PDFDocument
        from pdfminer.pdfparser import PDFParser
        from pdfminer.pdftypes import resolve1

        summary = []
        with open(pdf_path, "rb") as handle:
            document = PDFDocument(PDFParser(handle))
            seen = set()
            for xref in document.xrefs:
                for object_id in xref.get_objids():
                    if object_id in seen:
                        continue
                    seen.add(object_id)
                    try:
                        value = resolve1(document.getobj(object_id))
                    except Exception:
                        continue
                    if isinstance(value, dict) and str(value.get("Type")) == "/'Font'":
                        entry = {key: str(resolve1(value.get(key)))[:120] for key in
                                 ("Subtype", "BaseFont", "Encoding", "CIDToGIDMap")}
                        entry["has_ToUnicode"] = "ToUnicode" in value
                        descendants = resolve1(value.get("DescendantFonts"))
                        if descendants:
                            descendant = resolve1(descendants[0])
                            entry["descendant_subtype"] = str(descendant.get("Subtype"))
                            entry["descendant_CIDToGIDMap"] = str(resolve1(descendant.get("CIDToGIDMap")))[:60]
                        summary.append(entry)
        return summary
    except Exception as error:
        raise RuntimeError(f"font_dictionaries({pdf_path}) failed: {error}") from error


def actual_text_lines(pdf_path, quartz_rule):
    """Return the ActualText-aware extractor's lines (tests/test_pdf_text.py).

    Args:
        pdf_path: PDF file.
        quartz_rule: drop zero-advance whitespace (Quartz PDFs).
    """
    try:
        pieces, spans = pdf_text.extract_pieces(pdf_path)
        return pdf_text.pieces_to_lines(pieces, quartz_rule), spans
    except Exception as error:
        raise RuntimeError(f"actual_text_lines({pdf_path}) failed: {error}") from error


def print_all(pages, out_dir):
    """Print every page with Chrome, WebKit and Firefox; return {(set, style, engine): pdf_path}.

    Args:
        pages: {(set, style): html_path}.
        out_dir: output directory.
    """
    try:
        pdfs = {}
        for (font_set, style), page_path in pages.items():
            pdf_path = os.path.join(out_dir, f"{font_set}-{style}-chrome.pdf")
            profile_dir = tempfile.mkdtemp(prefix="chrome-", dir=out_dir)
            pdf_text.with_retry(lambda: pdf_text.print_chrome(page_path, pdf_path, profile_dir), "chrome")
            pdfs[(font_set, style, "chrome")] = pdf_path
        pdf_text.ensure_webkit_helper()
        for (font_set, style), page_path in pages.items():
            pdf_path = os.path.join(out_dir, f"{font_set}-{style}-webkit.pdf")
            pdf_text.with_retry(lambda: pdf_text.print_webkit(page_path, pdf_path), "webkit")
            pdfs[(font_set, style, "webkit")] = pdf_path
        keys = list(pages)
        urls = ["file://" + os.path.abspath(pages[key]) for key in keys]
        firefox_paths = [os.path.join(out_dir, f"{key[0]}-{key[1]}-firefox.pdf") for key in keys]
        profile_dir = tempfile.mkdtemp(prefix="ff-", dir=out_dir)
        pdf_text.with_retry(lambda: asyncio.run(pdf_text.firefox_print_async(urls, firefox_paths, profile_dir)),
                            "firefox")
        for key, pdf_path in zip(keys, firefox_paths):
            pdfs[(key[0], key[1], "firefox")] = pdf_path
        return pdfs
    except Exception as error:
        raise RuntimeError(f"print_all failed: {error}") from error


def main():
    """Run the attack and write the report."""
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--default-dir", required=True)
        parser.add_argument("--shared-dir", required=True)
        parser.add_argument("--out-dir", required=True)
        parser.add_argument("--shared-prefix", default="GlyphCalc-",
                            help="file prefix of the shared fonts (GlyphCalcShared- for a --variant-name build)")
        parser.add_argument("--skip-print", action="store_true", help="reuse PDFs already in --out-dir")
        arguments = parser.parse_args()
        os.makedirs(arguments.out_dir, exist_ok=True)
        fonts = {
            "default": {style: os.path.join(arguments.default_dir, f"GlyphCalc-{style}.woff2") for style in LINES},
            "shared": {style: os.path.join(arguments.shared_dir, f"{arguments.shared_prefix}{style}.woff2") for style in LINES},
        }
        pages = {}
        for font_set, by_style in fonts.items():
            for style, font_path in by_style.items():
                page_path = os.path.join(arguments.out_dir, f"{font_set}-{style}.html")
                build_page(font_path, style, page_path)
                pages[(font_set, style)] = page_path
        if arguments.skip_print:
            pdfs = {(key[0], key[1], engine): os.path.join(arguments.out_dir, f"{key[0]}-{key[1]}-{engine}.pdf")
                    for key in pages for engine in ("chrome", "webkit", "firefox")}
        else:
            pdfs = print_all(pages, arguments.out_dir)
        report = {}
        for (font_set, style, engine), pdf_path in sorted(pdfs.items()):
            quartz = engine != "chrome"
            at_lines, spans = actual_text_lines(pdf_path, quartz)
            kit = pdfkit_info(pdf_path)
            report[f"{font_set}/{style}/{engine}"] = {
                "pdfkit_lines": [line for line in kit["text"].splitlines() if line.strip()],
                "pdfkit_search_hits": kit["search_hits"],
                "pages": kit["pages"],
                "pdfminer_plain": pdf_text.plain_pdfminer_lines(pdf_path),
                "actualtext_lines": at_lines,
                "actualtext_spans": spans,
                "fonts": font_dictionaries(pdf_path),
                "render_sha256": render_pages(pdf_path, os.path.join(arguments.out_dir, f"{font_set}-{style}-{engine}")),
            }
        comparison = []
        for style in LINES:
            for engine in ("chrome", "webkit", "firefox"):
                default_entry = report[f"default/{style}/{engine}"]
                shared_entry = report[f"shared/{style}/{engine}"]
                row = {"style": style, "engine": engine}
                for field in ("pdfkit_lines", "pdfminer_plain", "actualtext_lines", "pdfkit_search_hits",
                              "render_sha256"):
                    row[field + "_equal"] = default_entry[field] == shared_entry[field]
                typed = [pdf_text.normalize_pdfkit(text) for _kind, text in LINES[style]]
                row["pdfkit_vs_typed_default"] = sum(
                    1 for line in default_entry["pdfkit_lines"] if pdf_text.normalize_pdfkit(line) in typed)
                row["pdfkit_vs_typed_shared"] = sum(
                    1 for line in shared_entry["pdfkit_lines"] if pdf_text.normalize_pdfkit(line) in typed)
                row["lines"] = len(LINES[style])
                comparison.append(row)
                print(json.dumps(row))
        with open(os.path.join(arguments.out_dir, "report.json"), "w", encoding="utf-8") as handle:
            json.dump({"comparison": comparison, "detail": report}, handle, ensure_ascii=False, indent=1)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
