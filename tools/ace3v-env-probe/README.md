# Ace3V self-only environment probe (NDK/Bionic)

From repository root:

```sh
NDK_ROOT=/absolute/android-ndk-r27d bash scripts/build_ace3v_android_tools.sh
```

Pinned NDK27.3.13750724, API30, AArch64, static Bionic, `-Werror`.
`artifacts/namespace-tools/android-arm64/{ace3v-isolate,ace3v-env-probe}`
and SHA256SUMS/BUILD_PROVENANCE are generated, not committed binaries.
No glibc/interpreter dependency. `make -C tools/ace3v-isolation android`
invokes the same build with NDK_ROOT exported.

On the owner's phone, after manually copying via a chosen method (no automated
flash/device access here), one read-only/self-target invocation is:

```sh
/absolute/ace3v-env-probe > /absolute/ace3v-env-proof.json
# Optional: pin only its own calling thread to an online allowed CPU.
/absolute/ace3v-env-probe --cpu 0 > /absolute/ace3v-env-proof-cpu0.json
```

Run under the enrolled self-probe domain for product-policy evidence. A separate
root-shell run measures that shell's permissions, NOT self-probe domain approval.
All perf addresses and pid/cpu arguments are fixed to its own function/variable,
pid=0/cpu=-1. Up to64 concurrently open, pinned, user-only events, then all closed.
ENOSPC is reported explicitly; EPERM/EACCES/other denial is not zero hardware slots.
These are **admission reservations**, not physical BRP/WRP architectural counts,
nor event-delivery/performance proof. Without affinity pinning the thread can
migrate; CPU-before/after and affinity are included. Counts vary with competition,
perf policy, CPU, and context. User-specified CPU affinity is restored on exit.
No target PID/address arguments, cross-process memory, traffic capture, or kernel
sysctl writes. Perf event admission and sealed-memfd tests allocate temporary
self-owned resources; there are no persistent settings changes.

JSON includes config availability, perf policy, raw proc mount/hidepid metadata,
cgroup membership/controllers/root freezer visibility (root path may not be own
cgroup), memfd seals and negative-write control. Read errors remain numeric errno
and UNKNOWN/null; audit delivery is explicitly UNVERIFIED. Send the JSON back as
phone evidence; a desktop execution cannot settle PJF110 measurements.
