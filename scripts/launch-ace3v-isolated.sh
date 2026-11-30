#!/system/bin/sh
# Transparent containment. No kernel hooks, policy loading, setns of host, or hiding.
set -eu
TOOLS=/system_ext/bin/ace3v-ns
RELEASE_PREFIX=6.1.118-android14-11-o-
UID_NUMBER=59999
CONTEXT=u:r:ace3v_diag:s0

fail() { echo "ISOLATION_FAIL: $*" >&2; exit 1; }
check_release() {
  case $1 in "$RELEASE_PREFIX"?*) :;; *) fail 'kernel release mismatch';; esac
}
check_config() {
  for flag in NAMESPACES PID_NS NET_NS PROC_FS SYSFS AUDIT SECURITY_SELINUX; do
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
  *) fail 'usage: --check-config FILE | --run /absolute/payload [args...]' ;;
esac
PATH=/system_ext/bin/ace3v-ns:/system/bin
export PATH
[ "$#" -gt 0 ] || fail 'absolute payload path required'
[ "${1#/}" != "$1" ] || fail 'absolute payload path required'
[ "$(id -u)" = 0 ] || fail 'root launcher required'
check_release "$(uname -r)"
[ "$(cat /sys/fs/selinux/enforce)" = 1 ] || fail 'SELinux enforcing required'
[ "$(cat /proc/self/attr/current)" = u:r:ace3v_diag_launcher:s0 ] || fail 'enrolled launcher domain required'
for tool in unshare setpriv runcon tini mount busybox close-fds; do
  [ -x "$TOOLS/$tool" ] || fail "missing product-enrolled tool: $tool"
done
# Validate the actual embedded config without writing a temporary file on Android.
config=$($TOOLS/busybox zcat /proc/config.gz) || fail 'IKCONFIG unavailable'
for flag in NAMESPACES PID_NS NET_NS PROC_FS SYSFS AUDIT SECURITY_SELINUX; do
  [ "$(printf '%s\n' "$config" | grep -Ec "^CONFIG_$flag=|^# CONFIG_$flag is not set$")" = 1 ] || fail "duplicate/missing CONFIG_$flag"
  printf '%s\n' "$config" | grep -qx "CONFIG_$flag=y" || fail "CONFIG_$flag=y required"
done
unset config
# Reserve this identity in the product, never reuse an app UID. Reject active use.
for entry in /proc/[0-9]*/status; do
  [ -r "$entry" ] || continue
  # shellcheck disable=SC2016 # AWK expands its own fields, not shell variables.
  if "$TOOLS/busybox" awk -v wanted="$UID_NUMBER" '$1=="Uid:" && $2==wanted {found=1} END {exit !found}' "$entry"; then
    fail 'reserved payload UID already in use'
  fi
done
host_pid=$(readlink /proc/self/ns/pid)
host_net=$(readlink /proc/self/ns/net)
host_mnt=$(readlink /proc/self/ns/mnt)
printf 'ISOLATION_START parent_pid=%s parent_net=%s parent_mnt=%s\n' "$host_pid" "$host_net" "$host_mnt"
# Parent supervises namespace PID1; killing it kills tini, then all namespace tasks.
# FD 0 is /dev/null; FD 1/2 are the explicit log channel. close-fds closes all others.
# No host-network FD, writable stdin, or directory FD crosses into the sandbox.
# shellcheck disable=SC2016 # Positional variables expand only inside the child shell.
exec "$TOOLS/close-fds" "$TOOLS/unshare" --mount --net --pid --fork --kill-child=SIGKILL \
  --propagation private --mount-proc=/proc -- "$TOOLS/busybox" sh -eu -c '
    tools=$1; uid_number=$2; context=$3; shift 3
    "$tools/mount" -t sysfs -o ro,nosuid,nodev,noexec sysfs /sys
    cd /
    # Standard SELinux exec transition, authorized by the compiled product policy.
    # It must fail rather than run in the launcher domain if transition is denied.
    exec "$tools/setpriv" --reuid="$uid_number" --regid="$uid_number" --clear-groups \
      --bounding-set=-all --inh-caps=-all --ambient-caps=-all --no-new-privs --reset-env \
      "$tools/runcon" "$context" "$tools/tini" -g -- "$@"
  ' sh "$TOOLS" "$UID_NUMBER" "$CONTEXT" "$@" </dev/null
