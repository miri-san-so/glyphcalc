#!/usr/bin/env python3
"""Build the thesis from its chapter files.

Concatenates thesis/[0-9][0-9]-*.md (sorted) into <out-dir>/thesis.md and
renders <out-dir>/thesis.html with the Python `markdown` package (extensions
tables, toc, fenced_code), with a table of contents at the top and embedded CSS.

Usage:
    python3 thesis/build_thesis.py [--out-dir DIR] [--check]

    --out-dir DIR  output folder (default: build/ next to this script)
    --check        verify the HTML exists and print character count,
                   chapter count and number of table-of-contents entries

Paths are resolved relative to this script, so any working directory works.
"""

import argparse
import re
import sys
from pathlib import Path

import markdown

CHAPTER_GLOB = "[0-9][0-9]-*.md"
DEFAULT_OUT_NAME = "build"
MD_NAME = "thesis.md"
HTML_NAME = "thesis.html"
ENCODING = "utf-8"
SEPARATOR = "\n\n---\n\n"
TITLE = "GlyphCalc: Arithmetic in Font Shaping (Thesis)"
EXTENSIONS = ["tables", "toc", "fenced_code"]
TOC_MARKER = "[TOC]"
TOC_LINK_PATTERN = re.compile(r'<a href="#')
ERROR_PREFIX = "build_thesis error in "
CSS = """
body { font-family: Georgia, 'Times New Roman', serif; max-width: 46em;
  margin: 2em auto; padding: 0 1em; line-height: 1.55; color: #222; }
h1, h2, h3, h4 { line-height: 1.25; }
table { border-collapse: collapse; display: block; overflow-x: auto; margin: 1em 0; }
th, td { border: 1px solid #999; padding: 0.3em 0.6em; text-align: left; }
th { background: #f0f0f0; }
code, pre { font-family: Menlo, Consolas, monospace; font-size: 0.9em; }
pre { background: #f6f6f6; padding: 0.8em; overflow-x: auto; border: 1px solid #ddd; }
code { background: #f6f6f6; }
pre code { background: none; }
.toc { border: 1px solid #ddd; padding: 0.5em 1.5em; background: #fafafa; }
@media print { body { max-width: none; margin: 0; } pre, table { page-break-inside: avoid; } }
"""


def _log_error(function_name, error):
    """Write an error line to stderr.

    @param function_name {str} name of the failing function
    @param error {Exception} the caught exception
    @returns {None}
    """
    try:
        print(ERROR_PREFIX + function_name + ": " + str(error), file=sys.stderr)
    except Exception:
        pass


def _find_chapters(thesis_dir):
    """Return the sorted chapter files in the thesis folder.

    @param thesis_dir {Path} folder holding the chapter files
    @returns {list[Path]} sorted chapter paths
    """
    try:
        return sorted(thesis_dir.glob(CHAPTER_GLOB))
    except Exception as error:
        _log_error("_find_chapters", error)
        raise


def _concatenate(chapters):
    """Join chapter texts with a horizontal-rule separator.

    @param chapters {list[Path]} chapter files
    @returns {str} combined markdown
    """
    try:
        texts = [chapter.read_text(encoding=ENCODING).strip() for chapter in chapters]
        return SEPARATOR.join(texts) + "\n"
    except Exception as error:
        _log_error("_concatenate", error)
        raise


def _render(markdown_text):
    """Render markdown to a full HTML document with a leading table of contents.

    @param markdown_text {str} combined markdown
    @returns {tuple[str, str]} (html document, toc html)
    """
    try:
        renderer = markdown.Markdown(extensions=EXTENSIONS)
        body = renderer.convert(TOC_MARKER + "\n\n" + markdown_text)
        toc_html = renderer.toc
        if TOC_MARKER in body:
            body = body.replace("<p>" + TOC_MARKER + "</p>", toc_html, 1)
        document = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<title>" + TITLE + "</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
            + body + "\n</body>\n</html>\n"
        )
        return document, toc_html
    except Exception as error:
        _log_error("_render", error)
        raise


def _build(out_dir):
    """Build thesis.md and thesis.html in the output folder.

    @param out_dir {Path} output folder (created if missing)
    @returns {tuple[int, int, str]} (chapter count, html characters, toc html)
    """
    try:
        thesis_dir = Path(__file__).resolve().parent
        chapters = _find_chapters(thesis_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        combined = _concatenate(chapters)
        (out_dir / MD_NAME).write_text(combined, encoding=ENCODING)
        document, toc_html = _render(combined)
        (out_dir / HTML_NAME).write_text(document, encoding=ENCODING)
        return len(chapters), len(document), toc_html
    except Exception as error:
        _log_error("_build", error)
        raise


def _check_ids(html_path):
    """Verify that heading ids in the HTML are unique.

    @param html_path {Path} rendered html file
    @returns {list[str]} duplicated ids (empty when all unique)
    """
    try:
        text = html_path.read_text(encoding=ENCODING)
        ids = re.findall(r'<h[1-6] id="([^"]+)"', text)
        seen = set()
        duplicates = []
        for heading_id in ids:
            if heading_id in seen:
                duplicates.append(heading_id)
            seen.add(heading_id)
        return duplicates
    except Exception as error:
        _log_error("_check_ids", error)
        raise


def main(argv=None):
    """Command-line entry point.

    @param argv {list[str]|None} arguments (defaults to sys.argv)
    @returns {int} process exit code, 0 on success
    """
    try:
        default_out = Path(__file__).resolve().parent / DEFAULT_OUT_NAME
        parser = argparse.ArgumentParser(description="Build thesis.md and thesis.html.")
        parser.add_argument("--out-dir", default=str(default_out), help="output folder")
        parser.add_argument("--check", action="store_true", help="verify output and print sizes")
        args = parser.parse_args(argv)
        out_dir = Path(args.out_dir).resolve()
        chapter_count, char_count, toc_html = _build(out_dir)
        print("wrote " + str(out_dir / MD_NAME) + " and " + str(out_dir / HTML_NAME))
        if args.check:
            html_path = out_dir / HTML_NAME
            if not html_path.is_file():
                print("missing " + str(html_path), file=sys.stderr)
                return 1
            toc_count = len(TOC_LINK_PATTERN.findall(toc_html))
            duplicates = _check_ids(html_path)
            print("characters: " + str(char_count))
            print("chapters: " + str(chapter_count))
            print("toc entries: " + str(toc_count))
            print("duplicate heading ids: " + (", ".join(duplicates) if duplicates else "none"))
        return 0
    except Exception as error:
        _log_error("main", error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
