"""Shared helpers of the RT4-B engine attack: run the budget-override probes, decode, classify.

The probes (build_rt4probes.sh) are the six HarfBuzz versions of the version matrix with one patch:
the per-shaping budget (max_ops, max_len) can be replaced per case, and the probe reports the budget
and the ops left. Decoding and classification reuse the project's own test code
(glyphcalc/tests/testlib.py, glyphcalc/tests/test_abort_safety.py), so "WRONG" here means exactly what
it means in the D37 abort test.
"""

import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GLYPHCALC = os.path.join(REPO, "glyphcalc")
TESTS_DIR = os.path.join(GLYPHCALC, "tests")
sys.path.insert(0, TESTS_DIR)

import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
from testlib import constants  # noqa: E402

BIN_DIR = os.environ.get("RT4_BIN_DIR", os.path.join(HERE, "build", "bin"))
PROBE_PREFIX = "rt4probe-"
VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
STYLE_REGULAR = "Regular"
STYLE_STRICT = "Strict"
FONT_PATHS = {style: os.path.join(GLYPHCALC, "fonts", f"GlyphCalc-{style}.ttf") for style in (STYLE_REGULAR, STYLE_STRICT)}
DISPLAY_PATHS = {style: os.path.join(GLYPHCALC, "build", f"GlyphCalc-{style}.display.json")
                 for style in (STYLE_REGULAR, STYLE_STRICT)}
BOUNDARY = {STYLE_REGULAR: constants.BOUNDARY_LOOSE, STYLE_STRICT: constants.BOUNDARY_STRICT}
VERSION_PREFIX = "VERSION\t"
FIELD_SEPARATOR = "\t"
GLYPH_SEPARATOR = "|"
CLUSTER_SEPARATOR = "="
OPS_PREFIX = "!"
LEN_PREFIX = "~"
UNLIMITED_OPS = 1 << 30
OUTCOME_CORRECT = test_abort_safety.OUTCOME_CORRECT
OUTCOME_NO_RESULT = test_abort_safety.OUTCOME_NO_RESULT
OUTCOME_PARTIAL = test_abort_safety.OUTCOME_PARTIAL
OUTCOME_WRONG = test_abort_safety.OUTCOME_WRONG
SCRATCH_DIR = os.environ.get("RT4_SCRATCH", tempfile.gettempdir())


class Shaped:
    """One probe result: status, budget, ops left, max_len, glyph names and clusters."""

    def __init__(self, status, ops_budget, ops_left, max_len, names, clusters):
        """Store the fields.

        Args:
            status: True if hb_shape_full succeeded.
            ops_budget: max_ops at the start of shaping.
            ops_left: max_ops at the end of shaping.
            max_len: max_len in force.
            names: glyph names.
            clusters: cluster per glyph.
        """
        try:
            self.status = status
            self.ops_budget = ops_budget
            self.ops_left = ops_left
            self.max_len = max_len
            self.names = names
            self.clusters = clusters
        except Exception as error:
            raise RuntimeError(f"Shaped.__init__ failed: {error}") from error

    @property
    def ops_used(self):
        """Ops charged by the engine during this shaping."""
        try:
            return self.ops_budget - self.ops_left
        except Exception as error:
            raise RuntimeError(f"Shaped.ops_used failed: {error}") from error


def probe_path(version):
    """Return the path of the probe binary for one HarfBuzz version.

    Args:
        version: e.g. "15.2.0".
    """
    try:
        path = os.path.join(BIN_DIR, PROBE_PREFIX + version)
        if not os.path.exists(path):
            raise FileNotFoundError(f"{path} missing: run build_rt4probes.sh")
        return path
    except Exception as error:
        raise RuntimeError(f"probe_path({version}) failed: {error}") from error


def case_line(text, max_ops=None, max_len=None):
    """Return one probe case line (optional budget prefixes, then hexadecimal code points).

    Args:
        text: the input text.
        max_ops: optional max_ops override.
        max_len: optional max_len override.
    """
    try:
        prefix = ""
        if max_ops is not None:
            prefix += f"{OPS_PREFIX}{int(max_ops)} "
        if max_len is not None:
            prefix += f"{LEN_PREFIX}{int(max_len)} "
        return prefix + " ".join(f"{ord(character):x}" for character in text)
    except Exception as error:
        raise RuntimeError(f"case_line failed: {error}") from error


