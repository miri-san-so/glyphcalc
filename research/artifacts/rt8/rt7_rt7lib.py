#!/usr/bin/env python3
"""RT7 (red team round 7) shared helpers: shape a line with the v3.0 RC fonts (glyphcalc/fonts, the default
`=?` build) and with v2.1 (tag v2.1, extracted with `git show`), decode what a reader sees with the `=?` mark,
and compare with the marked Oracle (glyphcalc/tests/testlib.py).

Rendering convention of every RT7 script: a `=?` cell is written `=?` with the `?` replaced by MARK_TEXT
(U+2370, so it cannot be confused with a typed '?'); a result is wrapped in RESULT_OPEN / RESULT_CLOSE when
asked; pending blocks are U+25AE.
"""

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TESTS = os.path.join(REPO, "glyphcalc", "tests")
sys.path.insert(0, TESTS)

import test_abort_engines  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

SCRATCH_DEFAULT = "/private/tmp/claude-501/s/017868631822/scratchpad/rt7"
SCRATCH = os.environ.get("RT7_SCRATCH", SCRATCH_DEFAULT)
V21_TAG = "v2.1"
PROBES_DIR = os.environ.get("GLYPHCALC_ABORT_PROBES_DIR",
                            os.path.join(REPO, "glyphcalc", "tests", "hb_versions", "build", "abort", "bin"))
RESULTS = os.path.join(HERE, "results")
MARK_TEXT = "\u2370"
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
RELEASE_RC = "rc"
RELEASE_V21 = "v21"
RELEASES = (RELEASE_RC, RELEASE_V21)
PROBE_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
SWEEP_VERSIONS = ("2.6.4", "14.2.1", "15.2.0")
STRICT_PREFIX = "="
BLOCK = constants.DISPLAY_PENDING


def ensure_dir(path):
    """Create a directory if needed and return it.

    Args:
        path: directory path.
    """
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except Exception as error:
        raise RuntimeError(f"ensure_dir({path}) failed: {error}") from error


def extract_v21():
    """Extract the v2.1 fonts and display maps (tag v2.1) into the scratch directory once; return its root.
    """
    try:
        root = os.path.join(SCRATCH, "v21")
        for sub, names in (("fonts", ("GlyphCalc-Regular.ttf", "GlyphCalc-Strict.ttf")),
                           ("build", ("GlyphCalc-Regular.display.json", "GlyphCalc-Strict.display.json"))):
            ensure_dir(os.path.join(root, sub))
            for name in names:
                target = os.path.join(root, sub, name)
                if not os.path.exists(target):
                    blob = subprocess.run(["git", "-C", REPO, "show", f"{V21_TAG}:glyphcalc/{sub}/{name}"],
                                          capture_output=True, check=True).stdout
                    with open(target, "wb") as handle:
                        handle.write(blob)
        return root
    except Exception as error:
        raise RuntimeError(f"extract_v21 failed: {error}") from error


def font_paths(release, style):
    """Return {"ttf", "display_map"} of one release (RELEASE_RC or RELEASE_V21) and style.

    Args:
        release: RELEASE_RC or RELEASE_V21.
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        root = os.path.join(REPO, "glyphcalc") if release == RELEASE_RC else extract_v21()
        return {"ttf": os.path.join(root, "fonts", f"GlyphCalc-{style}.ttf"),
                "display_map": os.path.join(root, "build", f"GlyphCalc-{style}.display.json")}
    except Exception as error:
        raise RuntimeError(f"font_paths({release}, {style}) failed: {error}") from error


def style_prefix(style):
    """Return the start marker a Strict expression needs ('=' ), or '' for Regular.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        return STRICT_PREFIX if style == constants.STYLE_STRICT else ""
    except Exception as error:
        raise RuntimeError(f"style_prefix failed: {error}") from error


class Font:
    """One font (release, style) with its uharfbuzz shaper, display map and marked Oracle."""

    def __init__(self, release, style):
        """Load the font.

        Args:
            release: RELEASE_RC or RELEASE_V21.
            style: STYLE_REGULAR or STYLE_STRICT.
        """
        try:
            self.release, self.style = release, style
            self.paths = font_paths(release, style)
            self.widths, self.display_map = testlib.load_display_map(self.paths["display_map"])
            self.shaper = testlib.HarfBuzzShaper(self.paths["ttf"])
            self.boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            self.oracle = testlib.build_oracle_pattern(self.widths, self.boundary)
            self.oracle_ss02 = test_abort_safety.remainder_form_oracle(self.oracle)
            self.has_qmark = testlib.has_qmark(self.display_map)
        except Exception as error:
            raise RuntimeError(f"Font({release}, {style}) failed: {error}") from error

    def decode(self, names, clusters, text, mark_results=True):
        """Return what a reader sees for a glyph stream: `=?` written with MARK_TEXT, hidden glyphs removed.

        Args:
            names: glyph names (internal).
            clusters: clusters.
            text: input line.
            mark_results: wrap results in RESULT_OPEN / RESULT_CLOSE.
        """
        try:
            decoded = testlib.decode_glyphs(names, clusters, text, self.display_map, mark_results=mark_results,
                                            mark_qmark=True)
            decoded = test_abort_safety.visible_text(decoded, False)
            return decoded.replace(constants.QMARK_SENTINEL, MARK_TEXT)
        except Exception as error:
            raise RuntimeError(f"decode failed: {error}") from error

    def shape(self, text, features=None, mark_results=True):
        """Shape with uharfbuzz; return (seen text, aborted flag).

        Args:
            text: input line.
            features: feature dict or None.
            mark_results: wrap results in RESULT_OPEN / RESULT_CLOSE.
        """
        try:
            names, clusters, succeeded = self.shaper.shape_full(text, features)
            return self.decode(names, clusters, text, mark_results), not succeeded
        except Exception as error:
            raise RuntimeError(f"shape failed: {error}") from error

    def expected(self, text, ss02=False, mark_results=True):
        """Return the marked Oracle rendering (with MARK_TEXT where the Oracle wants `=?`).

        Args:
            text: input line.
            ss02: use the remainder-form Oracle.
            mark_results: wrap results in RESULT_OPEN / RESULT_CLOSE.
        """
        try:
            oracle = self.oracle_ss02 if ss02 else self.oracle
            rendered = oracle.render(text, mark_results=mark_results, mark_qmark=self.has_qmark)
            return rendered.replace(constants.QMARK_SENTINEL, MARK_TEXT)
        except Exception as error:
            raise RuntimeError(f"expected failed: {error}") from error


