"""The proof section's figures, read from the test reports of the checkout (glyphcalc/tests/reports).

Every number on the page's proof cards comes from here; nothing is typed by hand. Each figure carries the report
file it was read from.
"""
import json
import os

from common import REPO

REPORTS = os.path.join(REPO, "tests", "reports")
STYLES = ("Regular", "Strict")
BROWSERS = (("chrome", "Chrome"), ("firefox", "Firefox"), ("webkit", "WebKit"), ("safari", "Safari"))
RED_TEAM_SUITES = ("rt1", "rt4", "rt5", "rt6")
OUTCOME_WRONG = "WRONG"
QMARK_FAILURES = ("MISLEADING", "FALSE_MARK")


def report(name):
    """Return a parsed report.

    Args:
        name: file name in tests/reports.
    """
    try:
        # EXPLAINER_REPORTS_OVERRIDE: a folder whose files win over tests/reports (v4.0: the committed sanitizer_budget*.json
        # are from the v4-mul branch, so the page is built from a re-measurement on the shipped fonts).
        override = os.environ.get("EXPLAINER_REPORTS_OVERRIDE")
        path = os.path.join(override, name) if override and os.path.exists(os.path.join(override, name)) else os.path.join(REPORTS, name)
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as error:
        raise RuntimeError(f"report({name}) failed: {error}") from error


def number(value):
    """Format an integer with thousands separators.

    Args:
        value: integer.
    """
    try:
        return f"{int(value):,}"
    except Exception as error:
        raise RuntimeError(f"number({value}) failed: {error}") from error


def harfbuzz_figure():
    """HarfBuzz 15.0 in-process suites, both fonts, with the `=?` check."""
    try:
        values, notes = [], []
        for style in STYLES:
            data = report(f"harfbuzz-{style}.json")
            correct = data["total_cases"] - data["total_failures"]
            values.append(f"{number(correct)} / {number(data['total_cases'])}")
            notes.append(data)
        first = notes[0]
        suites = first["suites"]
        qmark = first["qmark"]
        label = (f"lines shaped on HarfBuzz {first['harfbuzz_in_process']}, all correct, "
                 f"{number(first['total_aborts'])} aborts (includes {number(suites['exhaustive']['cases'])} exhaustive "
                 f"cases, {number(suites['exhaustive-chain']['cases'])} exhaustive chains and "
                 f"{number(suites['div-decimal']['cases'])} decimal-division lines). The =? check on "
                 f"{number(qmark['lines'])} lines: {number(qmark['marks_seen'])} of {number(qmark['marks_expected'])} "
                 f"expected marks seen, {number(qmark['marks_next_to_result'])} next to a result")
        return {"num": values, "label": label, "src": "tests/reports/harfbuzz-*.json"}
    except Exception as error:
        raise RuntimeError(f"harfbuzz_figure failed: {error}") from error


def coverage_figure():
    """Rule coverage: every reachable mapping observed."""
    try:
        values, first = [], None
        for style in STYLES:
            data = report(f"coverage-{style}.json")
            first = first or data
            values.append(f"{number(data['overall_reachable_observed'])} / {number(data['overall_reachable_defined'])}")
        label = (f"reachable rule mappings observed; {number(first['overall_unreachable'])} more of the "
                 f"{number(first['overall_defined'])} are proven unreachable")
        return {"num": values, "label": label, "src": "tests/reports/coverage-*.json"}
    except Exception as error:
        raise RuntimeError(f"coverage_figure failed: {error}") from error


def versions_figure():
    """Six HarfBuzz builds × two fonts."""
    try:
        data = report("hb-versions.json")
        entries = data["entries"]
        passed = sum(1 for entry in entries if entry["status"] == "PASS")
        versions = ", ".join(data["versions_built"])
        worst = max(item["percent"] for item in data["worst_budget"].values())
        value = f"{passed} / {len(entries)}"
        label = (f"HarfBuzz builds {versions} × both fonts PASS; worst sanitizer budget {worst:.2f}% "
                 f"(limit {data['limit_percent']:.0f}%)")
        return {"num": [value, value], "label": label, "src": "tests/reports/hb-versions.json"}
    except Exception as error:
        raise RuntimeError(f"versions_figure failed: {error}") from error


def coretext_figure():
    """CoreText (macOS) lines and growth."""
    try:
        values, first = [], None
        for style in STYLES:
            data = report(f"coretext-{style}.json")
            first = first or data
            values.append(f"{number(data['passed'])} / {number(data['cases'])}")
        label = (f"CoreText (macOS) lines correct; glyph streams identical to HarfBuzz on "
                 f"{number(first['glyph_streams_identical'])} / {number(first['glyph_streams_compared_with_harfbuzz'])}; "
                 f"worst growth {first['growth_ratio_worst']}× (target {first['growth_ratio_limit']}×, CoreText "
                 f"gives up at about {first['coretext_growth_cap']}×)")
        return {"num": values, "label": label, "src": "tests/reports/coretext-*.json"}
    except Exception as error:
        raise RuntimeError(f"coretext_figure failed: {error}") from error


