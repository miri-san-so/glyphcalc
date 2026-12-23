#!/usr/bin/env bash
# Build the budget-override probes used by tests/test_abort_engines.py (decision D50, RT4-B).
#
# Usage: tests/hb_versions/build_abort_probes.sh [VERSION ...]     (default: all six versions)
#
# Needs the release tarballs that build_harfbuzz.sh downloads (tests/hb_versions/build/downloads; run that
# script first) and clang++ or g++. For every version the tarball is extracted, patched by
# research/artifacts/rt4/rt4_patch_budget.py (RT4_MAX_OPS / a "!<ops> " case prefix replaces the engine's
# max_ops right after the engine computes it; the probe reports the ops left) and compiled with
# research/artifacts/rt4/rt4probe.cc into tests/hb_versions/build/abort/bin/rt4probe-<version>.
# Nothing else in the engine changes, so an abort lands where that version's own accounting puts it.
# Existing binaries are skipped; at most 2 builds run at once (about 2 minutes for all six).
# Everything under tests/hb_versions/build/ is git-ignored.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../../.." && pwd)"
export BUILD_DIR="${HERE}/build/abort"
export TARBALL_DIR="${TARBALL_DIR:-${HERE}/build/downloads}"

if [ ! -d "${TARBALL_DIR}" ]; then
  echo "no tarballs in ${TARBALL_DIR}: run tests/hb_versions/build_harfbuzz.sh first (it downloads them)" >&2
  exit 1
fi
exec bash "${REPO}/research/artifacts/rt4/build_rt4probes.sh" "$@"
