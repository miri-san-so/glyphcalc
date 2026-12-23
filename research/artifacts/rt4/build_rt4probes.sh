#!/usr/bin/env bash
# Build the RT4-B budget-override probes (rt4probe-<version>) for the six HarfBuzz versions.
#
# Usage: research/artifacts/rt4/build_rt4probes.sh [VERSION ...]
# Needs the release tarballs that glyphcalc/tests/hb_versions/build_harfbuzz.sh downloads
# (TARBALL_DIR, default: that script's build/downloads in the main checkout or this worktree).
# Sources are extracted into BUILD_DIR/src (default: research/artifacts/rt4/build, git-ignored),
# patched by rt4_patch_budget.py and compiled with hbshape's flags. At most 2 builds run at once.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/../../.." && pwd)"
BUILD_DIR="${BUILD_DIR:-${HERE}/build}"
TARBALL_DIR="${TARBALL_DIR:-${REPO}/glyphcalc/tests/hb_versions/build/downloads}"
ALL_VERSIONS="2.6.4 3.4.0 8.0.0 11.0.0 14.2.1 15.2.0"
COMPILER="${CXX:-clang++}"

# Build one version into ${BUILD_DIR}/bin/rt4probe-<version>.
build_one() {
  local version="$1"
  local tree="${BUILD_DIR}/src/harfbuzz-${version}"
  local binary="${BUILD_DIR}/bin/rt4probe-${version}"
  if [ -x "${binary}" ]; then echo "${version}: SKIPPED (exists)"; return 0; fi
  rm -rf "${tree}"
  tar -xf "${TARBALL_DIR}/harfbuzz-${version}.tar.xz" -C "${BUILD_DIR}/src" || { echo "${version}: FAILED extract"; return 1; }
  python3 -I "${HERE}/rt4_patch_budget.py" "${tree}" || { echo "${version}: FAILED patch"; return 1; }
  "${COMPILER}" -std=c++14 -O1 -w -fno-exceptions -fno-rtti -DHB_NO_PRAGMA_GCC_DIAGNOSTIC_ERROR \
      -I"${tree}/src" "${tree}/src/harfbuzz.cc" "${HERE}/rt4probe.cc" -o "${binary}" \
      > "${BUILD_DIR}/logs/build-${version}.log" 2>&1 || { echo "${version}: FAILED compile"; return 1; }
  echo "${version}: BUILT"
}

main() {
  local versions="${*:-${ALL_VERSIONS}}"
  if [ ! -d "${TARBALL_DIR}" ]; then
    TARBALL_DIR="/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests/hb_versions/build/downloads"
  fi
  mkdir -p "${BUILD_DIR}/bin" "${BUILD_DIR}/src" "${BUILD_DIR}/logs"
  local running=0 version
  for version in ${versions}; do
    build_one "${version}" &
    running=$((running + 1))
    if [ "${running}" -ge 2 ]; then wait; running=0; fi
  done
  wait
}

main "$@"