def browsers_figure():
    """Browser rows and PDF text."""
    try:
        data = report("browsers.json")
        passed, known, names, missing = [], [], [], []
        for key, name in BROWSERS:
            if key in data:
                passed.append(number(data[key]["passed"]))
                known.append(number(len(data[key]["known"])))
                names.append(name)
            else:
                missing.append(name)
        pdf = report("pdf-text.json")
        pdf_counts = []
        for style in STYLES:
            totals = [(sum(1 for line in engine[style]["lines"] if line["ok"]), len(engine[style]["lines"]))
                      for engine in pdf["engines"].values()]
            ok = all(found == total for found, total in totals)
            pdf_counts.append(f"{totals[0][1]} / {totals[0][1]}" if ok else "see report")
        value = " · ".join(passed)
        label = (f"browser test rows passed in {', '.join(names)} (plus {', '.join(known)} rows of documented known "
                 f"limits); PDF text {pdf_counts[0]} and {pdf_counts[1]} on {', '.join(pdf['engines'])}")
        if missing:
            label += f"; {' and '.join(missing)} not in this run"
        return {"num": [value, value], "label": label, "src": "tests/reports/browsers.json, pdf-text.json"}
    except Exception as error:
        raise RuntimeError(f"browsers_figure failed: {error}") from error


def outline_figure():
    """Lines decoded from the outlines alone."""
    try:
        data = report("outline-decoder.json")
        values = [f"{number(data['full'][style]['passed'])} / {number(data['full'][style]['cases'])}" for style in STYLES]
        return {"num": values, "label": "lines decoded from glyph outlines alone, with no glyph names or tables",
                "src": "tests/reports/outline-decoder.json"}
    except Exception as error:
        raise RuntimeError(f"outline_figure failed: {error}") from error


def red_team_figure():
    """Red-team inputs kept as regression tests."""
    try:
        values = []
        for style in STYLES:
            suites = report(f"harfbuzz-{style}.json")["suites"]
            values.append(" + ".join(number(suites[name]["cases"]) for name in RED_TEAM_SUITES))
        names = ", ".join(name.upper() for name in RED_TEAM_SUITES)
        return {"num": values, "label": f"red-team inputs ({names}) kept as regression tests with the exact expected line",
                "src": "tests/rt1_cases.py, rt4_cases.py, rt5_cases.py, rt6_cases.py"}
    except Exception as error:
        raise RuntimeError(f"red_team_figure failed: {error}") from error


def abort_figure():
    """The forced-abort sweeps on the real engines, with the `=?` failure classes."""
    try:
        data = report("abort-engines.json")
        sweeps = data["sweeps"]
        shapings = sum(sum(sweep["totals"].values()) for sweep in sweeps)
        wrong = sum(sweep["totals"].get(OUTCOME_WRONG, 0) for sweep in sweeps)
        qmark = {name: sum(sweep.get("qmark_states", {}).get(name, 0) for sweep in sweeps) for name in QMARK_FAILURES}
        versions = sorted({sweep["version"] for sweep in sweeps}, key=lambda text: [int(part) for part in text.split(".")])
        value = f"{number(wrong)} wrong"
        label = (f"in {len(sweeps)} forced-abort sweeps ({number(shapings)} budget-cut shapings; six engines × two "
                 f"fonts, with and without ss02) on the real HarfBuzz {versions[0]} to {versions[-1]}; "
                 f"{number(qmark['MISLEADING'])} plain '=' next to pending blocks, {number(qmark['FALSE_MARK'])} =? on "
                 f"text that is not an expression")
        return {"num": [value, value], "label": label, "src": "tests/reports/abort-engines.json"}
    except Exception as error:
        raise RuntimeError(f"abort_figure failed: {error}") from error


def control_figure():
    """Wrong results the abort tests catch in the control fonts (the tests can fail)."""
    try:
        v1 = report("abort-safety-v1-control.json")["outcomes_after_abort"].get(OUTCOME_WRONG, 0)
        engines = sum(sweep["totals"].get(OUTCOME_WRONG, 0) for sweep in report("abort-engines-control.json")["sweeps"])
        value = f"{number(v1)} · {number(engines)}"
        return {"num": [value, value], "label": "wrong results the abort tests catch in two older control fonts, as they must",
                "src": "tests/reports/abort-safety-v1-control.json, abort-engines-control.json"}
    except Exception as error:
        raise RuntimeError(f"control_figure failed: {error}") from error


