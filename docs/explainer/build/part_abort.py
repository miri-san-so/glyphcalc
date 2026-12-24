"""Per-op abort sweeps on the real HarfBuzz probes (reimplements test_abort_engines with temp files in WORK)."""
import json
import subprocess
import tempfile

from common import *

VERSIONS = ["15.2.0", "14.2.1", "11.0.0"]
LINES = ["129+871=", "1000/37=", "512*512=", "129+871= 3-5= 17/5="]
QMARK_STATES = test_abort_safety.QMARK_STATES
UNLIMITED = 1 << 30
DENSE = ("SEAL", "REVEAL")
MAX_SPARSE = 1500
FULL_LIMIT = 6000
OUTCOMES = test_abort_safety.OUTCOMES


def case_line(text, max_ops):
    """Return one probe case line.

    Args:
        text: input line.
        max_ops: ops budget.
    """
    try:
        return f"!{int(max_ops)} ~{UNLIMITED} " + " ".join(f"{ord(character):x}" for character in text)
    except Exception as error:
        raise RuntimeError(f"case_line failed: {error}") from error


PROBE_NAME_MAPS = {}


def probe_name_map(font_path):
    """Return {printed post name: internal name} for a font with a glyph-ID map (v3.1 unique `uXXXX.<n>` names,
    RT8-N F3), or None for a font whose post names carry the internal name (v3.0 and older). Truncated copies keep
    the post table, so the map of FONT serves them too.

    Args:
        font_path: the source TTF (FONT).
    """
    try:
        if font_path not in PROBE_NAME_MAPS:
            id_names = constants.load_glyph_id_names(font_path)
            if id_names is None:
                PROBE_NAME_MAPS[font_path] = None
            else:
                printed = TTFont(font_path).getGlyphOrder()
                if len(set(printed)) != len(printed):
                    raise ValueError("repeated post names: the probe's names cannot be mapped back")
                PROBE_NAME_MAPS[font_path] = dict(zip(printed, id_names))
        return PROBE_NAME_MAPS[font_path]
    except Exception as error:
        raise RuntimeError(f"probe_name_map({font_path}) failed: {error}") from error


