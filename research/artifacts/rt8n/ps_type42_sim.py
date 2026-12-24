"""RT8-N: what a PostScript printer draws from macOS's PostScript output (CUPS cgpdftops, "Save as PostScript").

Quartz converts each embedded TrueType subset into a Type 42 font (with a Type 1 fallback). Both look glyphs up BY
NAME: the Encoding maps a byte to a glyph name and `/CharStrings` maps the name to a glyph ID. With shared post names
the CharStrings dictionary gets the same key many times (`/uni0020 10 def /uni0020 22 def ...`); a PostScript `def`
replaces the earlier value, so every byte whose name is `uni0020` draws the LAST glyph of that name.

No PostScript interpreter is installed here (no Ghostscript), so this script evaluates those dictionaries exactly as
PostScript defines them (last def wins) and reports, per `xS` show, the glyphs that would be drawn:

  intended  the glyph the PDF asked for: the same byte in the DEFAULT font's PostScript, whose names are unique;
  drawn     the shared font's PostScript: Encoding name -> last CharStrings def.

Glyph IDs are compared through the subset fonts inside `/sfnts` (same glyf bytes = same drawing), and shown as text
through the build's display map (internal name -> what the glyph shows).

Usage: python3 ps_type42_sim.py DEFAULT.ps SHARED.ps DISPLAY.json
       python3 ps_type42_sim.py render DEFAULT.ps SHARED.ps OUT_PREFIX     (SVG of what each file draws)
"""

import io
import json
import re
import sys

from fontTools.ttLib import TTFont

FONT_BLOCK = re.compile(rb"%!FontType1-1\.0: (\S+).*?^%APLsfntEnd$", re.S | re.M)
ENCODING_ENTRY = re.compile(rb"dup (\d+) /(\S+) put")
CHARSTRING_ENTRY = re.compile(rb"^/(\S+) (\d+) def$", re.M)
RENAME = re.compile(rb"/(F\d+\.\d+)/(\S+) renmfont")
REENCODE = re.compile(rb"/(F\d+\.\d+)\s+256 array 0 1 255 \{1 index exch/\.notdef put\} for\s+(.*?)/(F\d+\.\d+) refnt", re.S)
SELECT = re.compile(rb"/(F\d+\.\d+)\[[^\]]*\]sf")
EXPORT_PREFIX = re.compile(r"^uni[0-9A-F]{4}\.(.+)$")


def parse_fonts(data):
    """Return {font name: {"encoding": {code: name}, "charstrings": {name: gid} (last def wins), "glyf": {gid: bytes}}}.

    Args:
        data: the PostScript file bytes.
    """
    try:
        fonts = {}
        for match in FONT_BLOCK.finditer(data):
            block = match.group(0)
            name = match.group(1).decode()
            encoding_part, _sep, rest = block.partition(b"/CharStrings")
            encoding = {int(code): glyph.decode() for code, glyph in ENCODING_ENTRY.findall(encoding_part)}
            charstrings = {}
            for glyph, gid in CHARSTRING_ENTRY.findall(b"/CharStrings" + rest):
                charstrings[glyph.decode()] = int(gid)
            sfnts_match = re.search(rb"/sfnts \[(.*?)\] def", block, re.S)
            glyf = {}
            if sfnts_match:
                pieces = re.findall(rb"<([0-9A-Fa-f\s]*)>", sfnts_match.group(1))
                raw = b"".join(bytes.fromhex(piece.decode().replace("\n", ""))[:-1] if len(bytes.fromhex(piece.decode().replace("\n", ""))) % 2 else bytes.fromhex(piece.decode().replace("\n", "")) for piece in pieces)
                try:
                    font = TTFont(io.BytesIO(raw))
                    order = font.getGlyphOrder()
                    for gid, glyph_name in enumerate(order):
                        glyph = font["glyf"][glyph_name]
                        glyf[gid] = glyph.compile(font["glyf"]) if glyph.numberOfContours else b""
                except Exception as error:
                    glyf = {"error": str(error)}
            fonts.setdefault(name, {"encoding": encoding, "charstrings": charstrings, "glyf": glyf})
        return fonts
    except Exception as error:
        raise RuntimeError(f"parse_fonts failed: {error}") from error


def unescape_ps_string(raw):
    """Decode a PostScript literal string body (backslash escapes) to bytes.

    Args:
        raw: bytes between the parentheses.
    """
    try:
        out = bytearray()
        index = 0
        while index < len(raw):
            byte = raw[index]
            if byte == 0x5C:
                index += 1
                escaped = raw[index]
                mapping = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
                if escaped in mapping:
                    out.append(mapping[escaped])
                elif 0x30 <= escaped <= 0x37:
                    digits = raw[index:index + 3]
                    octal = re.match(rb"[0-7]{1,3}", digits).group(0)
                    out.append(int(octal, 8))
                    index += len(octal) - 1
                else:
                    out.append(escaped)
            else:
                out.append(byte)
            index += 1
        return bytes(out)
    except Exception as error:
        raise RuntimeError(f"unescape_ps_string failed: {error}") from error


