#!/usr/bin/env python3
"""RT10: forced budget cuts on divisors typed with leading zeros and the edge sizes (v3.3-speed).

Runs glyphcalc/tests/test_abort_engines.py unchanged except that its corpus is replaced by RT10_LINES (with the
style's sentinel prefix). Every other argument (--versions, --styles, --samples, --jobs, --report) is passed through.

Usage:
    python3 research/artifacts/rt10/abort_rt10.py --versions 2.6.4,3.4.0,11.0.0,14.2.1,15.2.0 \
        --styles Regular,Strict --jobs 4 --report research/artifacts/rt10/results/abort-rt10.json
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS_DIR = os.path.join(HERE, "..", "..", "..", "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_abort_engines  # noqa: E402
import test_harfbuzz  # noqa: E402

DIVIDE = "\u00f7"
TWENTY = "12345678901234567890"
RT10_LINES = (
    "1000/00=", "7/00=", "0/00=", "00/00=", "1000/0=", "1000/01=", "1000/007=", "1000/000=", "1000/0000=",
    f"1000{DIVIDE}00=", f"7{DIVIDE}01=", "-1000/00=", f"-7{DIVIDE}00=", "-1000/01=", "-1000/037=",
    "1000/037=", "12/00= 1000/37=", "1000/37= 12/00=", f"{TWENTY}/00=", f"{TWENTY}/7=", f"{TWENTY}/37=",
    f"{TWENTY}/01=", "0/7=", "-0/7=", "7/1=", "99/99=", "1/99=", "1000/37=", "1/12=", "5/0=", "1/007=",
    "17/5= 1/12= 1000/123= 12+34= 6*7=",
)


def rt10_corpus(max_digits, boundary_mode, tier1_digits=None, qmark=False):
    """Return RT10's lines with the sentinel prefix of the boundary mode (replaces test_abort_engines.corpus).

    Args:
        max_digits: N (unused; the lines are fixed).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        tier1_digits: unused.
        qmark: unused (the `=?` states are judged on every shaping anyway).
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        return [" ".join(prefix + part for part in line.split(" ")) for line in RT10_LINES]
    except Exception as error:
        raise RuntimeError(f"rt10_corpus failed: {error}") from error


# Patched at import so that the sweep's worker processes (spawned, they re-import this module) see it too.
test_abort_engines.corpus = rt10_corpus


def main():
    """Run the sweep with the patched corpus; return its exit status."""
    try:
        return test_abort_engines.main(sys.argv[1:])
    except Exception as error:
        raise RuntimeError(f"abort_rt10 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
