"""Benchmark HarfBuzz GSUB shaping on synthetic multi-pass transducer fonts."""
import json
import os
import random
import subprocess
import sys
import time

sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import make_single_subtable, make_lookup, build_font_programmatic, shape_py
from fontTools.ttLib.tables import otTables
from fontTools.otlLib import builder as otl_builder
from fontTools.ttLib import TTFont

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts/perf"
STATE_COUNT = 30
LEFT_LIMIT = 10
PASS_COUNTS = [50, 200, 1000, 5000]
LENGTHS = [30, 300, 3000]
MIN_SECONDS = 1.0
STATE_NAMES = [f"s{index}" for index in range(STATE_COUNT)]
CHAR_MAP = {ord("a") + index: STATE_NAMES[index] for index in range(STATE_COUNT)}
GLYPH_ORDER = [".notdef"] + STATE_NAMES
GLYPH_MAP = {name: index for index, name in enumerate(GLYPH_ORDER)}


def build_set_lookups():
    """Build the 30 shared nested SET_k lookups (Type 1, every s_j -> s_k).

    Returns:
        list of otTables.Lookup.
    """
    try:
        return [make_lookup(1, [make_single_subtable({name: STATE_NAMES[target] for name in STATE_NAMES})])
                for target in range(STATE_COUNT)]
    except Exception as error:
        raise RuntimeError(f"set lookups failed: {error}") from error


def build_pass_body(variant, pad=False):
    """Build pass body v: one Format 1 ChainContextSubst with 300 rules.

    Args:
        variant: body index v.

    Returns:
        otTables.Lookup (Type 6 wrapped in Extension).
    """
    try:
        subtable = otTables.ChainContextSubst()
        subtable.Format = 1
        subtable.Coverage = otl_builder.buildCoverage(STATE_NAMES, GLYPH_MAP)
        rule_sets = []
        for current in range(STATE_COUNT):
            rules = []
            for left in range(LEFT_LIMIT):
                rule = otTables.ChainSubRule()
                rule.Backtrack = [STATE_NAMES[left]]
                rule.BacktrackGlyphCount = 1
                rule.Input = []
                rule.InputGlyphCount = 1
                rule.LookAhead = []
                rule.LookAheadGlyphCount = 0
                record = otTables.SubstLookupRecord()
                record.SequenceIndex = 0
                record.LookupListIndex = (left + current + variant) % STATE_COUNT
                rule.SubstLookupRecord = [record]
                rule.SubstCount = 1
                rules.append(rule)
            if pad:
                # unreachable shadowed rule (same backtrack as the left=0 rule, which always matches first);
                # its lookup indices encode (current, variant) so every rule set differs byte-wise
                shadow = otTables.ChainSubRule()
                shadow.Backtrack = [STATE_NAMES[0]]
                shadow.BacktrackGlyphCount = 1
                shadow.Input = []
                shadow.InputGlyphCount = 1
                shadow.LookAhead = []
                shadow.LookAheadGlyphCount = 0
                shadow_records = []
                for target in (current, variant):
                    shadow_record = otTables.SubstLookupRecord()
                    shadow_record.SequenceIndex = 0
                    shadow_record.LookupListIndex = target
                    shadow_records.append(shadow_record)
                shadow.SubstLookupRecord = shadow_records
                shadow.SubstCount = 2
                rules.append(shadow)
            rule_set = otTables.ChainSubRuleSet()
            rule_set.ChainSubRule = rules
            rule_set.ChainSubRuleCount = len(rules)
            rule_sets.append(rule_set)
        subtable.ChainSubRuleSet = rule_sets
        subtable.ChainSubRuleSetCount = len(rule_sets)
        return make_lookup(6, [subtable])
    except Exception as error:
        raise RuntimeError(f"pass body failed: {error}") from error


def build_perf_font(pass_count, variant_count, path, pad=False):
    """Build a font with pass_count passes using variant_count distinct bodies.

    Args:
        pass_count: P (0 means no GSUB lookups at all).
        variant_count: V.
        path: output path.

    Returns:
        dict with build_seconds, file_size, gsub_size.
    """
    try:
        start_time = time.perf_counter()
        if pass_count == 0:
            lookups = build_set_lookups()
            feature_indices = []
        else:
            lookups = build_set_lookups()
            bodies = [build_pass_body(variant, pad) for variant in range(variant_count)]
            lookups += [bodies[index % variant_count] for index in range(pass_count)]
            feature_indices = list(range(STATE_COUNT, STATE_COUNT + pass_count))
        stats = build_font_programmatic(STATE_NAMES, CHAR_MAP, lookups, feature_indices, path)
        build_seconds = time.perf_counter() - start_time
        gsub_size = len(TTFont(path, lazy=True).reader["GSUB"])
        return {"build_seconds": build_seconds, "file_size": stats["file_size"], "gsub_size": gsub_size}
    except Exception as error:
        return {"error": str(error)}


def simulate(initial_states, pass_count, variant_count):
    """Yield the state list after each pass using the reference transducer.

    Args:
        initial_states: list of ints.
        pass_count: number of passes.
        variant_count: V.

    Yields:
        (pass number starting at 1, list of states) - list is reused/mutated copy-safe (new list each pass).
    """
    try:
        states = list(initial_states)
        for pass_index in range(pass_count):
            variant = pass_index % variant_count
            for position in range(1, len(states)):
                left = states[position - 1]
                if left < LEFT_LIMIT:
                    states[position] = (left + states[position] + variant) % STATE_COUNT
            yield pass_index + 1, list(states)
    except Exception as error:
        raise RuntimeError(f"simulation failed: {error}") from error


