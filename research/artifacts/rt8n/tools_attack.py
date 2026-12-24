"""RT8-N attack 2 and 4: tools that read or rewrite glyph names, on the default and the shared-names font.

For each input font (default, shared) it makes:
  ttx        `ttx` dump and recompile (fontTools XML round trip)
  ftsave     fontTools load, touch the glyph order, save (what any fontTools post-processing script does)
  pysub      pyftsubset --unicodes='*' --layout-features='*' --glyph-names (keeps names)
  pysub_nn   pyftsubset --unicodes='*' --layout-features='*' (default: drops names, post format 3)
  hbsub      hb-subset --unicodes='*' --layout-features='*' (keeps names by default)
  woff2rt    TTF -> WOFF2 -> TTF with fontTools
and reports, per output: glyph count, post format, distinct raw names, names with '#', names a Quartz/AGL parser
cannot map (neither AGL list name nor uniXXXX/uXXXX[XX] after the dot is stripped), and whether shaping of the
probe lines is identical to the input font (glyph outlines, advances and offsets through HarfBuzz).

Usage: python3 tools_attack.py DEFAULT.ttf SHARED.ttf OUT_DIR
"""

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

import uharfbuzz
from fontTools.agl import AGL2UV
from fontTools.ttLib import TTFont
from fontTools.ttLib.standardGlyphOrder import standardGlyphOrder

PROBE_LINES = [
    "129+871=", "The bill was 129+871= dollars.", "3-5=", "Balance -3+5= today", "6\u00d77=", "512*512=",
    "17/5=", "10/3=", "1/7=", "22/7=", "1000/37=", "1/97=", "17/50=", "1.5+2.25=", "0.1+0.2=",
    "sum -1.25+0.5\u22123+9.99999999=", "1-2+3-4=", "99999999999999999999+1=",
    "12345678901234567890*98765432109876543210=", "3\u00d7" + "7" * 21 + "= end", "x=? 2+2=5", "2+2= 5",
    "=129+871=", "=10/3=", "hello world 1000",
]
FEATURE_SETS = [{}, {"ss01": True}, {"ss02": True}]
UNI_NAME = re.compile(r"^uni([0-9A-F]{4})+$")
U_NAME = re.compile(r"^u[0-9A-F]{4,6}$")


def raw_names(font_path):
    """Return (post format, names by glyph ID) read from the raw post table (no fontTools renaming).

    Args:
        font_path: TTF or WOFF2.
    """
    try:
        font = TTFont(font_path, lazy=True)
        data = font.reader["post"]
        post_format = struct.unpack(">I", data[:4])[0] / 65536
        if post_format != 2.0:
            return post_format, []
        count = struct.unpack(">H", data[32:34])[0]
        indexes = struct.unpack(f">{count}H", data[34:34 + 2 * count])
        position = 34 + 2 * count
        strings = []
        while position < len(data):
            length = data[position]
            strings.append(data[position + 1:position + 1 + length].decode("latin-1"))
            position += 1 + length
        return post_format, [standardGlyphOrder[index] if index < 258 else strings[index - 258] for index in indexes]
    except Exception as error:
        raise RuntimeError(f"raw_names({font_path}) failed: {error}") from error


def agl_mappable(name):
    """Return True if an AGL-style parser maps the name to a character (what Quartz does for ToUnicode).

    Args:
        name: glyph name.
    """
    try:
        base = name.split(".")[0]
        if base == "":
            return False
        for component in base.split("_"):
            if not (component in AGL2UV or UNI_NAME.match(component) or U_NAME.match(component)):
                return False
        return True
    except Exception as error:
        raise RuntimeError(f"agl_mappable({name}) failed: {error}") from error


def shaping_signature(font_path):
    """Return a list (per probe line and feature set) of shaped glyph signatures: outline hash, advance, offsets.

    Args:
        font_path: TTF.
    """
    try:
        with open(font_path, "rb") as handle:
            blob = uharfbuzz.Blob(handle.read())
        hb_font = uharfbuzz.Font(uharfbuzz.Face(blob))
        tt_font = TTFont(font_path)
        order = tt_font.getGlyphOrder()
        glyf_table = tt_font["glyf"]
        outline_cache = {}
        signatures = []
        for features in FEATURE_SETS:
            for line in PROBE_LINES:
                buffer = uharfbuzz.Buffer()
                buffer.add_str(line)
                buffer.guess_segment_properties()
                uharfbuzz.shape(hb_font, buffer, features)
                glyphs = []
                for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
                    glyph_id = info.codepoint
                    if glyph_id not in outline_cache:
                        glyph = glyf_table[order[glyph_id]]
                        glyph.expand(glyf_table)
                        data = glyph.compile(glyf_table) if glyph.numberOfContours else b""
                        outline_cache[glyph_id] = hashlib.sha1(data).hexdigest()[:12]
                    glyphs.append((outline_cache[glyph_id], position.x_advance, position.x_offset, position.y_offset))
                signatures.append(glyphs)
        return signatures
    except Exception as error:
        raise RuntimeError(f"shaping_signature({font_path}) failed: {error}") from error


