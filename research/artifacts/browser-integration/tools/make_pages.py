"""Generate probe HTML pages for the browser integration study."""
import html
import os

PAGES_DIRECTORY = os.path.join(os.path.dirname(__file__), "..", "pages")
FONT_TAGS = ["calt", "liga", "clig", "rlig", "ccmp", "rclt", "locl", "rvrn"]


def font_face_rules():
    """Return @font-face rules for every probe font."""
    try:
        rules = []
        for tag in FONT_TAGS:
            rules.append(f"@font-face{{font-family:'P-{tag}';src:url(../fonts/probe-{tag}.ttf)}}")
        rules.append("@font-face{font-family:'P-space';src:url(../fonts/probe-calt-space.ttf)}")
        rules.append("@font-face{font-family:'P-zw';src:url(../fonts/probe-calt-zw.ttf)}")
        return "\n".join(rules)
    except Exception as error:
        raise RuntimeError(f"font_face_rules failed: {error}")


PAGE_STYLE = """
body{margin:8px;font:11px Menlo,monospace;background:#fff;color:#000}
table{border-collapse:collapse} td{border-bottom:1px solid #ddd;padding:2px 6px;vertical-align:middle}
.probe{font-size:22px;line-height:40px;white-space:nowrap}
.label{max-width:330px}
"""


def write_page(file_name, body_html):
    """Write a complete HTML page."""
    try:
        document = (f"<!doctype html><html><head><meta charset=utf-8><style>{font_face_rules()}\n{PAGE_STYLE}</style></head>"
                    f"<body>{body_html}</body></html>")
        with open(os.path.join(PAGES_DIRECTORY, file_name), "w", encoding="utf-8") as output_file:
            output_file.write(document)
    except Exception as error:
        raise RuntimeError(f"write_page failed: {error}")


def segmentation_page():
    """Cases about run segmentation / context, rendered with the space-aware and space-free probes."""
    try:
        cases = [
            ("plain", "129+871="),
            ("spaces", "12 3+4="),
            ("span same style", "<span>129</span>+871="),
            ("span color", "<span style='color:#c00'>129</span>+871="),
            ("span bold (synthetic)", "<b>129</b>+871="),
            ("span italic (synthetic)", "<i>129</i>+871="),
            ("span padding 3px", "<span style='padding:0 3px'>129</span>+871="),
            ("span margin 3px", "<span style='margin:0 3px'>129</span>+871="),
            ("span border", "<span style='border-left:1px solid red'>129</span>+871="),
            ("span inline-block", "<span style='display:inline-block'>129</span>+871="),
            ("span font-size 21px", "<span style='font-size:21px'>129</span>+871="),
            ("span letter-spacing:0 explicit", "<span style='letter-spacing:0'>129</span>+871="),
            ("span position:relative", "<span style='position:relative'>129</span>+871="),
            ("span vertical-align:1px", "<span style='vertical-align:1px'>129</span>+871="),
            ("missing char x (fallback)", "12x3+4="),
            ("missing U+00D7 (fallback)", "12&#215;3+4="),
            ("ZWSP U+200B", "12&#8203;3+4="),
            ("ZWJ U+200D", "12&#8205;3+4="),
            ("soft hyphen", "12&shy;3+4="),
            ("wbr", "12<wbr>3+4="),
            ("NBSP U+00A0", "12&#160;3+4="),
            ("tab (pre)", "<span style='white-space:pre'>12\t3+4=</span>"),
            ("comment node", "12<!-- c -->3+4="),
            ("two text nodes (JS)", "<span class='split-me'>123+4=</span>"),
            ("dir=rtl block", "<span dir='rtl' style='display:inline-block'>129+871=</span>"),
            ("Hebrew before", "&#1513;&#1500;&#1493;&#1501; 129+871="),
            ("Arabic before", "&#1587;&#1604;&#1575;&#1605; 129+871="),
            ("Devanagari before (script)", "&#2344;&#2350; 129+871="),
            ("CJK before", "&#25968;129+871="),
            ("emoji before", "&#128512;129+871="),
            ("lang=ar on span", "<span lang='ar'>129+871=</span>"),
            ("long 120 digits", "9" * 120 + "+1="),
            ("long 400 digits (font-size 3px)", "<span style='font-size:3px'>" + "9" * 400 + "+1=</span>"),
        ]
        script = ("<script>document.querySelectorAll('.split-me').forEach(element=>{try{const textNode=element.firstChild;"
                  "textNode.splitText(2);}catch(error){console.log(error)}});</script>")
        for family_name in ["P-calt", "P-space"]:
            rows = []
            for label, markup in cases:
                if label.startswith("long"):
                    continue
                rows.append(f"<tr><td class=label>{html.escape(label)}</td>"
                            f"<td class='probe' style=\"font-family:'{family_name}';font-size:30px;line-height:50px\">{markup}</td></tr>")
            write_page(f"segmentation-{family_name}.html", "<table>" + "".join(rows) + "</table>" + script)
        long_rows = "".join(f"<div>{html.escape(label)}</div><div style=\"font-family:'P-space';font-size:9px;line-height:20px;word-break:break-all\">{markup}</div>"
                            for label, markup in cases if label.startswith("long"))
        long_rows += "<div>long 2000 digits nowrap, font-size 2px</div><div style=\"font-family:'P-space';font-size:2px;white-space:nowrap\">" + "9" * 2000 + "+1=</div>"
        long_rows += "<div>long 2000 digits nowrap, last 30 shown (direction trick)</div><div style=\"font-family:'P-space';font-size:20px;white-space:nowrap;width:700px;overflow:hidden;direction:rtl\"><span dir=ltr>" + "9" * 2000 + "+1=</span></div>"
        long_rows += "<div>long 20000 digits nowrap, last shown</div><div style=\"font-family:'P-space';font-size:20px;white-space:nowrap;width:700px;overflow:hidden;direction:rtl\"><span dir=ltr>" + "9" * 20000 + "+1=</span></div>"
        write_page("segmentation-long.html", long_rows)
    except Exception as error:
        raise RuntimeError(f"segmentation_page failed: {error}")


