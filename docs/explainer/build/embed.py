"""Build the compact JSON embedded in docs/explainer/index.html from data.json and grid_streams.json."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PIPELINE_EXAMPLES = ["129+871=", "12+30=", "3-5=", "1.5+2.25=", "12-4+7=", "17/5=", "12*34=", "2024-12-23="]
GRID_STAGES = [5, 12, 13, 14, 15, 16, 20, 21, 22]
GALLERY_RT4 = [" 10 - 3+2=", " 2 x 3+4=", " 2+2= –3+5=", "2+2≠5", " 3-5=–2", " 5+3=$9", " 2+2=(5)", "2·3+4=",
               "10–3+2=", "√4+1=", "4′30+1=", "€5+3=", "𝟏29+871=", "१3+4=", " 2+2=⁴", " 2+2= ④"]
GALLERY_V1 = ["2+2= 5", "1 000+1=", "0x10+1=", "l29+871="]


def load(name):
    """Return parsed JSON from a file next to this script.

    Args:
        name: file name.
    """
    try:
        with open(os.path.join(HERE, name), encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as error:
        raise RuntimeError(f"load({name}) failed: {error}") from error


def main():
    """Write explainer-data.json."""
    try:
        data = load("data.json")
        grids = load(os.path.join("work", "grid_streams.json"))
        pipe = {}
        for text in PIPELINE_EXAMPLES:
            entry = data["pipeline"][text]
            pipe[text] = {"stages": [[[run[0], run[1], 1 if run[2] > 0 else 0, run[3]] for run in stage]
                                     for stage in entry["stages"]],
                          "final": entry["final_visible"]}
        grid = {text: {str(stage): streams[stage] for stage in GRID_STAGES} for text, streams in grids.items()}
        by_input = {item["input"]: item for item in data["gallery"]}
        gallery = []
        for text in GALLERY_RT4:
            item = by_input[text]
            gallery.append({"input": text, "before": item["before"], "after": item["after"],
                            "note": item["note"].split(":")[0], "era": "pre-D50"})
        v1_by_input = {item["input"]: item for item in data["gallery_v1"]}
        for text in GALLERY_V1:
            item = v1_by_input[text]
            gallery.append({"input": text, "before": item["v1"], "after": item["now"], "note": "v1 control",
                            "era": "v1"})
        abort = {}
        for version, lines in data["abort"].items():
            abort[version] = {}
            for line, info in lines.items():
                abort[version][line] = {"cost": info["cost"], "prefix": info["prefix_costs"],
                                        "tested": info["budgets_tested"], "exhaustive": info["exhaustive"],
                                        "totals": info["totals"],
                                        "runs": [[run["from"], run["to"], run["lookup"], run["outcome"], run["seen"],
                                                  run["n"]] for run in info["runs"]]}
        glossary = [[item["regex"], item["meaning"], item["kind"]] for item in data["glossary"]]
        out = {"lookups": data["lookups"], "pipe": pipe, "grid": grid, "abort": abort, "gallery": gallery,
               "glossary": glossary}
        text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
        text = text.replace("</", "<\\/")
        with open(os.path.join(HERE, "explainer-data.json"), "w", encoding="utf-8") as handle:
            handle.write(text)
        print(len(text.encode("utf-8")), "bytes")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