def parse_shows(data):
    """Return [(resource name, string bytes)] for every `(..)[..] xS` in page order, plus {resource: font name}.

    Args:
        data: the PostScript file bytes.
    """
    try:
        resources = {key.decode(): (value.decode(), None) for key, value in RENAME.findall(data)}
        for new_name, entries, base_name in REENCODE.findall(data):
            encoding = {int(code): glyph.decode() for code, glyph in ENCODING_ENTRY.findall(entries)}
            resources[new_name.decode()] = (resources[base_name.decode()][0], encoding)
        shows = []
        current = None
        position = data.find(b"%%Page:")
        token = re.compile(rb"/(F\d+\.\d+)\[[^\]]*\]sf|\(((?:\\.|[^\\)])*)\)\[[^\]]*\] xS", re.S)
        for match in token.finditer(data, position):
            if match.group(1):
                current = match.group(1).decode()
            else:
                shows.append((current, unescape_ps_string(match.group(2))))
        return shows, resources
    except Exception as error:
        raise RuntimeError(f"parse_shows failed: {error}") from error


def display_of(font, gid, display):
    """Return the text a glyph shows, from its unique default-build name.

    Args:
        font: parsed DEFAULT font (its charstrings name each gid uniquely).
        gid: glyph ID in that subset.
        display: display map (internal name -> text).
    """
    try:
        for glyph_name, glyph_id in font["charstrings"].items():
            if glyph_id == gid:
                match = EXPORT_PREFIX.match(glyph_name)
                internal = match.group(1) if match else glyph_name
                return display.get(internal, "?" + internal)
        return "?gid%d" % gid
    except Exception as error:
        raise RuntimeError(f"display_of({gid}) failed: {error}") from error


def resource_font(resources, fonts, resource):
    """Return the parsed font a resource (F1.1, F1.2 ...) draws with, its re-encoding applied.

    Args:
        resources: {resource: (font name, encoding or None)} from renmfont / refnt.
        fonts: parsed fonts by name.
        resource: resource name.
    """
    try:
        font_name, encoding = resources[resource]
        font = dict(fonts[font_name])
        if encoding is not None:
            font["encoding"] = encoding
        return font
    except Exception as error:
        raise RuntimeError(f"resource_font({resource}) failed: {error}") from error


def main():
    """Evaluate both PostScript files and print the per-line comparison."""
    try:
        default_ps, shared_ps, display_path = sys.argv[1:4]
        display = json.load(open(display_path, encoding="utf-8"))["display"]
        default_data = open(default_ps, "rb").read()
        shared_data = open(shared_ps, "rb").read()
        default_fonts = parse_fonts(default_data)
        shared_fonts = parse_fonts(shared_data)
        default_shows, default_resources = parse_shows(default_data)
        shared_shows, shared_resources = parse_shows(shared_data)
        duplicate_keys = 0
        for font_name, font in shared_fonts.items():
            font_part = shared_data.split(font_name.encode(), 1)[1].split(b"\n%APLsfntEnd\n", 1)[0]
            charstrings_part = font_part.split(b"/CharStrings", 1)[1].split(b"\nend", 1)[0]
            total_defs = len(CHARSTRING_ENTRY.findall(charstrings_part))
            duplicate_keys += total_defs - len(font["charstrings"])
        print(f"shared PS: {len(shared_fonts)} fonts, {duplicate_keys} CharStrings defs overwritten by a same-named def")
        print(f"shows: default {len(default_shows)}, shared {len(shared_shows)}")
        wrong_lines = 0
        wrong_glyphs = 0
        for (default_resource, default_bytes), (shared_resource, shared_bytes) in zip(default_shows, shared_shows):
            default_font = resource_font(default_resources, default_fonts, default_resource)
            shared_font = resource_font(shared_resources, shared_fonts, shared_resource)
            intended = []
            drawn = []
            differs = False
            for default_code, shared_code in zip(default_bytes, shared_bytes):
                intended_gid = default_font["charstrings"][default_font["encoding"].get(default_code, ".notdef")]
                drawn_gid = shared_font["charstrings"][shared_font["encoding"].get(shared_code, ".notdef")]
                intended.append(display_of(default_font, intended_gid, display))
                drawn.append(display_of(default_font, drawn_gid, display))
                same_outline = default_font["glyf"].get(intended_gid) == shared_font["glyf"].get(drawn_gid)
                if not same_outline:
                    differs = True
                    wrong_glyphs += 1
            if differs:
                wrong_lines += 1
            print(("WRONG " if differs else "same  ") + json.dumps({"intended": "".join(intended),
                                                                  "drawn": "".join(drawn)}, ensure_ascii=False))
        print(f"text runs (xS shows) with a different drawn outline: {wrong_lines} of {len(shared_shows)}; glyphs: {wrong_glyphs}")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error