def run(command):
    """Run a command; return (exit code, last line of combined output).

    Args:
        command: argument list.
    """
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=600)
        output = (completed.stdout + completed.stderr).strip().splitlines()
        return completed.returncode, (output[-1] if output else "")
    except Exception as error:
        raise RuntimeError(f"run({command[0]}) failed: {error}") from error


def make_outputs(font_path, label, out_dir):
    """Produce every rewritten copy of one font; return {kind: (path, exit code, message)}.

    Args:
        font_path: input TTF.
        label: "default" or "shared".
        out_dir: output directory.
    """
    try:
        outputs = {}
        xml_path = os.path.join(out_dir, f"{label}.ttx")
        ttx_path = os.path.join(out_dir, f"{label}-ttx.ttf")
        code_dump, message_dump = run(["ttx", "-q", "-o", xml_path, font_path])
        code_build, message_build = run(["ttx", "-q", "-o", ttx_path, xml_path])
        outputs["ttx"] = (ttx_path, code_dump or code_build, message_dump or message_build)
        save_path = os.path.join(out_dir, f"{label}-ftsave.ttf")
        font = TTFont(font_path)
        font.getGlyphOrder()
        font["post"]
        font.save(save_path)
        outputs["ftsave"] = (save_path, 0, "")
        sub_path = os.path.join(out_dir, f"{label}-pysub.ttf")
        outputs["pysub"] = (sub_path,) + run(["pyftsubset", font_path, "--unicodes=*", "--layout-features=*",
                                              "--glyph-names", "--notdef-outline", f"--output-file={sub_path}"])
        sub_nn_path = os.path.join(out_dir, f"{label}-pysub_nn.ttf")
        outputs["pysub_nn"] = (sub_nn_path,) + run(["pyftsubset", font_path, "--unicodes=*", "--layout-features=*",
                                                    "--notdef-outline", f"--output-file={sub_nn_path}"])
        hb_path = os.path.join(out_dir, f"{label}-hbsub.ttf")
        outputs["hbsub"] = (hb_path,) + run(["hb-subset", font_path, "--unicodes=*", "--layout-features=*",
                                             "-o", hb_path])
        woff_path = os.path.join(out_dir, f"{label}-rt.woff2")
        back_path = os.path.join(out_dir, f"{label}-woff2rt.ttf")
        woff_font = TTFont(font_path)
        woff_font.flavor = "woff2"
        woff_font.save(woff_path)
        back_font = TTFont(woff_path)
        back_font.flavor = None
        back_font.save(back_path)
        outputs["woff2rt"] = (back_path, 0, "")
        return outputs
    except Exception as error:
        raise RuntimeError(f"make_outputs({font_path}) failed: {error}") from error


def main():
    """Run every tool on both fonts and print one JSON row per output."""
    try:
        default_ttf, shared_ttf, out_dir = sys.argv[1:4]
        os.makedirs(out_dir, exist_ok=True)
        rows = []
        for label, font_path in (("default", default_ttf), ("shared", shared_ttf)):
            reference = shaping_signature(font_path)
            post_format, names = raw_names(font_path)
            rows.append({"font": label, "kind": "input", "glyphs": len(names), "post": post_format,
                         "distinct": len(set(names)), "hash_names": sum("#" in name for name in names),
                         "agl_unmappable": sum(not agl_mappable(name) for name in names)})
            for kind, (path, code, message) in make_outputs(font_path, label, out_dir).items():
                row = {"font": label, "kind": kind, "exit": code}
                if code != 0 or not os.path.exists(path):
                    row["error"] = message
                    rows.append(row)
                    continue
                post_format, names = raw_names(path)
                row.update({"glyphs": len(TTFont(path, lazy=True).getGlyphOrder()), "post": post_format,
                            "distinct": len(set(names)), "hash_names": sum("#" in name for name in names),
                            "agl_unmappable": sum(not agl_mappable(name) for name in names),
                            "name_samples": sorted(set(name for name in names if "#" in name))[:3],
                            "shaping_identical": shaping_signature(path) == reference})
                rows.append(row)
        for row in rows:
            print(json.dumps(row))
        with open(os.path.join(out_dir, "tools.json"), "w", encoding="utf-8") as handle:
            json.dump(rows, handle, indent=1)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
