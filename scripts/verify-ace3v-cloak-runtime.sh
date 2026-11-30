#!/system/bin/sh
# Read-only observations. Not a policy loader, audit test injector or smaps editor.
set -eu
fail() { echo "ISOLATION_VERIFY_FAIL: $*" >&2; exit 1; }
case ${1:-} in
  --check-config)
    [ "$#" = 2 ] || fail 'usage: --check-config FILE'
    for flag in NAMESPACES PID_NS NET_NS UTS_NS CGROUPS PROC_FS SYSFS AUDIT SECURITY_SELINUX; do
      [ "$(grep -Ec "^CONFIG_$flag=|^# CONFIG_$flag is not set$" "$2")" = 1 ] || fail "duplicate/missing CONFIG_$flag"
      grep -qx "CONFIG_$flag=y" "$2" || fail "CONFIG_$flag=y required"
    done
    echo 'ISOLATION_CONFIG_PASS'; exit 0 ;;
  --inside) [ "$#" = 1 ] || fail 'unexpected arguments' ;;
  --host) [ "$#" = 2 ] || fail 'usage: --host HOST_PID' ;;
  *) fail 'usage: --check-config FILE | --inside | --host HOST_PID' ;;
esac
PATH=/system_ext/bin/ace3v-ns:/system/bin
export PATH
BB=/system_ext/bin/ace3v-ns/busybox
case $(uname -r) in 6.1.118-android14-11-o-?*) :;; *) fail 'release mismatch';; esac
[ "$(cat /sys/fs/selinux/enforce)" = 1 ] || fail 'SELinux enforcing required'
if [ "$1" = --inside ]; then
  [ "$(id -u)" = 59999 ] || fail 'reserved UID not applied'
  [ "$(id -g)" = 59999 ] || fail 'reserved GID not applied'
  [ "$(cat /proc/self/attr/current)" = u:r:ace3v_diag:s0 ] || fail 'payload domain not applied'
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  "$BB" awk '
    /^Cap(Inh|Prm|Eff|Bnd|Amb):/ {n++; if ($2 !~ /^0+$/) bad=1}
    /^NoNewPrivs:/ {if ($2==1) nnp=1}
    END {exit !(n==5 && nnp && !bad)}' /proc/self/status || fail 'capability/no_new_privs mismatch'
  # AWK reads its own task via /proc/self, never a stale second-PID snapshot.
  # Preserve all actual dirty/anonymous values. Only verify per-VMA RSS sums.
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  "$BB" awk '
    /^[0-9a-f]+-/ {if (seen && rss!=parts) bad=1; seen=1; rss=parts=0}
    /^Rss:/ {rss=$2; count++}
    /^(Shared_Clean|Shared_Dirty|Private_Clean|Private_Dirty):/ {parts+=$2}
    END {exit !(count>0 && !bad && rss==parts)}' /proc/self/smaps || fail 'smaps RSS accounting mismatch/unreadable'
  [ "$(readlink /proc/self/ns/pid)" = "$(readlink /proc/1/ns/pid)" ] || fail 'proc mount is not namespace-local'
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  "$BB" awk -F: 'NR>2 {gsub(/ /,"",$1); if ($1!="lo") bad=1; n++} END {exit !(n==1 && !bad)}' /proc/net/dev || fail 'unexpected network interface'
  echo 'ISOLATION_SELF_PASS (identity, domain, capabilities, smaps RSS, local proc, loopback-only)'
else
  case $2 in ''|*[!0-9]*|0|1) fail 'invalid host PID' ;; esac
  p=/proc/$2
  [ "$(id -u)" = 0 ] || fail 'host root observer required'
  [ "$(cat "$p/attr/current")" = u:r:ace3v_diag:s0 ] || fail 'not an isolated payload'
  before=$(cat "$p/stat") || fail 'task disappeared'
  before=${before##*) }
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  start=$(printf '%s\n' "$before" | "$BB" awk '{print $20}')
  for ns in pid net mnt; do
    host=$(readlink "/proc/self/ns/$ns")
    target=$(readlink "$p/ns/$ns") || fail "cannot read $ns namespace"
    [ "$host" != "$target" ] || fail "$ns namespace shared with host"
    printf 'namespace=%s host=%s payload=%s\n' "$ns" "$host" "$target"
  done
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  "$BB" awk '/^NSpid:/ {found=1; if (!(NF==3 && $2>1 && $3>0)) bad=1} END {exit !(found && !bad)}' "$p/status" || fail 'PID namespace depth mismatch'
  cat "$p/smaps_rollup" || fail 'smaps unavailable'
  after=$(cat "$p/stat") || fail 'task disappeared'
  after=${after##*) }
  # shellcheck disable=SC2016 # Single quotes preserve AWK field expressions.
  end=$(printf '%s\n' "$after" | "$BB" awk '{print $20}')
  [ "$start" = "$end" ] || fail 'PID reused during snapshot'
  echo 'ISOLATION_HOST_PASS (namespace IDs differ, PID starttime stable)'
  echo '-- host network/module observations (no claim of functional 4G/VoLTE) --'
  for n in /sys/class/net/rmnet_data*/operstate; do
    [ -r "$n" ] || continue
    printf '%s=' "$n"; cat "$n"
  done
  grep '^tipc ' /proc/modules || echo 'TIPC_NOT_LOADED_OR_BUILTIN: requires module/ABI gate, not an inferred failure'
  echo 'AUDIT_RUNTIME_DELIVERY=UNVERIFIED (inspect host AVC events; no log suppression or policy changes)'
fi
