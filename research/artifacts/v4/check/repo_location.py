"""Find the repository the v4 checkers run against and load the v3.4 check_lib with that repository as its REPO_DIR.

Order: environment variable GLYPHCALC_REPO, the repository that contains this file, the git top level of the current
directory. The tests and sources of that repository are the ones the checkers import (testlib, constants).
"""

import importlib.util
import os
import re
import subprocess
import sys

ENV_REPO = "GLYPHCALC_REPO"
MARKER = os.path.join("glyphcalc", "tests", "testlib.py")
CHECK_LIB_RELATIVE = os.path.join("research", "artifacts", "v3.4", "check")
HERE = os.path.dirname(os.path.abspath(__file__))
FALLBACK_REPO = None


def find_repo():
    """Return the repository root (a directory holding glyphcalc/tests/testlib.py)."""
    try:
        candidates = [os.environ.get(ENV_REPO), HERE]
        for start in candidates:
            current = start
            while current and current != os.path.dirname(current):
                if os.path.exists(os.path.join(current, MARKER)):
                    return current
                current = os.path.dirname(current)
        try:
            top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                                 check=True).stdout.strip()
            if os.path.exists(os.path.join(top, MARKER)):
                return top
        except Exception:
            pass
        if FALLBACK_REPO and os.path.exists(os.path.join(FALLBACK_REPO, MARKER)):
            return FALLBACK_REPO
        raise RuntimeError(f"no GlyphCalc repository found: set {ENV_REPO} or run from inside a checkout")
    except Exception as error:
        raise RuntimeError(f"find_repo failed: {error}") from error


def load_check_lib(repo):
    """Import research/artifacts/v3.4/check/check_lib.py as module `check_lib` with its REPO_DIR set to `repo`.

    Args:
        repo: repository root.
    """
    try:
        if "check_lib" in sys.modules:
            return sys.modules["check_lib"]
        folder = os.path.join(repo, CHECK_LIB_RELATIVE)
        sys.path.insert(0, folder)
        with open(os.path.join(folder, "check_lib.py"), encoding="utf-8") as handle:
            source = handle.read()
        source = re.sub(r'(?m)^REPO_DIR = .*$', f"REPO_DIR = {repo!r}", source, count=1)
        spec = importlib.util.spec_from_loader("check_lib", loader=None)
        module = importlib.util.module_from_spec(spec)
        module.__file__ = os.path.join(folder, "check_lib.py")
        sys.modules["check_lib"] = module
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        return module
    except Exception as error:
        raise RuntimeError(f"load_check_lib failed: {error}") from error


REPO_DIR = find_repo()
CHECK_LIB = load_check_lib(REPO_DIR)