def subset_fonts(data):
    """Return {font name: TTFont} of the Type 42 sfnts subsets in a PostScript file.

    Args:
        data: the PostScript file bytes.
    """
    try:
        result = {}
        for match in FONT_BLOCK.finditer(data):
            name = match.group(1).decode()
            sfnts_match = re.search(rb"/sfnts \[(.*?)\] def", match.group(0), re.S)
            pieces = [bytes.fromhex(piece.decode().replace("\n", "")) for piece in
                      re.findall(rb"<([0-9A-Fa-f\s]*)>", sfnts_match.group(1))]
            raw = b"".join(piece[:-1] if len(piece) % 2 else piece for piece in pieces)
            result.setdefault(name, TTFont(io.BytesIO(raw)))
        return result
    except Exception as error:
        raise RuntimeError(f"subset_fonts failed: {error}") from error


def render_svg(data, fonts, out_path):
    """Draw every `xS` show of a PostScript file as a PostScript interpreter would (name lookup, last def wins).

    Positions come from the preceding `x y m` and the xS advance arrays, in the page's text space (y down).

    Args:
        data: the PostScript file bytes.
        fonts: parsed fonts (parse_fonts) of the same file.
        out_path: SVG destination.
    """
    try:
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen

        subsets = subset_fonts(data)
        resources = {key.decode(): (value.decode(), None) for key, value in RENAME.findall(data)}
        for new_name, entries, base_name in REENCODE.findall(data):
            encoding = {int(code): glyph.decode() for code, glyph in ENCODING_ENTRY.findall(entries)}
            resources[new_name.decode()] = (resources[base_name.decode()][0], encoding)
        token = re.compile(rb"/(F\d+\.\d+)\[ ?([\d.]+)[^\]]*\]sf|([\d.]+) ([\d.]+) m\n|"
                           rb"\(((?:\\.|[^\\)])*)\)\[([^\]]*)\] xS", re.S)
        paths = []
        extents = []
        current = None
        size = 22.0
        origin = (0.0, 0.0)
        for match in token.finditer(data, data.find(b"%%Page:")):
            if match.group(1):
                current = match.group(1).decode()
                size = float(match.group(2))
            elif match.group(3):
                origin = (float(match.group(3)), float(match.group(4)))
            else:
                font = resource_font(resources, fonts, current)
                font_name = resources[current][0]
                subset = subsets[font_name]
                order = subset.getGlyphOrder()
                scale = size / subset["head"].unitsPerEm
                advances = [float(value) for value in match.group(6).split()]
                pen_x = origin[0]
                extents.append((origin[0], origin[1], size))
                for code, advance in zip(unescape_ps_string(match.group(5)), advances):
                    gid = font["charstrings"].get(font["encoding"].get(code, ".notdef"), 0)
                    svg_pen = SVGPathPen(subset.getGlyphSet())
                    subset.getGlyphSet()[order[gid]].draw(
                        TransformPen(svg_pen, (scale, 0, 0, -scale, pen_x, origin[1])))
                    if svg_pen.getCommands():
                        paths.append(f'<path d="{svg_pen.getCommands()}"/>')
                    pen_x += advance
        with open(out_path, "w", encoding="utf-8") as handle:
            low_x = min(entry[0] for entry in extents) - 10
            low_y = min(entry[1] - 1.2 * entry[2] for entry in extents)
            high_y = max(entry[1] + 0.6 * entry[2] for entry in extents)
            box = f"{low_x:.1f} {low_y:.1f} 1300 {max(high_y - low_y, 100):.1f}"
            handle.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="1300" viewBox="{box}">'
                         f'<rect x="{low_x:.1f}" y="{low_y:.1f}" width="1300" height="{max(high_y - low_y, 100):.1f}" '
                         'fill="white"/><g fill="black">' + "".join(paths) + "</g></svg>")
        return len(paths)
    except Exception as error:
        raise RuntimeError(f"render_svg({out_path}) failed: {error}") from error


def render_main():
    """`render DEFAULT.ps SHARED.ps OUT_PREFIX`: write OUT_PREFIX-default.svg and OUT_PREFIX-shared.svg."""
    try:
        default_ps, shared_ps, out_prefix = sys.argv[2:5]
        for label, path in (("default", default_ps), ("shared", shared_ps)):
            data = open(path, "rb").read()
            count = render_svg(data, parse_fonts(data), f"{out_prefix}-{label}.svg")
            print(label, "glyph paths drawn:", count)
    except Exception as error:
        raise RuntimeError(f"render_main failed: {error}") from error


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "render":
        render_main()
    else:
        main()