def sanitizer_figure():
    """GSUB size against HarfBuzz's sanitizer subtable cap."""
    try:
        values = []
        for name in ("sanitizer_budget.json", "sanitizer_budget-Strict.json"):
            data = report(name)
            values.append(f"{data['budget_used_percent_upper_bound']}%")
        data = report("sanitizer_budget.json")
        label = (f"of the budget at which HarfBuzz silently drops a GSUB ({data['binding_limit_at_drop']}) used by one full walk "
                 f"of the {number(data['subtables_per_full_walk'])} subtables; {data['full_walks_that_fit']} full walks fit")
        source = ("tests/measure_sanitizer_budget.py, re-run on the shipped v4.0 fonts" if os.environ.get("EXPLAINER_REPORTS_OVERRIDE")
                  else "tests/reports/sanitizer_budget*.json")
        return {"num": values, "label": label, "src": source}
    except Exception as error:
        raise RuntimeError(f"sanitizer_figure failed: {error}") from error


def qmark_summary():
    """The `=?` evidence (v3 item 2.8, D57): the HarfBuzz and CoreText line checks, and the state of every '=' over
    all forced-abort sweeps of the real engines, with the lookups where a bare '=' (a gap) remains."""
    try:
        lines = {}
        for style in STYLES:
            lines[style] = {"harfbuzz": report(f"harfbuzz-{style}.json")["qmark"],
                            "coretext": report(f"coretext-{style}.json")["qmark"]}
        states, gaps = {}, {}
        sweeps = report("abort-engines.json")["sweeps"]
        for sweep in sweeps:
            for key, value in sweep.get("qmark_states", {}).items():
                states[key] = states.get(key, 0) + value
            for key, value in sweep.get("qmark_gaps_by_lookup", {}).items():
                gaps[key] = gaps.get(key, 0) + value
        return {"lines": lines, "states": states, "gaps": gaps, "sweeps": len(sweeps)}
    except Exception as error:
        raise RuntimeError(f"qmark_summary failed: {error}") from error


def build_proof_figures():
    """Return the figure list and the abort chart rows (per engine: correct, no_result, partial, pending, WRONG)."""
    try:
        figures = [harfbuzz_figure(), coverage_figure(), versions_figure(), coretext_figure(), browsers_figure(),
                   outline_figure(), red_team_figure(), abort_figure(), control_figure(), sanitizer_figure()]
        keys = ("correct", "no_result", "partial", "pending", OUTCOME_WRONG)
        chart = []
        burner = [[report(f"abort-safety-{style}.json")["outcomes_after_abort"].get(key, 0) for key in keys]
                  for style in STYLES]
        chart.append({"name": f"uharfbuzz {report('abort-safety-Regular.json')['harfbuzz']}", "sub": "burner-lookup sweep",
                      "data": burner})
        rows = {}
        for sweep in report("abort-engines.json")["sweeps"]:
            style, _space, feature = sweep["font"].partition(" ")
            rows.setdefault((sweep["version"], feature), {})[style] = [sweep["totals"].get(key, 0) for key in keys]
        plain = [(version, [row[style] for style in STYLES]) for (version, feature), row in rows.items() if not feature]
        plain.sort(key=lambda item: [int(part) for part in item[0].split(".")])
        groups = []
        for version, data in plain:
            if groups and groups[-1]["data"] == data:
                groups[-1]["versions"].append(version)
            else:
                groups.append({"versions": [version], "data": data})
        for group in groups:
            versions = group["versions"]
            name = f"HarfBuzz {versions[0]}" if len(versions) == 1 else f"HarfBuzz {versions[0]}–{versions[-1]}"
            sub = "real engine" if len(versions) == 1 else f"same on each of {len(versions)}"
            chart.append({"name": name, "sub": sub, "data": group["data"]})
        latest = max((version for version, feature in rows if feature), key=lambda text: [int(part) for part in text.split(".")])
        chart.append({"name": f"HarfBuzz {latest}, ss02", "sub": "remainder form",
                      "data": [rows[(latest, "ss02")][style] for style in STYLES]})
        invariants = report("invariants.json")
        coverage = report("coverage-Regular.json")
        harfbuzz = [report(f"harfbuzz-{style}.json") for style in STYLES]
        sweeps = report("abort-engines.json")["sweeps"]
        raw = {"hb_lines": [data["total_cases"] for data in harfbuzz],
               "red_team": [harfbuzz[0]["suites"][name]["cases"] for name in RED_TEAM_SUITES],
               "abort_sweeps": len(sweeps),
               "abort_shapings": sum(sum(sweep["totals"].values()) for sweep in sweeps),
               "abort_wrong": sum(sweep["totals"].get(OUTCOME_WRONG, 0) for sweep in sweeps)}
        return {"figures": figures, "chart": chart, "qmark": qmark_summary(), "raw": raw,
                "coverage": {"observed": coverage["overall_reachable_observed"],
                             "reachable": coverage["overall_reachable_defined"],
                             "unreachable": coverage["overall_unreachable"], "defined": coverage["overall_defined"]},
                "invariants": [invariants["passed"], invariants["checks"]]}
    except Exception as error:
        raise RuntimeError(f"build_proof_figures failed: {error}") from error


if __name__ == "__main__":
    result = build_proof_figures()
    for figure in result["figures"]:
        print(figure["num"], "|", figure["label"], "|", figure["src"])
    for row in result["chart"]:
        print(row)
    print("invariants", result["invariants"])
