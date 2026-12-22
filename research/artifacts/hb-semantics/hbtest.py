"""Shared helpers for building tiny GSUB test fonts and shaping them with HarfBuzz.

Two shaping back-ends are provided:
  * the Homebrew hb-shape CLI (HarfBuzz 14.2.1), and
  * uharfbuzz (bundles its own HarfBuzz, 15.0.0 at the time of writing).
"""

import io
import json
import subprocess
import time

from fontTools.fontBuilder import FontBuilder
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"
SHAPE_FAILURES = []
UNITS_PER_EM = 1000
DEFAULT_ADVANCE = 500


def draw_box_glyph():
    """Return a TrueType glyph containing a single small rectangle.

    Returns:
        fontTools glyf Glyph object.
    """
    try:
        pen = TTGlyphPen(None)
        pen.moveTo((50, 0))
        pen.lineTo((50, 500))
        pen.lineTo((450, 500))
        pen.lineTo((450, 0))
        pen.closePath()
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"could not draw glyph: {error}") from error


def build_font(glyph_names, char_map, feature_code, output_path, keep_names=True):
    """Build a TrueType font with the given glyphs, cmap and feaLib feature code.

    Args:
        glyph_names: list of glyph names (".notdef" is added automatically).
        char_map: dict mapping unicode codepoint -> glyph name.
        feature_code: feaLib source string.
        output_path: where to save the .ttf.
        keep_names: write post format 2 glyph names (needed for readable hb-shape output).

    Returns:
        dict with compile_seconds and file_size.
    """
    try:
        all_glyph_names = [".notdef"] + [name for name in glyph_names if name != ".notdef"]
        font_builder = FontBuilder(UNITS_PER_EM, isTTF=True)
        font_builder.setupGlyphOrder(all_glyph_names)
        font_builder.setupCharacterMap(char_map)
        box_glyph = draw_box_glyph()
        font_builder.setupGlyf({name: box_glyph for name in all_glyph_names})
        font_builder.setupHorizontalMetrics({name: (DEFAULT_ADVANCE, 50) for name in all_glyph_names})
        font_builder.setupHorizontalHeader(ascent=800, descent=-200)
        font_builder.setupNameTable({"familyName": "HBTest", "styleName": "Regular"})
        font_builder.setupOS2()
        font_builder.setupPost(keepGlyphNames=keep_names)
        start_time = time.perf_counter()
        addOpenTypeFeaturesFromString(font_builder.font, feature_code)
        feature_seconds = time.perf_counter() - start_time
        start_time = time.perf_counter()
        font_builder.save(output_path)
        save_seconds = time.perf_counter() - start_time
        with open(output_path, "rb") as font_file:
            file_size = len(font_file.read())
        return {"fea_seconds": feature_seconds, "save_seconds": save_seconds, "file_size": file_size}
    except Exception as error:
        raise RuntimeError(f"font build failed for {output_path}: {error}") from error


def shape_cli(font_path, text, extra_args=None):
    """Shape text with the hb-shape CLI and return glyph names and clusters.

    Args:
        font_path: path to the font.
        text: unicode text to shape.
        extra_args: optional list of extra hb-shape arguments.

    Returns:
        list of (glyph_name, cluster) tuples.
    """
    try:
        command = [HB_SHAPE_BINARY, font_path, "--no-positions", "--output-format=json",
                   "--text=" + text] + (extra_args or [])
        completed = subprocess.run(command, capture_output=True, text=True, check=True)
        output_lines = [line for line in completed.stdout.splitlines() if line.strip()]
        glyph_records = json.loads(output_lines[0])
        return [(record["g"], record["cl"]) for record in glyph_records]
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"hb-shape failed: {error.stderr}") from error


def glyph_string(shaped_glyphs):
    """Render a shaped glyph list as a compact space-separated string of names.

    Args:
        shaped_glyphs: list of (glyph_name, cluster) tuples.

    Returns:
        string.
    """
    try:
        return " ".join(name for name, _cluster in shaped_glyphs)
    except Exception as error:
        raise RuntimeError(f"could not format glyphs: {error}") from error


def run_length_string(shaped_glyphs):
    """Render a shaped glyph list as run-length encoded names, e.g. 'x*199 p*1'.

    Args:
        shaped_glyphs: list of (glyph_name, cluster) tuples.

    Returns:
        string.
    """
    try:
        runs = []
        for name, _cluster in shaped_glyphs:
            if runs and runs[-1][0] == name:
                runs[-1][1] += 1
            else:
                runs.append([name, 1])
        return " ".join(f"{name}*{count}" for name, count in runs)
    except Exception as error:
        raise RuntimeError(f"could not format runs: {error}") from error


