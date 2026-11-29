#!/usr/bin/env bash
# A real QEMU run is mandatory; fixtures can only test the log validator.
set -Eeuo pipefail
image=${1:?usage: qemu_arm64_smoke.sh IMAGE INITRAMFS LOG}
initramfs=${2:?initramfs required}
log=${3:?persistent log required}
command -v qemu-system-aarch64 >/dev/null
[[ -r $image && -r $initramfs ]] || { echo 'qemu smoke: missing input' >&2; exit 1; }
status=0
timeout 180s qemu-system-aarch64 -M virt -cpu max -m 2048 -smp 2 -nographic -no-reboot \
  -kernel "$image" -initrd "$initramfs" \
  -append 'console=ttyAMA0 rdinit=/init panic=-1' >"$log" 2>&1 || status=$?
# A timeout is not a successful shutdown. Never accept a lone Linux banner.
(( status == 0 )) || { cat "$log"; echo "qemu smoke: FAIL exit=$status" >&2; exit 1; }
python3 "$(dirname -- "${BASH_SOURCE[0]}")/verify_qemu_log.py" "$log"