def css_page():
    """Grid: CSS conditions x feature tag."""
    try:
        conditions = [
            ("none", ""),
            ("letter-spacing:1px", "letter-spacing:1px"),
            ("letter-spacing:0.001px", "letter-spacing:0.001px"),
            ("letter-spacing:-1px", "letter-spacing:-1px"),
            ("ls:1px + ffs calt/liga/... 1", "letter-spacing:1px;font-feature-settings:'calt' 1,'liga' 1,'clig' 1,'rclt' 1"),
            ("ls:1px + f-v-lig:normal", "letter-spacing:1px;font-variant-ligatures:normal"),
            ("ls:1px + f-v-lig:contextual common-ligatures", "letter-spacing:1px;font-variant-ligatures:common-ligatures contextual"),
            ("word-spacing:5px", "word-spacing:5px"),
            ("f-v-lig:none", "font-variant-ligatures:none"),
            ("f-v-lig:no-contextual", "font-variant-ligatures:no-contextual"),
            ("f-v-lig:no-common-ligatures", "font-variant-ligatures:no-common-ligatures"),
            ("ffs 'calt' 0", "font-feature-settings:'calt' 0"),
            ("ffs 'liga' 0", "font-feature-settings:'liga' 0"),
            ("ffs 'rlig' 0", "font-feature-settings:'rlig' 0"),
            ("ffs 'ccmp' 0", "font-feature-settings:'ccmp' 0"),
            ("ffs 'locl' 0", "font-feature-settings:'locl' 0"),
            ("ffs 'rvrn' 0", "font-feature-settings:'rvrn' 0"),
            ("text-rendering:optimizeSpeed", "text-rendering:optimizeSpeed"),
            ("text-rendering:geometricPrecision", "text-rendering:geometricPrecision"),
            ("text-rendering:optimizeLegibility", "text-rendering:optimizeLegibility"),
            ("font-kerning:none", "font-kerning:none"),
            ("font-variant-numeric:tabular-nums", "font-variant-numeric:tabular-nums"),
            ("font-variant-position:super", "font-variant-position:super"),
            ("font-variant-caps:small-caps", "font-variant-caps:small-caps"),
            ("text-transform:uppercase", "text-transform:uppercase"),
            ("text-transform:full-width", "text-transform:full-width"),
            ("font-weight:bold (synthetic)", "font-weight:bold"),
            ("font-synthesis:none + bold", "font-synthesis:none;font-weight:bold"),
            ("font-style:italic (synthetic)", "font-style:italic"),
            ("text-align:justify; width", "text-align:justify;text-align-last:justify;display:inline-block;width:110px"),
            ("writing-mode:vertical-rl", "writing-mode:vertical-rl;display:inline-block;height:150px;line-height:22px"),
            ("vertical-rl upright", "writing-mode:vertical-rl;text-orientation:upright;display:inline-block;height:150px;line-height:22px"),
            ("text-combine-upright:all", "writing-mode:vertical-rl;text-combine-upright:all;display:inline-block;height:60px"),
            ("lang=tr", "LANG=tr"),
            ("lang=ar", "LANG=ar"),
        ]
        header = "<tr><td>condition</td>" + "".join(f"<td>{tag}</td>" for tag in FONT_TAGS) + "</tr>"
        rows = []
        for label, style in conditions:
            cells = []
            for tag in FONT_TAGS:
                if style.startswith("LANG="):
                    cells.append(f"<td class=probe lang='{style[5:]}' style=\"font-family:'P-{tag}';font-size:14px;width:120px\">12+3=</td>")
                else:
                    cells.append(f"<td class=probe style=\"font-family:'P-{tag}';font-size:14px;width:120px;line-height:30px\"><span style=\"{style}\">12+3=</span></td>")
            rows.append(f"<tr><td class=label>{html.escape(label)}</td>{''.join(cells)}</tr>")
        write_page("css.html", "<table>" + header + "".join(rows) + "</table>")
    except Exception as error:
        raise RuntimeError(f"css_page failed: {error}")