def strip_marks(seen):
    """Return a rendering without result brackets and without the `=?` mark (what classify() expects).

    Args:
        seen: rendering from Font.shape.
    """
    try:
        return seen.replace(testlib.RESULT_OPEN, "").replace(testlib.RESULT_CLOSE, "").replace(MARK_TEXT, "")
    except Exception as error:
        raise RuntimeError(f"strip_marks failed: {error}") from error


def marked_count(seen):
    """Return how many `=?` cells a rendering shows.

    Args:
        seen: rendering from Font.shape.
    """
    try:
        return seen.count(MARK_TEXT)
    except Exception as error:
        raise RuntimeError(f"marked_count failed: {error}") from error


def probe_path(version):
    """Return the rt4probe binary of one HarfBuzz version.

    Args:
        version: e.g. "15.2.0".
    """
    try:
        path = os.path.join(PROBES_DIR, test_abort_engines.PROBE_PREFIX + version)
        if not os.access(path, os.X_OK):
            raise FileNotFoundError(path)
        return path
    except Exception as error:
        raise RuntimeError(f"probe_path({version}) failed: {error}") from error


def probe_cases(version, font_path, cases, features="", fresh=True):
    """Run one real-engine probe on (text, max_ops or None, max_len or None) cases; return [(ok, names, clusters)].

    Args:
        version: HarfBuzz version.
        font_path: TTF path.
        cases: list of (text, max_ops, max_len); None keeps the engine default.
        features: comma-separated features ("ss02").
        fresh: a new buffer for every case (RT4_FRESH=1), so a line's max_len is its own.
    """
    try:
        work = ensure_dir(os.path.join(SCRATCH, "cases"))
        path = os.path.join(work, f"cases-{os.getpid()}-{time.time_ns()}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            for text, max_ops, max_len in cases:
                head = (f"!{max_ops} " if max_ops is not None else "") + (f"~{max_len} " if max_len is not None else "")
                handle.write(head + " ".join(f"{ord(character):x}" for character in text) + "\n")
        environment = dict(os.environ, **({"RT4_FRESH": "1"} if fresh else {}))
        command = [probe_path(version), font_path, path] + ([features] if features else [])
        completed = subprocess.run(command, capture_output=True, text=True, check=True, env=environment)
        os.unlink(path)
        results = []
        for line in completed.stdout.splitlines():
            if line.startswith(test_abort_engines.VERSION_LINE_PREFIX):
                continue
            fields = line.split("\t", 4)
            names, clusters = [], []
            if len(fields) > 4 and fields[4]:
                for item in fields[4].split("|"):
                    name, cluster = item.rsplit("=", 1)
                    names.append(constants.internal_glyph_name(name))
                    clusters.append(int(cluster))
            results.append((fields[0] == "1", names, clusters))
        if len(results) != len(cases):
            raise RuntimeError(f"expected {len(cases)} results, got {len(results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"probe_cases({version}) failed: {error}") from error


def short(text, limit=150):
    """Return a printable, shortened form of a line (long digit runs written as d×n).

    Args:
        text: a line.
        limit: maximum length of the result.
    """
    try:
        pieces, index = [], 0
        while index < len(text):
            end = index
            while end < len(text) and text[end] == text[index]:
                end += 1
            run = end - index
            character = text[index]
            visible = character if character.isprintable() and ord(character) < 0x2000 or character in (
                MARK_TEXT, BLOCK, testlib.RESULT_OPEN, testlib.RESULT_CLOSE) else f"<U+{ord(character):04X}>"
            pieces.append(f"{visible}{{{run}}}" if run > 6 else visible * run)
            index = end
        joined = "".join(pieces)
        return joined if len(joined) <= limit else joined[:limit - 3] + "..."
    except Exception as error:
        raise RuntimeError(f"short failed: {error}") from error
