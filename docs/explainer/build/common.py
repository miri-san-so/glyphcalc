"""Shared helpers for the explainer data generator (read-only use of the repo)."""
import json
import os
import sys

# The glyphcalc folder of the checkout this file lives in (docs/explainer/build -> ../../../glyphcalc), so the
# generators always read the code and constants of the same branch as the page.
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "glyphcalc"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "src"))

import uharfbuzz  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

import test_abort_safety  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

# Scratch folder (a fixed, kept folder under GLYPHCALC_SCRATCH or the system temp folder) for generated files (truncated fonts, data.json, grid_streams.json, explainer-data.json).
WORK = os.environ.get("EXPLAINER_WORK") or testlib.scratch_dir(constants.SCRATCH_LABEL_EXPLAINER, per_process=False)
os.makedirs(WORK, exist_ok=True)
# The budget-override HarfBuzz probes are build products, not tracked files: a fresh worktree has none, so this
# can point at another checkout's tests/hb_versions/build/abort/bin.
PROBE_DIR = os.environ.get("EXPLAINER_PROBE_DIR", os.path.join(REPO, "tests", "hb_versions", "build", "abort", "bin"))
# EXPLAINER_FONT_ROOT points at a snapshot holding fonts/ and build/ (e.g. exported from git HEAD), so a build
# that rewrites glyphcalc/fonts in place cannot change the font halfway through a run. Default: the repo.
FONT_ROOT = os.environ.get("EXPLAINER_FONT_ROOT", REPO)
FONT = os.path.join(FONT_ROOT, "fonts", "GlyphCalc-Regular.ttf")
DISPLAY = os.path.join(FONT_ROOT, "build", "GlyphCalc-Regular.display.json")
# The rlig lookups, in order: the top-level list minus the display-only ones (ss01, ss02, caps; v3 adds KDIV_FORM).
DISPLAY_ONLY = set(constants.display_lookups(constants.DEFAULT_DIV_DIGITS))
LOOKUPS = [name for name in constants.TOP_LEVEL_LOOKUPS if name not in DISPLAY_ONLY]


def truncated_paths(font_path, label):
    """Write truncated copies (first k rlig lookups) into WORK; return paths for k = 0..n.

    A cached copy is rebuilt when it is older than the source font, so a font change is never served stale.

    Args:
        font_path: source TTF.
        label: subdirectory name.
    """
    try:
        directory = os.path.join(WORK, label)
        os.makedirs(directory, exist_ok=True)
        id_names = constants.load_glyph_id_names(font_path)
        paths = []
        for count in range(len(LOOKUPS) + 1):
            path = os.path.join(directory, f"first-{count:02d}.ttf")
            if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(font_path):
                font = TTFont(font_path)
                for record in font["GSUB"].table.FeatureList.FeatureRecord:
                    if record.FeatureTag == "rlig":
                        if len(record.Feature.LookupListIndex) != len(LOOKUPS):
                            raise RuntimeError("rlig lookup count mismatch")
                        record.Feature.LookupListIndex = record.Feature.LookupListIndex[:count]
                        record.Feature.LookupCount = count
                font.save(path)
            # v3.1 (D62): the shipped fonts carry short `uXXXX.<n>` post names, so each truncated copy needs the
            # source font's glyph-ID map beside it (truncation keeps every glyph ID).
            if id_names is not None:
                with open(constants.glyph_ids_path(path), "w", encoding="utf-8") as map_file:
                    json.dump({constants.GLYPH_IDS_KEY: id_names}, map_file)
            paths.append(path)
        return paths
    except Exception as error:
        raise RuntimeError(f"truncated_paths failed: {error}") from error


class Shaper:
    """uharfbuzz shaper returning names, clusters, advances."""

    def __init__(self, path):
        """Load a font.

        Args:
            path: TTF path.
        """
        try:
            with open(path, "rb") as handle:
                self.face = uharfbuzz.Face(handle.read())
            self.font = uharfbuzz.Font(self.face)
            id_names = constants.load_glyph_id_names(path)
            self.names = [constants.glyph_name_for_id(index, self.font.glyph_to_string(index), id_names)
                          for index in range(self.face.glyph_count)]
        except Exception as error:
            raise RuntimeError(f"Shaper({path}) failed: {error}") from error

    def shape(self, text):
        """Return (names, clusters, advances).

        Args:
            text: input line.
        """
        try:
            buffer = uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            uharfbuzz.shape(self.font, buffer, {}, shapers=["ot"])
            names = [self.names[info.codepoint] for info in buffer.glyph_infos]
            return (names, [info.cluster for info in buffer.glyph_infos],
                    [pos.x_advance for pos in buffer.glyph_positions])
        except Exception as error:
            raise RuntimeError(f"shape failed: {error}") from error
