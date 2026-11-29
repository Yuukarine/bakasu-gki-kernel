#!/bin/sh
set -eu
# Read-only diagnostic; it never adds, removes, hides, or rewrites kernel state.
PATH=/system/bin:/system/xbin:/vendor/bin:/usr/bin:/bin
printf '%s\n' 'ACE3V_CLOAK_AUDIT read-only'
printf 'release='; uname -r 2>/dev/null || true
printf 'page_size='; getconf PAGE_SIZE 2>/dev/null || true
printf '%s\n' '-- processes --'
ps -A 2>/dev/null | sed -n '1,80p' || true
printf '%s\n' '-- proc/net --'
for f in /proc/net/tcp /proc/net/tcp6 /proc/net/udp /proc/net/udp6 /proc/net/packet; do
  if [ -r "$f" ]; then printf '%s\n' "[$f]"; sed -n '1,12p' "$f"; fi
done
printf '%s\n' '-- rmnet/tipc --'
for n in /sys/class/net/rmnet_data*; do [ -e "$n/operstate" ] && printf '%s ' "${n##*/}" && cat "$n/operstate"; done 2>/dev/null || true
printf 'tipc='; grep -E '(^|[[:space:]])tipc([[:space:]]|$)' /proc/modules 2>/dev/null || true
printf '%s\n' '-- smaps summary --'
for p in /proc/[0-9]*; do
  [ -r "$p/smaps" ] || continue
  awk -v pid="${p##*/}" '/^\[uprobes\]/{u++} /^Private_Dirty:/{d+=$2} END{if(u||d) printf "pid=%s uprobes=%d private_dirty_kb=%d\\n",pid,u,d}' "$p/smaps" 2>/dev/null || true
done