def first_letter_page():
    """Pseudo-element and line-related cases."""
    try:
        body = """
<style>.fl::first-letter{color:#c00} .fline::first-line{color:#c00} .p{font-family:'P-space';font-size:22px;line-height:40px}
.wrap{width:170px;border:1px solid #aaa}</style>
<div>::first-letter color</div><div class='p fl'>129+871=</div>
<div>::first-line color (whole first line)</div><div class='p fline'>129+871=</div>
<div>::first-line color, wraps (width 170px), break-all</div><div class='p fline wrap' style='word-break:break-all'>12345+678=</div>
<div>wrap 170px normal (no break opportunity -> overflow?)</div><div class='p wrap'>12345+678=</div>
<div>wrap 170px overflow-wrap:anywhere</div><div class='p wrap' style='overflow-wrap:anywhere'>12345+678=</div>
<div>wrap 170px word-break:break-all</div><div class='p wrap' style='word-break:break-all'>12345+678=</div>
<div>wrap 170px break-all + nowrap</div><div class='p wrap' style='word-break:break-all;white-space:nowrap'>12345+678=</div>
<div>wrap 170px with space before op: '12345 +678='</div><div class='p wrap'>12345 +678=</div>
<div>wrap 170px: '1-2345678='</div><div class='p wrap'>1-2345678=</div>
<div>wrap 170px: '1/2345678='</div><div class='p wrap'>1/2345678=</div>
<div>wrap 170px: '1*2345678='</div><div class='p wrap'>1*2345678=</div>
<div>wrap 170px: '1.2345678='</div><div class='p wrap'>1.2345678=</div>
<div>wrap 170px: '1,234,567='</div><div class='p wrap'>1,234,567=</div>
<div>wrap 300px: '12+3= 45+6=' (marker squares then space)</div><div class='p' style='width:300px;border:1px solid #aaa'>12+3= 45+6=</div>
<div>textarea default wrap (cols narrow)</div><textarea class=p style='width:190px;height:90px'>12345+678=</textarea>
"""
        write_page("lines.html", body)
    except Exception as error:
        raise RuntimeError(f"first_letter_page failed: {error}")


def main():
    """Generate all pages."""
    try:
        os.makedirs(PAGES_DIRECTORY, exist_ok=True)
        segmentation_page()
        css_page()
        first_letter_page()
    except Exception as error:
        print(error)


if __name__ == "__main__":
    main()