def shape_py(font_path, text, iterations=1):
    """Shape text with uharfbuzz; return glyph names, clusters, and seconds per shape.

    Args:
        font_path: path to the font.
        text: unicode text to shape.
        iterations: how many times to shape (timing is averaged).

    Returns:
        (list of (glyph_name, cluster), seconds_per_iteration)
    """
    try:
        import uharfbuzz

        with open(font_path, "rb") as font_file:
            font_bytes = font_file.read()
        face = uharfbuzz.Face(font_bytes)
        font = uharfbuzz.Font(face)
        shaped = None
        start_time = time.perf_counter()
        for _iteration in range(iterations):
            buffer = uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            try:
                uharfbuzz.shape(font, buffer, {})
            except MemoryError:
                # uharfbuzz raises when hb_shape_full() returns false (buffer->successful == false);
                # the buffer contents are still readable, so report them flagged as failed.
                SHAPE_FAILURES.append(text)
            shaped = buffer
        elapsed = (time.perf_counter() - start_time) / iterations
        glyph_records = [(font.glyph_to_string(info.codepoint), info.cluster) for info in shaped.glyph_infos]
        return glyph_records, elapsed
    except Exception as error:
        raise RuntimeError(f"uharfbuzz shaping failed: {error}") from error


# ---------------------------------------------------------------------------
# Fast programmatic GSUB construction (bypasses feaLib, avoids overflow repacking)
# ---------------------------------------------------------------------------
from fontTools.ttLib.tables import otTables
from fontTools.otlLib import builder as otl_builder


def make_single_subtable(mapping):
    """Build a GSUB Type 1 subtable.

    Args:
        mapping: dict input glyph name -> output glyph name.

    Returns:
        otTables.SingleSubst.
    """
    try:
        return otl_builder.buildSingleSubstSubtable(mapping)
    except Exception as error:
        raise RuntimeError(f"single subtable failed: {error}") from error


def make_chain_format3(backtrack_sets, input_sets, lookahead_sets, lookup_records, glyph_map):
    """Build a GSUB Type 6 Format 3 (coverage-based) chain context subtable.

    Args:
        backtrack_sets: list of glyph-name lists, in TEXT order (left to right).
        input_sets: list of glyph-name lists.
        lookahead_sets: list of glyph-name lists.
        lookup_records: list of (sequence_index, lookup_list_index).
        glyph_map: dict glyph name -> glyph id (for coverage sorting).

    Returns:
        otTables.ChainContextSubst.
    """
    try:
        subtable = otTables.ChainContextSubst()
        subtable.Format = 3
        subtable.BacktrackCoverage = [otl_builder.buildCoverage(glyph_set, glyph_map)
                                      for glyph_set in reversed(backtrack_sets)]
        subtable.InputCoverage = [otl_builder.buildCoverage(glyph_set, glyph_map) for glyph_set in input_sets]
        subtable.LookAheadCoverage = [otl_builder.buildCoverage(glyph_set, glyph_map) for glyph_set in lookahead_sets]
        records = []
        for sequence_index, lookup_index in lookup_records:
            record = otTables.SubstLookupRecord()
            record.SequenceIndex = sequence_index
            record.LookupListIndex = lookup_index
            records.append(record)
        subtable.SubstLookupRecord = records
        subtable.BacktrackGlyphCount = len(subtable.BacktrackCoverage)
        subtable.InputGlyphCount = len(subtable.InputCoverage)
        subtable.LookAheadGlyphCount = len(subtable.LookAheadCoverage)
        subtable.SubstCount = len(records)
        return subtable
    except Exception as error:
        raise RuntimeError(f"chain subtable failed: {error}") from error


def make_lookup(lookup_type, subtables, lookup_flag=0, mark_filtering_set=None, use_extension=True):
    """Wrap subtables into a Lookup, optionally as an Extension (Type 7) lookup.

    Args:
        lookup_type: GSUB lookup type of the subtables (1..8).
        subtables: list of subtable objects.
        lookup_flag: LookupFlag value.
        mark_filtering_set: index into GDEF MarkGlyphSetsDef, or None.
        use_extension: wrap each subtable in ExtensionSubst (avoids Offset16 overflow).

    Returns:
        otTables.Lookup.
    """
    try:
        lookup = otTables.Lookup()
        lookup.LookupFlag = lookup_flag
        if mark_filtering_set is not None:
            lookup.LookupFlag |= 0x0010
            lookup.MarkFilteringSet = mark_filtering_set
        if use_extension:
            wrapped = []
            for subtable in subtables:
                extension = otTables.ExtensionSubst()
                extension.Format = 1
                extension.ExtensionLookupType = lookup_type
                extension.ExtSubTable = subtable
                wrapped.append(extension)
            lookup.LookupType = 7
            lookup.SubTable = wrapped
        else:
            lookup.LookupType = lookup_type
            lookup.SubTable = list(subtables)
        lookup.SubTableCount = len(lookup.SubTable)
        return lookup
    except Exception as error:
        raise RuntimeError(f"lookup failed: {error}") from error