def judge(actual_states, initial_states, pass_count, variant_count):
    """Compare actual output with the simulation.

    Args:
        actual_states: list of ints from HarfBuzz.
        initial_states: input states.
        pass_count: P.
        variant_count: V.

    Returns:
        string: 'OK' or 'k=<best pass count> (exact|partial, mismatches=n)'.
    """
    try:
        if actual_states == list(initial_states) and pass_count == 0:
            return "OK"
        best = (len(initial_states) + 1, 0, False)
        if actual_states != list(initial_states):
            best = (sum(1 for a, b in zip(actual_states, initial_states) if a != b), 0, False)
        else:
            best = (0, 0, True)
        for pass_number, states in simulate(initial_states, pass_count, variant_count):
            if states == actual_states:
                return "OK" if pass_number == pass_count else f"k={pass_number} exact"
            mismatches = sum(1 for sim, act in zip(states, actual_states) if sim != act)
            if mismatches < best[0]:
                best = (mismatches, pass_number, False)
        return f"k~{best[1]} partial (mismatches={best[0]})" if not best[2] else "k=0 exact"
    except Exception as error:
        return f"judge error {error}"


def to_states(glyph_records):
    """Convert glyph records to state ints.

    Args:
        glyph_records: list of (glyph name, cluster).

    Returns:
        list of ints.
    """
    try:
        return [int(name[1:]) for name, _cluster in glyph_records]
    except Exception as error:
        raise RuntimeError(f"state conversion failed: {error}") from error


def cli_time(path, text, seconds_per_shape):
    """Time hb-shape CLI per shape.

    Args:
        path: font path.
        text: text.
        seconds_per_shape: estimate for choosing iterations.

    Returns:
        (microseconds per shape, state list from one json run).
    """
    try:
        iterations = max(3, int(MIN_SECONDS / max(seconds_per_shape, 1e-6)) + 1)
        start_time = time.perf_counter()
        with open(os.devnull, "w") as sink:
            subprocess.run([hbtest.HB_SHAPE_BINARY, path, "--text=" + text, f"--num-iterations={iterations}",
                            "--no-positions"], stdout=sink, stderr=sink, check=False)
        elapsed = (time.perf_counter() - start_time) / iterations
        return elapsed * 1e6
    except Exception as error:
        return -1.0


def cli_states(path, text):
    """Get states from a single hb-shape run (json).

    Args:
        path: font path.
        text: text.

    Returns:
        list of ints.
    """
    try:
        completed = subprocess.run([hbtest.HB_SHAPE_BINARY, path, "--text=" + text, "--no-positions",
                                    "--output-format=json"], capture_output=True, text=True)
        records = json.loads([line for line in completed.stdout.splitlines() if line.strip()][0])
        return [int(record["g"][1:]) for record in records]
    except Exception as error:
        return []


def bench_font(path, pass_count, variant_count, label):
    """Run all lengths on one font.

    Args:
        path: font path.
        pass_count: P.
        variant_count: V.
        label: tag.

    Returns:
        list of per-length result dicts.
    """
    try:
        results = []
        for length in LENGTHS:
            rng = random.Random(1234 + length)
            initial_states = [rng.randrange(STATE_COUNT) for _ in range(length)]
            text = "".join(chr(ord("a") + value) for value in initial_states)
            failures_before = len(hbtest.SHAPE_FAILURES)
            glyph_records, first_seconds = shape_py(path, text, 1)
            iterations = max(3, int(MIN_SECONDS / max(first_seconds, 1e-6)) + 1)
            failures_mid = len(hbtest.SHAPE_FAILURES)
            glyph_records, seconds = shape_py(path, text, iterations)
            failed = failures_mid > failures_before
            actual = to_states(glyph_records)
            verdict = judge(actual, initial_states, pass_count, variant_count) if len(actual) == length \
                else f"length changed {len(actual)}"
            cli_micro = cli_time(path, text, seconds)
            cli_actual = cli_states(path, text)
            cli_same = "cli=same" if cli_actual == actual else "cli=DIFF"
            row = {"label": label, "P": pass_count, "V": variant_count, "length": length,
                   "py_us": seconds * 1e6, "cli_us": cli_micro, "verdict": verdict,
                   "hb_false": failed, "cli_same": cli_same, "iters": iterations}
            print(json.dumps(row), flush=True)
            results.append(row)
        return results
    except Exception as error:
        print("bench error", error, flush=True)
        return []


def main():
    """Entry point: build and benchmark baseline, each P, and the V=1000 variant.

    Returns:
        None.
    """
    try:
        only = sys.argv[1:] 
        configs = [(0, 1, "base")] + [(count, min(count, 100), "main") for count in PASS_COUNTS] + [(1000, 1000, "distinct"), (200, 100, "pad"), (1000, 100, "pad"), (5000, 100, "pad"), (1000, 1000, "padv1000")]
        for pass_count, variant_count, label in configs:
            if only and f"{label}{pass_count}" not in only:
                continue
            path = f"{FONT_DIR}/perf_{label}_P{pass_count}_V{variant_count}.ttf"
            stats = build_perf_font(pass_count, variant_count, path, label.startswith("pad"))
            print(json.dumps({"label": label, "P": pass_count, "V": variant_count, "build": stats}), flush=True)
            if "error" in stats:
                continue
            bench_font(path, pass_count, variant_count, label)
    except Exception as error:
        print("main error", error)


if __name__ == "__main__":
    main()
