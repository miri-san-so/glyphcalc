#!/usr/bin/env python3
"""RT9: pair browser_rt8's recorded rows of the two releases (k3 = B0, v30 = v3.1) and count the rows whose measured
width or verdict differs (the tallies alone could hide a swap).

Usage: python3 research/artifacts/rt9/browser_pair_rt9.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BROWSERS = ("chrome", "firefox", "webkit")


def row_key(record):
    """Return the identity of a row apart from its release.

    Args:
        record: one browser_rt8 record.
    """
    try:
        return (record["style"], record["kind"], record["text"], record["ss02"], record["splitter"], record["position"])
    except Exception as error:
        raise RuntimeError(f"row_key failed: {error}") from error


def main():
    """Print, per browser, the paired rows and the differing ones."""
    try:
        for browser in BROWSERS:
            with open(os.path.join(HERE, "results", "browser", f"{browser}.json"), encoding="utf-8") as handle:
                data = json.load(handle)
            releases = {}
            for record in data["records"]:
                releases.setdefault(record["release"], {})[row_key(record)] = (record["verdict"], record["measured_cells"])
            candidate, reference = releases.get("k3", {}), releases.get("v30", {})
            keys = set(candidate) | set(reference)
            differing = [key for key in keys if candidate.get(key) != reference.get(key)]
            print(browser, data["version"], "recorded rows", len(data["records"]), "paired", len(keys),
                  "differing", len(differing), differing[:3])
        return 0
    except Exception as error:
        print(f"browser_pair_rt9 failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
