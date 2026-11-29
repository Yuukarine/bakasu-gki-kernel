# Six-branch upstream discovery (2026-11-29)

Official Google common, manifest and superproject refs were queried directly.
Contrary to an initial possibility, **android17-6.18 exists**; it is not labeled
absent or frozen without evidence. `android16-6.12` also exists.

| Branch | Exact common SHA | Android Clang / LLD | pahole |
|---|---|---|---|
| android16-6.12 | 5a9b268fa91d4a7dd6501b35be8cd969e4cff1fd | r536225 / 19.0.1 | bundled v1.25, executed on host |
| android17-6.18 | 531718cea1e32dd7cc6c91731f0f6a07c8aae153 | r596125 / 22.0.2 | not qualified: legacy linux-x86/bin/pahole path absent |

Source pins derive from Google superproject commits
`a09a83c34b09fc9555cd47b18be605bba624f402` and
`1009aa2ce2068555e7992967998f3493686b869e`, respectively.
6.18 constants moved to `bazel/constants.scl`; legacy build.config.common exits 1.
SUSFS API branch inventory includes gki-android16-6.12 at
`936738f95f99304812a1a6056ee89a30edefb247`, but no gki-android17-6.18.
No invented SHA, pahole version, or cross-KMI SUSFS fallback is used.

**Important baseline finding:** Google STG ABI references contain explicit
`elf_symbol { ... crc: ... }` records, unlike symbol-name lists.
`enroll_google_abi.py` extracts those real CRCs, verifies the pinned input hash
and exact Google commit URL, rejects duplicates/missing CRCs, and records
provenance. A generated candidate symvers is never a baseline.
The pristine configuration enrollment workflow generates gki_defconfig from
unpatched exact Google source/toolchain; its output must be downloaded, inspected
and hash-enrolled before a candidate can pass readiness.

Readiness, stock CRC, config/KMI, actual QEMU and AK3 gates remain fail-closed.
All six AOSP branches are selectable; 6.18 is explicitly blocked, not build-ready.
Stable policy is now restricted to the owner-accepted, unchanged Ace3V test-05 ZIP,
even if an AOSP caller supplies runtime JSON. Runtime provenance is owner-provided,
not a newly performed device test.

Raw HTTP provenance, failures/retries and source patch checks are retained locally
under artifacts/multi-gki-rollout. HTTP429 partial fetch failures are not treated
as patch incompatibility; alternate sources/retries must resolve them first.
