# ACE3V_SCOPE — step 1, internal registry only

This is a built-in source overlay for the pinned OnePlus Ace3V kernel, **not a
visibility/concealment subsystem**. No procfs/socket/smaps filters, secret UAPI,
prctl hook, audit suppression, userspace control device, or exported symbols.
No registration occurs automatically: the registry starts and remains empty
until a future reviewed built-in caller explicitly registers its own task.
There is no hardware-runtime claim for this candidate and no release promotion.

## Source and profile

`security/ace3v_scope/{Kconfig,Makefile,ace3v_scope.h,ace3v_scope.c}` is copied only
to the experimental kernel source by `scripts/integrate_ace3v_scope.py`.
`CONFIG_ACE3V_SCOPE` is a bool default n, with no select/imply. The separate
`profiles/oplus/ace3v-6.1.118-scope-exp.yaml` inherits the immutable cloak-exp01
build inputs and actual config SHA256 from run46350342509. Candidate .config
must match that config byte-for-byte after removing the new symbol line;
comparison to test05 separately permits only PID_NS=n->y plus ACE3V_SCOPE=n->y.
Original profiles, kernel artifacts, installers and ABI CRC tables are untouched.

The inherited config already has UTS_NS=y and BPF_EVENTS=y. These values are not
newly enabled or disabled. CGROUP_PIDS and IPC_NS remain disabled; USER_NS remains
disabled. No core struct definitions or existing exported signatures are edited.

## Internal API and lifetime

- `ace3v_scope_register_current(u16 local_port)` may sleep, registers only the
  calling task with its actual UID/mm; 0 means no port. One record/task;
  EEXIST/ENOMEM/ENOSPC/EINVAL are explicit. Ceiling1024 active sessions.
- `ace3v_scope_registered_current()` is an RCU-protected internal membership
  query, never a filter or an authorization decision.
- `ace3v_scope_unregister_current()` is idempotent, as is lifecycle cleanup.
- Four RCU hash indexes reference the same registry-owned record: task identity
  (PID index), actual kuid, optional local port and mm identity. Task/PID/mm refs
  prevent dangling object reuse; numeric PIDs alone are never identity keys.
- `release_task` cleanup runs at `repeat:` before unhashing the task. Exec cleanup
  runs after successful `exec_mmap` / `bprm->mm=NULL` in `begin_new_exec`. A stable
  task reference handles exec by a non-leader even when de_thread changes PID.
- Single irqsave spinlock serializes mutation of all four indexes and count;
  no allocation or final reference drops occur while holding that lock.
- Cleanup unlinks indexes and schedules call_rcu. After the grace period a work
  item performs mmdrop/put_pid/put_task_struct/kfree in process context. mmgrab
  pins metadata only, not mm_users or old address mappings. This is built-in
  bool-only code, with no unloadable-module callback lifetime.

Compilation and ABI checks do not prove runtime race freedom. This first step
has no external registration path and no on-device lifecycle stress test. Any
future caller needs separate concurrency/lockdep/KASAN/runtime qualification.

## Build/gate route (feature branch only, not a release)

`build-oneplus.yml` with `scope_registry=true` dispatches the existing pinned
experimental OnePlus build (the golden job is skipped); it cannot combine scope with exp02. Source overlay,
olddefconfig/exact delta, scoped -Werror object provenance, exact Image UTS,
15615 stock CRCs, WLAN3081/16 modules, cellular2642/46 modules, protected330,
SELinux manual5/5 and guarded AK3 validation remain mandatory and ordered before
artifact acceptance. A failed gate is a failed build, never an inherited PASS.
The package name is `ace3v-ak3-scope-exp01`, not `cloak-exp01`.
