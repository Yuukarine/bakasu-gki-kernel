#!/usr/bin/env bash
# Reproducible static Bionic binaries; no GNU/glibc cross-build is accepted.
set -Eeuo pipefail
on_error() { local result=$?; printf 'ANDROID_TOOLS_FAIL line=%s exit=%s\n' "$1" "$result" >&2; exit "$result"; }
trap 'on_error "$LINENO"' ERR
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
ndk=${NDK_ROOT:?set NDK_ROOT to Android NDK 27.3.13750724}
out=${ANDROID_TOOLS_OUT:-artifacts/namespace-tools/android-arm64}
grep -Eq '^Pkg.Revision *= *27\.3\.13750724$' "$ndk/source.properties" || { echo 'wrong NDK revision' >&2; exit 1; }
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
mkdir -p "$out"
flags=(-static -O2 -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2 '-Wl,-z,relro,-z,now' '-Wl,--build-id=sha1')
"$bin/aarch64-linux-android30-clang" "${flags[@]}" tools/ace3v-isolation/isolate.c -lz -o "$out/ace3v-isolate"
"$bin/aarch64-linux-android30-clang" "${flags[@]}" tools/ace3v-env-probe/probe.c -lz -o "$out/ace3v-env-probe"
for file in "$out/ace3v-isolate" "$out/ace3v-env-probe"; do
  header=$("$bin/llvm-readelf" -h "$file")
  grep -q 'Machine:.*AArch64' <<< "$header"
  segments=$("$bin/llvm-readelf" -l -d "$file")
  if grep -Eq 'INTERP|NEEDED' <<< "$segments"; then echo "non-static Android binary: $file" >&2; exit 1; fi
  file "$file"
done
sha256sum "$out/ace3v-isolate" "$out/ace3v-env-probe" > "$out/SHA256SUMS.txt"
{
  cat "$ndk/source.properties"
  "$bin/aarch64-linux-android30-clang" --version
  printf 'API=30; target=aarch64-linux-android; libc=Bionic-static; runtime=NOT_EXECUTED_ON_PHONE\n'
  sha256sum tools/ace3v-isolation/isolate.c tools/ace3v-env-probe/probe.c
  cat "$out/SHA256SUMS.txt"
} > "$out/BUILD_PROVENANCE.txt"
cat "$out/SHA256SUMS.txt"
