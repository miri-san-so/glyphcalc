#!/usr/bin/env bash
# Build hbops-<version> binaries. Usage: build_hbops.sh TARBALL_DIR [VERSION ...]   (or env TARBALL_DIR)
# Sources are extracted under SCRATCH (default ${TMPDIR:-/tmp}/hbops-src), outside the repo.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARBALLS="${1:-${TARBALL_DIR:-}}"
[ -n "${TARBALLS}" ] || { echo "usage: $0 TARBALL_DIR [VERSION...]" >&2; exit 2; }
shift 2>/dev/null
VERSIONS="${*:-2.6.4 3.4.0 8.0.0 11.0.0 14.2.1 15.2.0}"
SCRATCH="${SCRATCH:-${TMPDIR:-/tmp}/hbops-src}"
CXX="${CXX:-clang++}"
mkdir -p "${HERE}/bin"
build_one() {
  local v="$1" dir="${SCRATCH}/$1"
  rm -rf "${dir}"; mkdir -p "${dir}"
  tar -xf "${TARBALLS}/harfbuzz-${v}.tar.xz" -C "${dir}" || { echo "${v}: FAILED extract"; return 1; }
  local tree="${dir}/harfbuzz-${v}"
  python3 -I "${HERE}/patch_ops.py" "${tree}" || { echo "${v}: FAILED patch"; return 1; }
  "${CXX}" -std=c++14 -O2 -w -fno-exceptions -fno-rtti -DHB_NO_PRAGMA_GCC_DIAGNOSTIC_ERROR \
    -I"${tree}/src" "${tree}/src/harfbuzz.cc" "${HERE}/hbops.cc" -o "${HERE}/bin/hbops-${v}" > "${dir}/build.log" 2>&1 \
    || { echo "${v}: FAILED compile (see ${dir}/build.log)"; return 1; }
  echo "${v}: BUILT"
}
for v in ${VERSIONS}; do build_one "$v" & done
wait
