"""speed-dummy: does the explainer's grid parser (docs/explainer/build/grid_extra.py) still read a division?

Runs build_division_tables on the current default font, then retries with the operator test widened to kd2Op_.
Usage (from docs/explainer/build): EXPLAINER_WORK=DIR python3 ../../../research/artifacts/speed-dummy/check_explainer.py
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(REPO, "docs", "explainer", "build"))

import grid_extra  # noqa: E402


def run(label):
    """Build the division tables and print each phase's quotient digit and remainder.

    Args:
        label: the printed tag of this attempt.
    """
    try:
        tables = grid_extra.build_division_tables()
        for text, table in tables.items():
            digits = [phase.get("digit") for phase in table["phases"]]
            remainders = [phase.get("remainder") for phase in table["phases"]]
            print(label, text, table["glyphs"], "glyphs; digits", digits, "remainders", remainders)
    except Exception as error:
        print(label, "FAILED:", error)


grid_extra.DIVISION_EXAMPLES = ["1000/37=", "1/97=", "1/12=", "1000/123=", "17/50="]
run("as-is")
source = open(grid_extra.__file__).read().replace('name.startswith("kdOp_")', 'name.startswith(("kdOp_", "kd2Op_"))')
exec(compile(source.replace('if __name__ == "__main__":', 'if False:'), grid_extra.__file__, "exec"), grid_extra.__dict__)
run("kd2Op-aware")
