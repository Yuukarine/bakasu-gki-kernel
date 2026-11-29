# v1.0.0-ace3v-6.1.118 — stable

Only OnePlus Ace 3V **PJF110**, ColorOS 16, `6.1.118-android14-11-o`.
Do not use this release on another device, KMI, or sublevel.

The owner confirmed working **4G, voice calls and Wi-Fi** on test-05.
This is user-provided runtime acceptance, not a new automated device test.

- Built source: `f26f3f41e252406cd450d091fb559b1206d78645`.
- Build run: https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46146512176
- ZIP: `ace3v-ak3-test-05.zip`
- SHA256: `77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef`
- Release: `6.1.118-android14-11-o-gac2e718ebee6`.
- Stock: 15,615 symbols; WLAN: 3,081 imports; cellular: 2,642 imports / 46 modules.
  All recorded ABI checks: zero missing providers/symbols and zero CRC drift.
- Android Clang 17 r487747c, pahole 1.23, CONFIG_KPROBES=y.
- SELinux manual 5/5, rfkill 15 and TIPC 4 allowlisted removals; 330 protected exports retained.
- Host-only protected-baseline gate added; kernel C, Kconfig and AnyKernel scripts unchanged.

AOSP profiles are not covered by this runtime acceptance or stable designation.
