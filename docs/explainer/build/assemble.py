"""Assemble docs/explainer/index.html from the templates and the embedded data."""
import json
import os
import re
import sys

# The repo's test helpers (scratch_dir) and constants; both import with the standard library only.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "glyphcalc", "tests"))
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(os.path.dirname(HERE), "index.html")
# Same default and EXPLAINER_WORK override as common.WORK (not imported, so assembling needs no uharfbuzz).
WORK = os.environ.get("EXPLAINER_WORK") or testlib.scratch_dir(constants.SCRATCH_LABEL_EXPLAINER, per_process=False)
RESTORE = """<script type="module">const h=self.claude?.hot,$=i=>document.getElementById(i),v=e=>/checkbox|radio/.test(e.type)?e.checked:e.value,was={},t={},L=new Promise(r=>addEventListener('DOMContentLoaded',r)).then(()=>document.querySelectorAll('input,textarea,select').forEach(e=>{if(/^[cr]|-o/.test(e.type)||!/[^a-z](file|select-m.*|pass(wd|words?|code|phrase|port)?|pwd|[a-z]*(secret|token)|(api|private)[\\W_]*keys?|cc(n.*)?|(credit|debit)?card(n.*)?|cv[vc]|security[\\W_]*(code|num.*)|ssn|iban|pin(code)?|t?otp|(account|routing)[\\W_]*n(um(ber)?|o)|one-time)[^a-z]/i.test(['',e.type,e.id,e.name,e.autocomplete,e.ariaLabel,e.placeholder,e.labels?.[0]?.textContent,''].join().replace(/[A-Z]+/g,c=>' '+c)))was[e.id]=v(e)}));let n=0;for(const x of['keydown','pointerdown'])addEventListener(x,e=>e.isTrusted&&(n=0),true);addEventListener('input',e=>{t[e.target.id]=1;h?.snapshot(()=>({_:Object.keys(t).filter(i=>i in was&&$(i)).map(i=>[i,was[i],v($(i))]),n:n+1}))},true);h?.ready(async d=>{await L;if((n=d.n|0)<9)d._?.forEach(([i,a,b])=>{const e=$(i),c=e&&v(e);if(e&&was[i]===a&&c!==b)if(b===!!b)e.click();else if(e.value=b,e.value!==b)e.value=c;else for(const x of['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))})})</script>"""


def read(name, folder=HERE):
    """Return a file's text.

    Args:
        name: file name.
        folder: directory holding it (default: next to this script).
    """
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as handle:
            return handle.read()
    except Exception as error:
        raise RuntimeError(f"read({name}) failed: {error}") from error


def placeholders(data):
    """Return the {{NAME}} values the HTML templates use, from the generated data (so static text matches the font).

    Args:
        data: parsed explainer-data.json.
    """
    try:
        regular = data["fonts"]["regular"]
        proof = data["proof"]
        return {
            "RLIG_COUNT": str(len(data["lookups"])),
            "REGULAR_LABEL": f"GlyphCalc Regular {regular['version']} · woff2 · {regular['page_woff2_bytes']:,} bytes",
            "FONT_VERSION": regular["version"],
            "SHORT_MORE": str(regular["tier1_digits"] - 5),
            "GLYPH_COUNT": f"{regular['glyph_count']:,}",
            "LOOKUP_TOTAL": f"{regular['lookup_count_total']:,}",
            "TOP_LEVEL": str(regular["lookup_count_top_level"]),
            "SUBTABLE_COUNT": f"{regular['subtable_count']:,}",
            "RULE_TOTAL": f"{regular['rule_count_total']:,}",
            "TYPE_COUNTS": ", ".join(f"Type {kind} ×{count}" for kind, count in sorted(
                regular["lookup_types_inside_extension"].items(), key=lambda item: -item[1])),
            "LONGEST_CONTEXT": str(regular["longest_context"]),
            "HB_LINES_REGULAR": f"{proof['raw']['hb_lines'][0]:,}",
            "HB_LINES_STRICT": f"{proof['raw']['hb_lines'][1]:,}",
            "RED_TEAM": " + ".join(f"{count:,}" for count in proof["raw"]["red_team"]),
            "ABORT_SWEEPS": str(proof["raw"]["abort_sweeps"]),
            "ABORT_SHAPINGS": f"{proof['raw']['abort_shapings']:,}",
            "ABORT_WRONG": f"{proof['raw']['abort_wrong']:,}",
            "COVERAGE_OBSERVED": f"{proof['coverage']['observed']:,}",
            "COVERAGE_UNREACHABLE": f"{proof['coverage']['unreachable']:,}",
            "COVERAGE_DEFINED": f"{proof['coverage']['defined']:,}",
            "INVARIANTS": f"{proof['invariants'][0]:,}/{proof['invariants'][1]:,}",
            "WORST_GROWTH": str(regular["growth_ratio_div_shortest"]),
            "ADDSUB_GROWTH": str(regular["worst_growth_ratio_addsub"]),
        }
    except Exception as error:
        raise RuntimeError(f"placeholders failed: {error}") from error


def fill(text, values):
    """Replace every {{NAME}} in a template; an unknown name is an error.

    Args:
        text: template text.
        values: name -> value.
    """
    try:
        def value_of(match):
            """Return the value of one placeholder."""
            try:
                return values[match[1]]
            except KeyError as error:
                raise RuntimeError(f"unknown placeholder {match[0]}") from error
        return re.sub(r"\{\{([A-Z_0-9]+)\}\}", value_of, text)
    except Exception as error:
        raise RuntimeError(f"fill failed: {error}") from error


def main():
    """Write the page."""
    try:
        data = read("explainer-data.json", WORK)
        values = placeholders(json.loads(data))
        page = (fill(read("template-head.html"), values) + fill(read("template-body.html"), values)
                + '<script type="application/json" id="gc-data">' + data + "</script>\n"
                + "<script>\n{\n" + fill(read("template-text.js"), values) + "\n" + read("template-main.js") + "}\n</script>\n"
                + RESTORE + "\n</body>\n</html>\n")
        with open(TARGET, "w", encoding="utf-8") as handle:
            handle.write(page)
        print(TARGET, len(page.encode("utf-8")), "bytes")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
