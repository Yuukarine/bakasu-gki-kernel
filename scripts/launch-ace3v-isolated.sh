#!/system/bin/sh
# Transparent containment. No kernel hooks, policy loading or hiding.
set -eu
TOOLS=/system_ext/bin/ace3v-ns
RELEASE_PREFIX=6.1.118-android14-11-o-
fail() { echo "ISOLATION_FAIL: $*" >&2; exit 1; }
check_release() {
  case $1 in "$RELEASE_PREFIX"?*) :;; *) fail 'kernel release mismatch';; esac
}
check_config() {
  for flag in NAMESPACES PID_NS NET_NS UTS_NS CGROUPS PROC_FS SYSFS AUDIT SECURITY_SELINUX; do
    [ "$(grep -Ec "^CONFIG_$flag=|^# CONFIG_$flag is not set$" "$1")" = 1 ] || fail "duplicate/missing CONFIG_$flag"
    grep -qx "CONFIG_$flag=y" "$1" || fail "CONFIG_$flag=y required"
  done
  echo 'ISOLATION_CONFIG_PASS'
}

case ${1:-} in
  --check-config)
    [ "$#" = 2 ] || [ "$#" = 3 ] || fail 'usage: --check-config FILE [RELEASE]'
    [ "$#" != 3 ] || check_release "$3"
    check_config "$2"
    exit 0 ;;
  --run) shift ;;
  --snapshot|--self-probe)
    [ -x "$TOOLS/ace3v-isolate" ] || fail 'missing product-enrolled Android launcher'
    exec "$TOOLS/ace3v-isolate" "$@" ;;
  *) fail 'usage: --check-config FILE | --run /absolute/payload [args...]' ;;
esac
# Native Android implementation owns privileged setup, namespace supervision,
# standard SELinux exec transition, bounded tmpfs, memfd seals and FD allowlisting.
[ "$#" -gt 0 ] || fail 'payload required'
[ -x "$TOOLS/ace3v-isolate" ] || fail 'missing product-enrolled Android launcher'
exec "$TOOLS/ace3v-isolate" -- "$@"
