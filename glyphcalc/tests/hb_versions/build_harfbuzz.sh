#!/usr/bin/env bash
# Build sanitizer-instrumented HarfBuzz test drivers for the GlyphCalc version matrix.
#
# Usage: tests/hb_versions/build_harfbuzz.sh [VERSION ...]     (default: all six versions)
#
# For every version: download the release tarball from GitHub, extract it into its own empty directory,
# patch hb-sanitize.hh (patch_sanitizer.py), compile the amalgamated src/harfbuzz.cc together with
# hbshape.cc with clang++/g++ (no meson, ninja, cmake or autotools needed) and write
# build/bin/hbshape-<version>. Versions whose binary exists are skipped (idempotent).
# Environment: KEEP_SOURCES=1 keeps the extracted sources, CXX overrides the compiler, JOBS limits parallel builds.
# Everything under build/ is git-ignored. Sources and binaries are never committed.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="${HERE}/build"
BIN_DIR="${BUILD_DIR}/bin"
DOWNLOAD_DIR="${BUILD_DIR}/downloads"
SOURCE_DIR="${BUILD_DIR}/src"
LOG_DIR="${BUILD_DIR}/logs"
ALL_VERSIONS="2.6.4 3.4.0 8.0.0 11.0.0 14.2.1 15.2.0"
RELEASE_URL="https://github.com/harfbuzz/harfbuzz/releases/download"
COMPILER="${CXX:-}"
JOBS="${JOBS:-6}"

# Pick the C++ compiler: $CXX, clang++, then g++.
pick_compiler() {
  if [ -n "${COMPILER}" ]; then return 0; fi
  if command -v clang++ >/dev/null 2>&1; then COMPILER="clang++"; return 0; fi
  if command -v g++ >/dev/null 2>&1; then COMPILER="g++"; return 0; fi
  echo "no C++ compiler (clang++ or g++) found" >&2
  return 1
}

# Build one version; prints "BUILT", "SKIPPED (already built)" or "FAILED: reason" as its last line.
build_one() {
  local version="$1"
  local binary="${BIN_DIR}/hbshape-${version}"
  local tarball="${DOWNLOAD_DIR}/harfbuzz-${version}.tar.xz"
  local extract_dir="${SOURCE_DIR}/${version}"
  local log="${LOG_DIR}/build-${version}.log"
  if [ -x "${binary}" ]; then echo "SKIPPED (already built)"; return 0; fi
  : > "${log}"
  if [ ! -s "${tarball}" ]; then
    curl -fsSL --retry 3 -o "${tarball}.part" "${RELEASE_URL}/${version}/harfbuzz-${version}.tar.xz" >>"${log}" 2>&1 \
      || { rm -f "${tarball}.part"; echo "FAILED: download (see ${log})"; return 1; }
    mv "${tarball}.part" "${tarball}"
  fi
  rm -rf "${extract_dir}"; mkdir -p "${extract_dir}"
  tar -xf "${tarball}" -C "${extract_dir}" >>"${log}" 2>&1 || { echo "FAILED: extract (see ${log})"; return 1; }
  local tree="${extract_dir}/harfbuzz-${version}"
  local has_subtables=0
  if grep -q "max_subtables" "${tree}/src/hb-sanitize.hh"; then has_subtables=1; fi
  python3 -I "${HERE}/patch_sanitizer.py" "${tree}/src/hb-sanitize.hh" "${has_subtables}" >>"${log}" 2>&1 \
    || { echo "FAILED: sanitizer patch (see ${log})"; return 1; }
  # -O1 keeps the build to about a minute per version; -w hides the old-source warnings.
  "${COMPILER}" -std=c++14 -O1 -w -fno-exceptions -fno-rtti -DHB_NO_PRAGMA_GCC_DIAGNOSTIC_ERROR \
      -I"${tree}/src" "${tree}/src/harfbuzz.cc" "${HERE}/hbshape.cc" -o "${binary}.part" >>"${log}" 2>&1 \
    || { rm -f "${binary}.part"; echo "FAILED: compile (see ${log})"; return 1; }
  mv "${binary}.part" "${binary}"
  if [ "${KEEP_SOURCES:-0}" != "1" ]; then rm -rf "${extract_dir}"; fi
  echo "BUILT"
}

# Entry point: build the requested versions, a few at a time, and print one status line per version.
main() {
  local versions="${*:-${ALL_VERSIONS}}"
  pick_compiler || return 1
  mkdir -p "${BIN_DIR}" "${DOWNLOAD_DIR}" "${SOURCE_DIR}" "${LOG_DIR}"
  local started=${SECONDS}
  local version running=0
  for version in ${versions}; do
    ( build_one "${version}" > "${LOG_DIR}/status-${version}.txt" 2>&1 ) &
    running=$((running + 1))
    if [ "${running}" -ge "${JOBS}" ]; then wait; running=0; fi
  done
  wait
  local failures=0
  for version in ${versions}; do
    local status
    status="$(tail -n 1 "${LOG_DIR}/status-${version}.txt" 2>/dev/null)"
    echo "HarfBuzz ${version}: ${status:-FAILED: no status}"
    case "${status}" in FAILED*|"") failures=$((failures + 1));; esac
  done
  echo "build_harfbuzz: ${failures} failed, $((SECONDS - started)) s (${COMPILER})"
  [ "${failures}" -eq 0 ]
}

main "$@"
