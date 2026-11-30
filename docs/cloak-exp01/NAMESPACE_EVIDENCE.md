# Namespace isolation — verification evidence

Starting revision: `9a4b11541232fbf42fba7ac002be46e094900902`.
No new kernel, release or target-device runtime proof is implied.

| Gate | Observed result |
|---|---|
| Rust fmt/clippy/test --locked/build --release | PASS; 13 Rust tests |
| Shell suites | PASS; all 13 tests/*.sh |
| Python suites within shell gates | PASS; 39+12+2+6+10 = 69 |
| ShellCheck / actionlint / YAML / syntax / diff | PASS |
| Namespace smoke | Real Linux unshare PASS (PID1/net/mnt, no host socket, caps0/NNP1/RSS accounting) |
| CIL compiler | Fixture compile PASS; sys_admin payload mutation rejected by neverallow |
| C helper | -Werror host + AArch64 GNU/Linux compile; FD close runtime PASS on host; NOT Android/bionic qualification |
| Golden ZIP | SHA256 77c823cffaec54f47da3a18240ac2c7a2fc2376660122d204bf53679da62f0ef |
| Golden Image | ARM64 4K; exact 6.1.118-android14-11-o-gac2e718ebee6; original Clang/LLD17.0.2+pahole1.23 config |
| Stock/WLAN/cellular ABI | 15615/3081/2642 (46 cellular modules), missing0/CRC0; Image exports recovered and matched |
| Protected export replay | baseline_protected enforced; remaining330/rfkill15/TIPC4; output SHA256 31c41806251ccae62463fe63bb06307f47f27e83b068e4339b4937f8becd752b |
| SELinux manual5/5 | Existing source fixtures + historical golden build evidence; no new phone runtime |
| Preservation | 67 selected hashes, local/remote main/tag/feature refs match initial snapshot |
| Actual golden-config deployment preflight | EXPECTED BLOCKED: missing CONFIG_PID_NS; no kernel mutation |
| Android policy/UID/binaries/runtime/AVC delivery | UNVERIFIED; product integration required |

Raw command logs (ignored, local):
`/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/namespace-isolation/`.
`local-gates.sh` is the executed CI-equivalent command set; `local-gates.log`,
`golden-recheck.log`, `config-gate.json`, `protected-replay.log`, `preserved.json`
record exact observations. Earlier `golden-offline.log` preserves exit1 at an
obsolete historical INDEX hash; the copied replay substitutes the current
preservation ledger, not a kernel/ABI/config gate.

Existing four-role artifact set (absolute paths, reopened):
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/MODIFIED_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/DIFF_FILE`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/VERIFICATION.txt`
- `/home/yuukari_ne/My-Project/custom-phone/kernel-build/artifacts/lane1-transaction/ROLLBACK.sh`

Changed verifier entry points: `--check-config`, `--inside`, `--host`.
Same command/input: `sh ROLE --check-config artifacts/namespace-isolation/Image.config`.
BASELINE exit0: legacy audit scan ignores that argument; MODIFIED exit1:
`ISOLATION_VERIFY_FAIL: CONFIG_PID_NS=y required`; ROLLBACK exit0: restored audit
scan. Full literal stdout/stderr/statuses and hashes are in VERIFICATION.txt;
process snapshots naturally vary. Restored script bytes equal baseline, and the
patch reconstructs the modified script. Prior roles are archived, not discarded.

## Implemented file SHA256

- `profiles/isolation/ace3v-namespace.json`: `627734c6c2de81c10fb0ffde8cc9d2b7614585882395721361b05232fabf0e8b`
- `scripts/launch-ace3v-isolated.sh`: `1090db0e121089d268e3c426807489c9e9bf2464098a8ed142d9b8e27905e250`
- `scripts/verify-ace3v-cloak-runtime.sh`: `4cf29253197dd82395fba0a437a74e27249c900d14824c3a16fb62ed0a6eee4c`
- `scripts/verify_namespace_isolation.py`: `bd6e5a488d695a3ff08b7ff85e137c256a421823a2f1338d49c767b194ee3e57`
- `policy/ace3v-namespace/ace3v_diag.cil`: `f4be8cb8a9e1153bfa923132d7ef501804889f7be765f7923c12a30a5df7daba`
- `policy/ace3v-namespace/file_contexts`: `4d813dc12828f8a513ff4956fb83f4c5c5e916f6d2ee7f62f75227e705643cd9`
- `policy/ace3v-namespace/ace3v_diag.rc`: `1f9b55400654413cb8630cd9914d3050eca8de094f6512ccf44cf4d8f096b2e8`
- `tools/ace3v-isolation/close_fds.c`: `8554385f81bed0a07e2c8b76da75c35b6b48305b5de9752f27e6a9e401abc722`
- `tools/ace3v-isolation/Makefile`: `72b249455692e6282cc84e792deac0981b54fe74c2cd020e63aea246e2bb89fe`
- `tests/test_namespace_isolation.py`: `bd3fe0ca220e8245215aefeed38a4f057bc430c7219cad9dc709a9e6a25263b7`
- `tests/test_namespace_isolation.sh`: `d647eb44f0c8709829c6875236ce6a58e94c42e24d9b0141eeb598a056c7c1cb`
- `tests/fixtures/namespace-platform.cil`: `1cfeecfdaa6515e3e3c2af5cd586056bf00dddd8185f29fa7eeb797be5bda512`
- `tests/fixtures/namespace_smoke.py`: `99da2f5166cb26ca3b804d097143d37422a0f46d6dd9e4dd691142387e0af38d`
- `.github/workflows/ci-validate.yml`: `c3f9b0d0bb37654e23eba25fd8f4ad5161fcb79501367c12b71934626eb70cf2`

## CI retry evidence

Run [46349036038](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46349036038)
on e62e681 reached the real namespace smoke and failed with EACCES: capless UID0
could not traverse the runner-owned workspace. Test now drops sudo to checkout
UID/GID with no supplementary groups and asserts UID; still requires all namespace,
capability and RSS checks. No workspace permission broadening or smoke skip.
Local full gates re-run PASS after correction; CI retry pending.

## Successful validation

[Run 46349243251](https://github.com/Yuukarine/bakasu-gki-kernel/actions/runs/46349243251) **PASS**, commit `9cfbbe6714298eca83de5db307a9586a08351c23`.
All steps, including actual sudo namespace smoke and CIL negative controls, passed.
Raw workflow log and JSON are under the same local evidence directory.
This certifies host/CI checks, not Android deployment or runtime audit delivery.
