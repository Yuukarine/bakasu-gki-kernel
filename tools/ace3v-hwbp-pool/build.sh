#!/usr/bin/env bash
# Userspace only; no device access, kernel build, repack or release.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"
ndk=${NDK_ROOT:?set NDK_ROOT to Android NDK 27.3.13750724}
out=${HWBP_POOL_OUT:-artifacts/hwbp-pool/android-arm64}
grep -Eq '^Pkg.Revision *= *27\.3\.13750724$' "$ndk/source.properties" || { echo 'wrong NDK revision' >&2; exit 1; }
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
src=tools/ace3v-hwbp-pool
mkdir -p "$out"
flags=(-O2 -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2)
"$bin/aarch64-linux-android30-clang" "${flags[@]}" -c "$src/hwbp_pool.c" -o "$out/hwbp_pool.o"
"$bin/llvm-ar" rcsD "$out/libhwbp_pool.a" "$out/hwbp_pool.o"
"$bin/aarch64-linux-android30-clang" "${flags[@]}" -static '-Wl,-z,relro,-z,now' \
  "$src/main.c" "$out/libhwbp_pool.a" -o "$out/ace3v-hwbp-pool"
header=$("$bin/llvm-readelf" -h "$out/ace3v-hwbp-pool")
grep -q 'Machine:.*AArch64' <<< "$header"
segments=$("$bin/llvm-readelf" -l -d "$out/ace3v-hwbp-pool")
if grep -Eq 'INTERP|NEEDED' <<< "$segments"; then echo 'non-static Android binary' >&2; exit 1; fi
sha256sum "$out/ace3v-hwbp-pool" "$out/libhwbp_pool.a" > "$out/SHA256SUMS.txt"
{
  cat "$ndk/source.properties"
  "$bin/aarch64-linux-android30-clang" --version
  echo 'API=30; libc=Bionic-static; self-thread-only; limits=BRP6/WRP4'
  echo 'PHONE_EXECUTION=NOT_RUN; no new architectural-slot or Android event-delivery claim'
  sha256sum "$src/hwbp_pool.h" "$src/hwbp_pool.c" "$src/main.c"
  cat "$out/SHA256SUMS.txt"
} > "$out/BUILD_PROVENANCE.txt"
cat "$out/SHA256SUMS.txt"
