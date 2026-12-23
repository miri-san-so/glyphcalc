"""Assemble docs/explainer/index.html from the templates and the embedded data."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(os.path.dirname(HERE), "index.html")
WORK = "/private/tmp/claude-501/s/017868631822/scratchpad/explainer-data/work"  # same as common.WORK; embed.py writes the data here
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


def main():
    """Write the page."""
    try:
        data = read("explainer-data.json", WORK)
        page = (read("template-head.html") + read("template-body.html")
                + '<script type="application/json" id="gc-data">' + data + "</script>\n"
                + "<script>\n{\n" + read("template-text.js") + "\n" + read("template-main.js") + "}\n</script>\n"
                + RESTORE + "\n</body>\n</html>\n")
        with open(TARGET, "w", encoding="utf-8") as handle:
            handle.write(page)
        print(TARGET, len(page.encode("utf-8")), "bytes")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
