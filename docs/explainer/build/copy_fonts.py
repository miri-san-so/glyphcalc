#!/usr/bin/env python3
"""Copy the shipped WOFF2 fonts into docs/explainer/fonts (the one step to repeat after a font update).

Usage: python3 build/copy_fonts.py [FONT_ROOT]
FONT_ROOT defaults to EXPLAINER_FONT_ROOT, else the checkout's glyphcalc folder; it must hold fonts/.
Standard library only, so it runs without the generator's virtualenv.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(os.path.dirname(HERE), "fonts")
DEFAULT_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "glyphcalc"))
FILES = ("GlyphCalc-Regular.woff2", "GlyphCalc-Strict.woff2")


def main():
    """Copy each WOFF2 and print its old and new size."""
    try:
        root = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("EXPLAINER_FONT_ROOT", DEFAULT_ROOT)
        os.makedirs(TARGET, exist_ok=True)
        for name in FILES:
            source = os.path.join(root, "fonts", name)
            target = os.path.join(TARGET, name)
            before = os.path.getsize(target) if os.path.exists(target) else 0
            shutil.copyfile(source, target)
            print(f"{name}: {before:,} -> {os.path.getsize(target):,} bytes (from {source})")
    except Exception as error:
        raise SystemExit(f"copy_fonts failed: {error}") from error


if __name__ == "__main__":
    main()
