#!/usr/bin/env python3
"""RT8: summarise results/browser/<browser>.json (browser_rt8.py): per browser, release and style, the split rows
that differ from the whole-run prediction, grouped by splitter, with the uharfbuzz drawing of the whole run.

Usage: python3 research/artifacts/rt8/analyze_rt8.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results", "browser")


def main():
    """Print every non-matching row of every browser."""
    try:
        for browser in ("chrome", "firefox", "webkit"):
            report = json.load(open(os.path.join(RESULTS, f"{browser}.json"), encoding="utf-8"))
            print(f"=== {browser} {report['version']}")
            for record in report["records"]:
                if record["kind"] != "split" or record["body"] != "1000/373=" and record["body"] != "1000/37=":
                    print("OTHER", record)
                    continue
                print(f"{record['release']:4} {record['style']:7} {record['verdict']:11} {record['splitter']:5} "
                      f"{record['text']:40} meas {record['measured_cells']:6} whole {record['whole_cells']:5} "
                      f"split {record['split_cells']:5} typed {record['typed_cells']:3} hb-whole: {record['uharfbuzz_draws']}")
        return 0
    except Exception as error:
        print(f"analyze failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
