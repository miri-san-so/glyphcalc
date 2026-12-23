#!/usr/bin/env python3
"""RT4-B (engines, budgets, resource limits): reproduce every finding of research/RT4-B-engines.md.

Prerequisites
    sh research/artifacts/rt4/build_rt4probes.sh       six patched HarfBuzz probes (about 2 minutes)
    swiftc -O research/artifacts/rt4/ctlong.swift -o research/artifacts/rt4/build/bin/ctlong
    Playwright (Python) with /Applications/Google Chrome.app and Playwright's Firefox build

Usage
    python3 attack_b.py list
    python3 attack_b.py <finding> [<finding> ...]      e.g.  python3 attack_b.py f1 f5
    python3 attack_b.py quick                          every finding that needs no browser and < 1 GB

Findings
    f1   HarfBuzz >= 15.2: an abort inside SEAL/REVEAL shows truncated numbers (forced, every op)
    f1n  the same with HarfBuzz 15.2.0's DEFAULT budget: one 656,700-character line (about 600 MB, 25 s)
    f1c  control: the same per-op sweep on 2.6.4 ... 14.2.1 (and max_len sweeps) finds 0 WRONG
    f2   Firefox cuts runs at 32,760 characters mid-number: Regular shows 123456+1=57
    f3   vertical upright text: every hidden glyph advances 1 em (results ~170 em below their '=')
    f4   layout time of 100,000-character lines in Chrome and Firefox
    f5   HarfBuzz 2.x output cap depends on the buffer's earlier allocations (D38 pattern)
    f6   CoreText does not run GSUB at all on a line longer than 10,240 UTF-16 units
    f7   ss01 + abort: finished results drawn as 7-segment digits (12.x-15.x)
    f8   one trailing digit blanks every result of a chained line (guard cascade)
    f9   max_ops int overflow at 524,288 (12-15.1) / 2,097,152 (3.x-11.x) characters
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

PYTHON = sys.executable
QUICK = ("f1", "f1c", "f5", "f6", "f7", "f8")
MIXED_LINE = "129+871= 3-5= 12\u00d79= 17/5="


def run_script(arguments, environment=None):
    """Run one of the sibling scripts and stream its output.

    Args:
        arguments: script name and its arguments.
        environment: optional extra environment variables.
    """
    try:
        command = [PYTHON, os.path.join(rt4lib.HERE, arguments[0])] + list(arguments[1:])
        subprocess.run(command, check=True, env=dict(os.environ, **(environment or {})))
    except Exception as error:
        raise RuntimeError(f"run_script({arguments}) failed: {error}") from error


def finding_f1():
    """Walk the abort point back from the end of the mixed line on 15.2.0 and print each new output."""
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        for version in ("14.2.1", "15.2.0"):
            full = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(MIXED_LINE, rt4lib.UNLIMITED_OPS, None)])[0]
            budgets = list(range(full.ops_used - 1, full.ops_used - 400, -1))
            shaped = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(MIXED_LINE, budget, None) for budget in budgets])
            print(f"== HarfBuzz {version}: cost {full.ops_used} ops; outputs as the abort moves earlier:")
            previous = None
            for budget, result in zip(budgets, shaped):
                outcome, seen = judge.classify(result, MIXED_LINE)
                if seen != previous:
                    print(f"   {full.ops_used - budget:4} ops short: {outcome:9} {seen!r}")
                    previous = seen
        run_script(["sweep_budget.py", "--versions", "15.2.0", "--max-shapes", "3000"])
    except Exception as error:
        raise RuntimeError(f"finding_f1 failed: {error}") from error


def finding_f5():
    """Shape `1+1= ` x n on HarfBuzz 2.6.4 with a fresh buffer, ascending reuse and descending reuse."""
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        counts = list(range(40, 82))
        rows = {}
        for label, order, fresh in (("fresh", counts, True), ("reuse-up", counts, False),
                                    ("reuse-down", counts[::-1], False)):
            environment_key = "RT4_FRESH"
            if fresh:
                os.environ[environment_key] = "1"
            else:
                os.environ.pop(environment_key, None)
            texts = ["1+1= " * count for count in order]
            shaped = rt4lib.run_probe("2.6.4", rt4lib.STYLE_REGULAR, texts)
            rows[label] = {count: judge.classify(result, text)[0][0] for count, result, text in zip(order, shaped, texts)}
        os.environ.pop("RT4_FRESH", None)
        print("n          " + "".join(f"{count:3}" for count in counts))
        for label, row in rows.items():
            print(f"{label:11}" + "".join(f"{row[count]:>3}" for count in counts))
        print("(c = every sum correct, n = no result on the whole line)")
    except Exception as error:
        raise RuntimeError(f"finding_f5 failed: {error}") from error


def finding_f6():
    """Find the line length at which CoreText stops applying GSUB."""
    try:
        import coretext_long

        for length in (10240, 10241):
            text = "129+871= " + "a" * (length - 9)
            runs, glyphs, _elapsed, shown = coretext_long.run_ctlong([text])[0]
            print(f"CoreText, {length} UTF-16 units: {glyphs} glyphs ({glyphs / length:.2f}x), result {shown}")
        run_script(["coretext_long.py"])
    except Exception as error:
        raise RuntimeError(f"finding_f6 failed: {error}") from error


def finding_f8():
    """Show that one trailing unfinished expression blanks every result of a chained line."""
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        for text in ("1+1= 2+2= 3+3= 4+4=", "1+1= 2+2= 3+3= 4+4= 5", "1+1= 2+2= 3+3= 4+4= 1+2"):
            shaped = rt4lib.run_probe("15.2.0", rt4lib.STYLE_REGULAR, [text])[0]
            print(f"{text!r:30} -> {judge.visible(shaped, text)!r}")
    except Exception as error:
        raise RuntimeError(f"finding_f8 failed: {error}") from error


def finding_f9():
    """Shape a one-sum line padded to the max_ops overflow length on 14.2.1, 11.0.0 and 15.2.0."""
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        os.environ["RT4_ONLY"] = "res"
        try:
            for version, lengths in (("14.2.1", (524287, 524288)), ("11.0.0", (2097151, 2097152)), ("15.2.0", (524288,))):
                for length in lengths:
                    text = "129+871= " + "x" * (length - 9)
                    shaped = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [text], timeout=3000)[0]
                    shown = "".join(judge.display_map.get(name, "?") for name in shaped.names)
                    print(f"{version:7} {length:8} chars: budget {shaped.ops_budget:12} -> result {shown!r}")
        finally:
            os.environ.pop("RT4_ONLY", None)
    except Exception as error:
        raise RuntimeError(f"finding_f9 failed: {error}") from error


FINDINGS = {
    "f1": finding_f1,
    "f1n": lambda: run_script(["natural_reach.py", "--reps", "43780"]),
    "f1c": lambda: (run_script(["sweep_budget.py", "--versions", "2.6.4,3.4.0,8.0.0,11.0.0,14.2.1", "--lines", "all",
                                "--max-shapes", "3000"]),
                    run_script(["sweep_budget.py", "--limit", "len", "--lines", "all", "--max-shapes", "2000"],
                               {"RT4_FRESH": "1"})),
    "f2": lambda: run_script(["browser_long_run_split.py"]),
    "f3": lambda: run_script(["browser_css_matrix.py", "--browsers", "chrome,firefox"]),
    "f4": lambda: run_script(["browser_dos.py"]),
    "f5": finding_f5,
    "f6": finding_f6,
    "f7": lambda: run_script(["sweep_beads.py"]),
    "f8": finding_f8,
    "f9": finding_f9,
}


def main(argv=None):
    """Run the requested findings.

    Args:
        argv: argument list.
    """
    try:
        sys.stdout.reconfigure(line_buffering=True)
        arguments = list(sys.argv[1:] if argv is None else argv)
        if not arguments or arguments == ["list"]:
            print(__doc__)
            return 0
        if arguments == ["quick"]:
            arguments = list(QUICK)
        os.environ.setdefault("RT4_SCRATCH", rt4lib.SCRATCH_DIR)
        for name in arguments:
            if name not in FINDINGS:
                raise ValueError(f"unknown finding {name!r}; try: list")
            print(f"\n######## {name}")
            FINDINGS[name]()
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
