#!/usr/bin/env bash
# Userspace only. Does not rebuild/repack a kernel or touch a connected device.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"
ndk=${NDK_ROOT:?set NDK_ROOT to Android NDK 27.3.13750724}
out=${RUNTIME_STACK_OUT:-artifacts/runtime-stack/android-arm64}
grep -Eq '^Pkg.Revision *= *27\.3\.13750724$' "$ndk/source.properties" || { echo 'wrong NDK revision' >&2; exit 1; }
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
mkdir -p "$out"
for source in snapshot stream; do
  if [[ "$source" == snapshot ]]; then name=ace3v-diagnostic-snapshot; else name=ace3v-framed-stream; fi
  "$bin/aarch64-linux-android30-clang" -static -O2 -std=c11 -Wall -Wextra -Werror \
    -fstack-protector-strong -D_FORTIFY_SOURCE=2 -Wl,-z,relro,-z,now \
    "tools/ace3v-runtime-stack/$source.c" -o "$out/$name"
  header=$("$bin/llvm-readelf" -h "$out/$name")
  grep -q 'Machine:.*AArch64' <<< "$header"
  segments=$("$bin/llvm-readelf" -l -d "$out/$name")
  if grep -Eq 'INTERP|NEEDED' <<< "$segments"; then echo 'non-static Android binary' >&2; exit 1; fi
done
sha256sum "$out/ace3v-diagnostic-snapshot" "$out/ace3v-framed-stream" > "$out/SHA256SUMS.txt"
{
  cat "$ndk/source.properties"
  "$bin/aarch64-linux-android30-clang" --version
  echo 'API=30; libc=Bionic-static; PHONE_RUNTIME=UNVERIFIED; no kernel build'
  sha256sum tools/ace3v-runtime-stack/snapshot.c tools/ace3v-runtime-stack/stream.c
  cat "$out/SHA256SUMS.txt"
} > "$out/BUILD_PROVENANCE.txt"
cat "$out/SHA256SUMS.txt"
