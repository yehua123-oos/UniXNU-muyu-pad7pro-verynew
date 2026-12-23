# UniXNU-muyu-pad7pro-verynew

Device repository for running [UniXNU](https://github.com/UniXNU/UniXNU) on the
**Xiaomi Pad 7 Pro** (codename `muyu`, Qualcomm SM8635 "cliffs", Adreno 735)
with **iPadOS 27.0.1 (24A446)**.

Published to satisfy [unixnu.com](https://unixnu.com) device-repository
requirements: public `main` branch, `unixnu` topic, format 2 `board.toml`,
complete `porting.toml` (15 structured areas), reusable `Device documentation`
CI check, and sanitized content (no personal usernames, absolute host paths,
device serials, credentials, or session logs).

| Line | Where | State |
| --- | --- | --- |
| iPadOS **27.0.1** (24A446) | `board.toml` (format 2, `schema_version = 2`) | **main line** — reaches SpringBoard; GPU Metal desktop, native PAC diagnostics, WiFi and Iris video paths verified |
| iPadOS **17.7.11** (21H461) | tag `line-ipados-17` (format 1 board) | archived fallback — boots to the desktop, CPU-composed ~1.4 fps |

**Start with [`docs/HANDOFF-2026-12-23.md`](docs/HANDOFF-2026-12-23.md)** for the
current technical state, [`BUILD.md`](BUILD.md) for the reproducible build/boot
procedure, and [`porting.toml`](porting.toml) for per-area evidence.
`STATUS.md` and the 2026-11 handoffs are historical baselines; do not treat
their "blocked on dyld's slide" or "GPU paused" wording as current.

Derived from [UniXNU-braveark](https://github.com/tattwamashi/UniXNU-braveark)
(same SM8635 SoC). Identifiers inherited from that shared work keep their
`braveark` names (`drivers/BravearkPreflight`, `package/BravearkLastLog.c`, the
`-bravearktextconsole` boot argument, the `BRAVEARK:` log prefix); device-specific
names use `muyu` (`kits/muyu`, `muyu-*` boot arguments). `board.toml` is the
authority for the device identity.

## Current status (2026-12-23)

| Stage | State |
| --- | --- |
| UEFI (`fastboot boot`) / UniXNU menu / payload ramdisk | works; experiments use RAM boot only |
| DarwinBoot / XNU 27 line | reaches SpringBoard; native PAC restored with `MUYU PACFAIL` / `MUYU PACSTACK` diagnostics |
| Memory window | **6 GiB** (`owned_memory_size = 0x180000000`) settled; 7/8 GiB fail to reach the kernel |
| Display / GPU | Uke GPU/display stack + Adreno 735 GMU HFI startup; `display-rotation` omitted from ADT (user-confirmed orientation) |
| Input | Novatek touch + physical buttons as native IOServices |
| Storage / root | UFS root with `native-ufs-allow-unverified=1`; iPadOS root on `userdata` |
| WiFi | `Ath12kWifi` bring-up (`docs/WIFI-PORT.md`): `wifi-webkit-8` 300 s success, 600 s PAC-blocked |
| Video | `QcomIris` + VideoToolbox paravirtualization device-verified (p149/p150): 5 VT sessions, 21 firmware frames, `out == in`, `drop 0` |
| Current blocker | Playback stalls after one frame because there is **no audio output device**: `AudioQueue` fails with `-66681` and `Invalidating all (0) audio devices` repeats 300k+ times; audio HAL bring-up is local WIP and not in this snapshot |
| Diagnostics | SHLOG in the **tail 32 MiB of `unixnu`** (`sheng-log=1`, `msgbuf=4194304`), plus userland syslog via macOS `usbmuxd` → `lockdownd` → `com.apple.syslog_relay` |
| Thermal / DVFS | not implemented; long experiments require wall power and temperature monitoring |

The 15 structured areas in `porting.toml` carry status, inputs, procedure,
findings, limits, next actions and evidence. The flashed state of the device and
the per-round record are tracked outside this repository.

## Build and boot

See [`BUILD.md`](BUILD.md) for the full procedure: macOS + Xcode + Homebrew LLVM,
`./unixnu fetch` against `unixnu.lock`, `defconfig muyu-gpu_defconfig`, kernel
→ payload → `patch-vendor-boot.py`, `fastboot boot`, and SHLOG retrieval.

Quick orientation:

- `patches/xnu-27/` is the 27-line device layer with its exact `series` (55
  patches); the four-layer `patch_series` also consumes arch/soc/os layers.
  `patches/xnu/` belongs to the archived 17-line tag only.
- `proprietary-files.txt` and `board.toml` pin the device firmware (GPU, touch,
  Iris VPU). None of those binaries are committed.
- `scripts/audit-27-config.py` and `porting-record.py check --device .` are the
  local gates; `.github/workflows/ci.yml` and
  `.github/workflows/porting-record.yml` run the same checks in CI.

## p134 build reference

Mainline `main` is 29 commits newer than the exact source used to build
package134. That revision is
`8c174fba22ac176777201b8422ae64e2e9f97cc8`
(`xnu: restore Uke SystemOS root identity and rooted-union Files/widget patches`,
2026-12-22 18:36:46 +0800). Sanitized p134 kernel sidecar and build metadata,
with explicit exact vs. non-exact labels, are in
[`docs/evidence/p134/README.md`](docs/evidence/p134/README.md). The two p134
bootable images (117 MiB each) exceed GitHub's 100 MiB Git file limit and are
distributed outside the source repository.

## Documentation

| Document | What it covers |
| --- | --- |
| `BUILD.md` | current 27-line build, boot and log retrieval procedure |
| `AGENTS.md` | collaboration rules and safety constraints for this repository |
| `docs/HANDOFF-2026-12-23.md` | latest handoff: PAC diagnostics, 6 GiB window, Iris/VideoToolbox p149/p150, SHLOG partition |
| `docs/evidence/p134/` | sanitized p134 kernel sidecar, provenance and later build reports |
| `porting.toml` | 15 structured areas with status, findings, limits, next action and evidence |
| `STATUS.md` | 2026-11-08 baseline handoff (historical) |
| `docs/VIDEO-PORT-2026-12-23.md` | Iris/VideoToolbox bring-up and firmware pin |
| `docs/WIFI-PORT.md` | Ath12kWifi bring-up and device verification |
| `docs/USB-BRINGUP-20261218.md` | usbmuxd / lockdownd / syslog relay |
| `docs/LOG-WINDOW-4M-20261218.md` | SHLOG 1 MiB → 4 MiB window |
| `docs/GPU-SCANOUT-20261216.md`, `docs/GPU-CLIFFS-MMIO.md`, `docs/GPU-PROBE-RUNBOOK.md` | GPU scanout and register map |
| `docs/ABANDONED-CHANNELS.md` | removed log channels and why |
| `docs/BUILD-NAMING.md` | generated build tag scheme |
| `docs/IPADOS17-ARCHIVE.md` | archived 17-line build instructions |

## Hardware data

- SM8635 "cliffs", 12 GB RAM (device dependent), UFS, 4 KiB pages.
- Display 1840×2880; Novatek `NVT-ts-spi` on GENI SPI `0xa90000`.
- GPU: Adreno 735, `qcom,adreno-gpu-gen7-11-0`, GMU `gen71100` firmware.
- Video: Qualcomm Iris VPU, `vpu30_2v.mbn`.
- `userdata` is the iPadOS root; the Android user data is gone.

## Safety

This is an experimental port on a device with an unlocked bootloader. It has no
thermal management and no DVFS; long experiments raise the temperature. Use a
wall charger, keep `fastboot boot` RAM-boot only, and read `AGENTS.md` before
changing flash or boot paths.

## License

Same license as UniXNU (BSD-2-Clause-Patent), see `LICENSE`.