def build_font_programmatic(glyph_names, char_map, lookups, feature_lookup_indices, output_path,
                            feature_tag="rlig", gdef_classes=None, mark_sets=None):
    """Build a font whose GSUB is assembled directly from otTables objects.

    Args:
        glyph_names: glyph names (".notdef" added automatically).
        char_map: dict codepoint -> glyph name.
        lookups: list of otTables.Lookup objects (index = LookupList index).
        feature_lookup_indices: lookup indices referenced by the single feature.
        output_path: destination path.
        feature_tag: feature tag to register under DFLT/dflt.
        gdef_classes: optional dict glyph name -> GDEF class (1 base, 2 lig, 3 mark, 4 component).
        mark_sets: optional list of glyph-name lists for GDEF MarkGlyphSetsDef.

    Returns:
        dict with build seconds and file size.
    """
    try:
        all_glyph_names = [".notdef"] + [name for name in glyph_names if name != ".notdef"]
        font_builder = FontBuilder(UNITS_PER_EM, isTTF=True)
        font_builder.setupGlyphOrder(all_glyph_names)
        font_builder.setupCharacterMap(char_map)
        box_glyph = draw_box_glyph()
        font_builder.setupGlyf({name: box_glyph for name in all_glyph_names})
        font_builder.setupHorizontalMetrics({name: (DEFAULT_ADVANCE, 50) for name in all_glyph_names})
        font_builder.setupHorizontalHeader(ascent=800, descent=-200)
        font_builder.setupNameTable({"familyName": "HBTest", "styleName": "Regular"})
        font_builder.setupOS2()
        font_builder.setupPost(keepGlyphNames=True)
        start_time = time.perf_counter()
        gsub = otTables.GSUB()
        gsub.Version = 0x00010000
        language_system = otTables.DefaultLangSys()
        language_system.ReqFeatureIndex = 0xFFFF
        language_system.LookupOrder = None
        language_system.FeatureIndex = [0]
        language_system.FeatureCount = 1
        script = otTables.Script()
        script.DefaultLangSys = language_system
        script.LangSysRecord = []
        script.LangSysCount = 0
        script_record = otTables.ScriptRecord()
        script_record.ScriptTag = "DFLT"
        script_record.Script = script
        gsub.ScriptList = otTables.ScriptList()
        gsub.ScriptList.ScriptRecord = [script_record]
        gsub.ScriptList.ScriptCount = 1
        feature = otTables.Feature()
        feature.FeatureParams = None
        feature.LookupListIndex = list(feature_lookup_indices)
        feature.LookupCount = len(feature.LookupListIndex)
        feature_record = otTables.FeatureRecord()
        feature_record.FeatureTag = feature_tag
        feature_record.Feature = feature
        gsub.FeatureList = otTables.FeatureList()
        gsub.FeatureList.FeatureRecord = [feature_record]
        gsub.FeatureList.FeatureCount = 1
        gsub.LookupList = otTables.LookupList()
        gsub.LookupList.Lookup = list(lookups)
        gsub.LookupList.LookupCount = len(lookups)
        from fontTools.ttLib import newTable
        gsub_table = newTable("GSUB")
        gsub_table.table = gsub
        font_builder.font["GSUB"] = gsub_table
        if gdef_classes is not None or mark_sets is not None:
            glyph_map = font_builder.font.getReverseGlyphMap()
            gdef = otTables.GDEF()
            gdef.Version = 0x00010002 if mark_sets else 0x00010000
            gdef.GlyphClassDef = otl_builder.buildGlyphClassDef(gdef_classes or {}) if gdef_classes else None
            gdef.AttachList = None
            gdef.LigCaretList = None
            gdef.MarkAttachClassDef = None
            if mark_sets:
                gdef.MarkGlyphSetsDef = otl_builder.buildMarkGlyphSetsDef(
                    [set(mark_set) for mark_set in mark_sets], glyph_map)
            gdef_table = newTable("GDEF")
            gdef_table.table = gdef
            font_builder.font["GDEF"] = gdef_table
        font_builder.save(output_path)
        build_seconds = time.perf_counter() - start_time
        with open(output_path, "rb") as font_file:
            file_size = len(font_file.read())
        return {"build_seconds": build_seconds, "file_size": file_size}
    except Exception as error:
        raise RuntimeError(f"programmatic font build failed: {error}") from error
