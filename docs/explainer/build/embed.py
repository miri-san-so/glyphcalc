"""Build the compact JSON embedded in docs/explainer/index.html from data.json and grid_streams.json."""
import json
import os

from common import DISPLAY, LOOKUPS, WORK, constants
from part_pipeline import EXAMPLES as PIPELINE_EXAMPLES
# Multiplication grid stages shown, by lookup name (the page computes k from DATA.lookups).
GRID_STAGES = ["PAD", "MUL_FILL_A0", "MUL_FILL_A", "MUL_CSA", "MUL_CARRY", "MUL_READ", "ZEROS", "SEAL", "REVEAL"]
GALLERY_RT4 = [" 10 - 3+2=", " 2 x 3+4=", " 2+2= –3+5=", "2+2≠5", " 3-5=–2", " 5+3=$9", " 2+2=(5)", "2·3+4=",
               "10–3+2=", "√4+1=", "4′30+1=", "€5+3=", "𝟏29+871=", "१3+4=", " 2+2=⁴", " 2+2= ④"]
GALLERY_V1 = ["2+2= 5", "1 000+1=", "0x10+1=", "l29+871="]


def load(name):
    """Return parsed JSON from a file in WORK.

    Args:
        name: file name relative to WORK.
    """
    try:
        with open(os.path.join(WORK, name), encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as error:
        raise RuntimeError(f"load({name}) failed: {error}") from error


def main():
    """Write explainer-data.json."""
    try:
        data = load("data.json")
        grids = load("grid_streams.json")
        # Compact form: glyph names are indices into pipeNames (pipeShown holds what each draws when visible), a
        # run is [name index, count, visible], and a stage equal to the one before it (a no-op lookup) is 0.
        names = sorted({run[0] for text in PIPELINE_EXAMPLES for stage in data["pipeline"][text]["stages"]
                        for run in stage})
        index_of = {name: position for position, name in enumerate(names)}
        shown = [""] * len(names)
        pipe = {}
        for text in PIPELINE_EXAMPLES:
            entry = data["pipeline"][text]
            stages, previous = [], None
            for stage in entry["stages"]:
                for run in stage:
                    if run[2] > 0 and run[3]:
                        if shown[index_of[run[0]]] not in ("", run[3]):
                            raise RuntimeError(f"{run[0]} draws two texts")
                        shown[index_of[run[0]]] = run[3]
                stages.append(0 if stage == previous else [[index_of[run[0]], run[1], 1 if run[2] > 0 else 0]
                                                           for run in stage])
                previous = stage
            pipe[text] = {"stages": stages, "final": entry["final_visible"]}
        grid = {text: {stage: streams[LOOKUPS.index(stage) + 1] for stage in GRID_STAGES}
                for text, streams in grids.items()}
        with open(DISPLAY, encoding="utf-8") as handle:
            display = json.load(handle)
        qmark = {"glyphs": display.get(constants.DISPLAY_KEY_QMARK_GLYPHS, []),
                 "style": display.get(constants.DISPLAY_KEY_QMARK_STYLE),
                 "shapes": constants.QMARK_VARIANT_SHAPES.get(display.get(constants.DISPLAY_KEY_QMARK_STYLE), []),
                 "advance": constants.ADVANCE_WIDTH, "sentinel": constants.QMARK_SENTINEL}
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
                                        "totals": info["totals"], "qmark": info["qmark"], "full": info["full"],
                                        "runs": [[run["from"], run["to"], run["lookup"], run["outcome"], run["seen"],
                                                  run["n"]] for run in info["runs"]]}
        glossary = [[item["regex"], item["meaning"], item["kind"]] for item in data["glossary"]]
        out = {"lookups": data["lookups"], "lookupInfo": data["lookup_info"], "fonts": data["fonts"], "tiers": data["tiers"],
               "proof": data["proof"], "pipe": pipe, "pipeNames": names,
               "pipeShown": shown,
               "grid": grid, "division": load("division_tables.json"), "qmark": qmark, "abort": abort,
               "gallery": gallery, "glossary": glossary}
        text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
        text = text.replace("</", "<\\/")
        with open(os.path.join(WORK, "explainer-data.json"), "w", encoding="utf-8") as handle:
            handle.write(text)
        print(len(text.encode("utf-8")), "bytes")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