def parse_output_line(line):
    """Parse one probe output line into a Shaped.

    Args:
        line: "<status>\\t<budget>\\t<left>\\t<max_len>\\t<glyphs>".
    """
    try:
        fields = line.split(FIELD_SEPARATOR, 4)
        names, clusters = [], []
        if len(fields) > 4 and fields[4]:
            for item in fields[4].split(GLYPH_SEPARATOR):
                name, cluster = item.rsplit(CLUSTER_SEPARATOR, 1)
                # Shipped fonts name internal glyphs `uniXXXX.<internal>` (RT4-C C-1): decode by internal name.
                converter = getattr(constants, "internal_glyph_name", None)
                names.append(converter(name) if converter else name)
                clusters.append(int(cluster))
        return Shaped(fields[0] == "1", int(fields[1]), int(fields[2]), int(fields[3]), names, clusters)
    except Exception as error:
        raise RuntimeError(f"parse_output_line({line[:80]!r}) failed: {error}") from error


def run_probe(version, style, cases, features=None, timeout=3600):
    """Shape many cases with one probe process; return a list of Shaped.

    Args:
        version: HarfBuzz version.
        style: STYLE_REGULAR or STYLE_STRICT (or a font path).
        cases: list of (text, max_ops, max_len) tuples or plain texts.
        features: optional comma-separated feature string, e.g. "ss01".
        timeout: seconds.
    """
    try:
        font_path = FONT_PATHS.get(style, style)
        lines = []
        for case in cases:
            if isinstance(case, str):
                lines.append(case_line(case))
            else:
                lines.append(case_line(*case))
        with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=SCRATCH_DIR, delete=False, encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
            cases_path = handle.name
        try:
            command = [probe_path(version), font_path, cases_path] + ([features] if features else [])
            completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=True)
        finally:
            os.unlink(cases_path)
        output = [line for line in completed.stdout.splitlines() if not line.startswith(VERSION_PREFIX)]
        if len(output) != len(cases):
            raise RuntimeError(f"expected {len(cases)} lines, got {len(output)}")
        return [parse_output_line(line) for line in output]
    except Exception as error:
        raise RuntimeError(f"run_probe({version}, {len(cases)} cases) failed: {error}") from error


class Judge:
    """Decode shaped glyphs as a reader sees them and classify them per expression (D37)."""

    def __init__(self, style):
        """Load the oracle and display map of one style.

        Args:
            style: STYLE_REGULAR or STYLE_STRICT.
        """
        try:
            widths, self.display_map = testlib.load_display_map(DISPLAY_PATHS[style])
            self.oracle = testlib.Oracle(widths, BOUNDARY[style])
        except Exception as error:
            raise RuntimeError(f"Judge({style}) failed: {error}") from error

    def visible(self, shaped, text):
        """Return the visible text of one shaping (hidden glyphs removed).

        Args:
            shaped: Shaped.
            text: input text.
        """
        try:
            decoded = testlib.decode_glyphs(shaped.names, shaped.clusters, text, self.display_map)
            return test_abort_safety.visible_text(decoded, False)
        except Exception as error:
            raise RuntimeError(f"Judge.visible failed: {error}") from error

    def classify(self, shaped, text):
        """Return (outcome, visible text) for one shaping.

        Args:
            shaped: Shaped.
            text: input text.
        """
        try:
            seen = self.visible(shaped, text)
            return test_abort_safety.classify(seen, text, self.oracle), seen
        except Exception as error:
            raise RuntimeError(f"Judge.classify failed: {error}") from error

    def expected(self, text):
        """Return the oracle's rendering of a line.

        Args:
            text: input text.
        """
        try:
            return self.oracle.render(text)
        except Exception as error:
            raise RuntimeError(f"Judge.expected failed: {error}") from error