def run_probe(probe, font_path, cases, source_font=None):
    """Return [(ok, ops used, names, clusters)] for (text, max_ops) cases.

    Args:
        probe: probe binary path.
        font_path: TTF.
        cases: list of (text, budget).
        source_font: the font the TTF was cut from (its glyph-ID map decodes the names); None: font_path itself.
    """
    try:
        name_map = probe_name_map(source_font or font_path)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=WORK, delete=False, encoding="utf-8") as handle:
            handle.write("\n".join(case_line(text, budget) for text, budget in cases) + "\n")
            cases_path = handle.name
        try:
            done = subprocess.run([probe, font_path, cases_path], capture_output=True, text=True, check=True)
        finally:
            os.unlink(cases_path)
        results = []
        for line in done.stdout.splitlines():
            if line.startswith("VERSION\t"):
                continue
            fields = line.split("\t", 4)
            names, clusters = [], []
            if len(fields) > 4 and fields[4]:
                for item in fields[4].split("|"):
                    name, cluster = item.rsplit("=", 1)
                    names.append(name_map[name] if name_map is not None and name in name_map
                                 else constants.internal_glyph_name(name))
                    clusters.append(int(cluster))
            results.append((fields[0] == "1", int(fields[1]) - int(fields[2]), names, clusters))
        if len(results) != len(cases):
            raise RuntimeError(f"expected {len(cases)} results, got {len(results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"run_probe failed: {error}") from error


def plan(costs, total):
    """Return [(budget, lookup name)] following the task rule.

    Args:
        costs: prefix costs c_0..c_n.
        total: unlimited cost C.
    """
    try:
        intervals = [("before-rlig", 0, costs[0])]
        intervals += [(LOOKUPS[index], costs[index], costs[index + 1]) for index in range(len(LOOKUPS))]
        owner = {}
        for name, start, stop in intervals:
            for budget in range(start, stop):
                owner[budget] = name
        budgets = [budget for budget in range(total) if budget in owner]
        if total > FULL_LIMIT:
            dense = [budget for budget in budgets if owner[budget] in DENSE]
            other = [budget for budget in budgets if owner[budget] not in DENSE]
            if len(other) > MAX_SPARSE:
                step = (len(other) - 1) / (MAX_SPARSE - 1)
                other = sorted({other[round(step * index)] for index in range(MAX_SPARSE)})
            budgets = sorted(set(dense + other))
        return [(budget, owner[budget]) for budget in budgets]
    except Exception as error:
        raise RuntimeError(f"plan failed: {error}") from error


def build_abort():
    """Return (abort dict, problems)."""
    try:
        paths = truncated_paths(FONT, "regular")
        widths, display_map = testlib.load_display_map(DISPLAY)
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE)
        out, problems = {}, []
        for version in VERSIONS:
            probe = os.path.join(PROBE_DIR, f"rt4probe-{version}")
            out[version] = {}
            for text in LINES:
                prefix = [run_probe(probe, path, [(text, UNLIMITED)], FONT)[0] for path in paths]
                costs = [item[1] for item in prefix]
                ok, total, names, clusters = prefix[-1]
                clean = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map), False)
                if not ok or test_abort_safety.classify(clean, text, oracle) != test_abort_safety.OUTCOME_CORRECT:
                    problems.append(f"{version} {text}: unlimited shaping not correct: {clean!r}")
                full = test_abort_safety.visible_text(
                    testlib.decode_glyphs(names, clusters, text, display_map, mark_qmark=True), False)
                if full != oracle.render(text, mark_qmark=True):
                    problems.append(f"{version} {text}: unlimited shaping does not match the marked Oracle: {full!r}")
                if any(later < earlier for earlier, later in zip(costs, costs[1:])):
                    problems.append(f"{version} {text}: non-monotone prefix costs")
                budgets = plan(costs, total)
                shaped = run_probe(probe, FONT, [(text, budget) for budget, _name in budgets])
                counts = dict.fromkeys(OUTCOMES, 0)
                qmark_counts = dict.fromkeys(QMARK_STATES, 0)
                runs = []
                for (budget, lookup), (_ok, _used, got_names, got_clusters) in zip(budgets, shaped):
                    plain = test_abort_safety.visible_text(
                        testlib.decode_glyphs(got_names, got_clusters, text, display_map), False)
                    outcome = test_abort_safety.classify(plain, text, oracle)
                    counts[outcome] += 1
                    # What the reader sees, with every `=?` kept (QMARK_SENTINEL after its '='), and the state of
                    # each '=' (v3 item 2.8, D57); the outcome class is computed on the text without the marks.
                    seen = test_abort_safety.visible_text(
                        testlib.decode_glyphs(got_names, got_clusters, text, display_map, mark_qmark=True), False)
                    if outcome == test_abort_safety.OUTCOME_WRONG:
                        problems.append(f"!!! WRONG {version} {text!r} budget {budget} {lookup}: {plain!r}")
                    else:
                        for key, value in test_abort_safety.qmark_states(seen, text, oracle).items():
                            qmark_counts[key] += value
                            if value and key in test_abort_safety.QMARK_FAILURES:
                                problems.append(f"!!! {key} {version} {text!r} budget {budget} {lookup}: {seen!r}")
                    if runs and (runs[-1]["lookup"], runs[-1]["outcome"], runs[-1]["seen"]) == (lookup, outcome, seen):
                        runs[-1]["to"] = budget
                        runs[-1]["n"] += 1
                    else:
                        runs.append({"from": budget, "to": budget, "lookup": lookup, "outcome": outcome,
                                     "seen": seen, "n": 1})
                out[version][text] = {"cost": total, "prefix_costs": costs, "budgets_tested": len(budgets),
                                      "exhaustive": total <= FULL_LIMIT, "totals": counts, "qmark": qmark_counts,
                                      "full": full, "runs": runs}
                print(version, text, "C", total, "tested", len(budgets), counts,
                      {key: value for key, value in qmark_counts.items() if value}, "runs", len(runs), flush=True)
        return out, problems
    except Exception as error:
        raise RuntimeError(f"build_abort failed: {error}") from error


if __name__ == "__main__":
    data, problems = build_abort()
    print(problems[:10])
    json.dump(data, open(os.path.join(WORK, "abort.json"), "w"), ensure_ascii=False)
