# Building and booting the 27 line (`muyu-gpu`)

This document describes the actual 27-line build/boot path used for the published
`main` branch (`board.toml` format 2, `os_profile = "ipados-27.0.1-24A446"`,
`defconfig = "muyu-gpu_defconfig"`). The 17-line archive at tag `line-ipados-17`
is documented separately in `docs/IPADOS17-ARCHIVE.md`.

## 1. Host prerequisites

| Requirement | Why |
| --- | --- |
| macOS with Xcode and the iPhoneOS SDK | XNU's makefiles run `xcodebuild` and generate Mach stubs with Apple's MIG |
| Homebrew LLVM + LLD (`/opt/homebrew/opt/llvm/bin`, `/opt/homebrew/opt/lld/bin`) | 4 KiB XNU link and LTO |
| Python 3.12 (`tomllib`) | `./unixnu`, `scripts/audit-27-config.py`, `porting-record.py` |
| `git`, `gh`, `fastboot`, `adb` | feed resolution, release assets, RAM boot, SHLOG retrieval |
| Unlocked bootloader (`verifiedbootstate=orange`), wall charger (5 V / 2 A+) | required for `fastboot boot` and stable long rounds |

Two checkouts are expected side by side:

```bash
git clone https://github.com/UniXNU/UniXNU.git UniXNU
git clone https://github.com/yehua123-oos/UniXNU-muyu-pad7pro-verynew.git UniXNU-muyu
export PATH=/opt/homebrew/bin:/opt/homebrew/opt/llvm/bin:/opt/homebrew/opt/lld/bin:$PATH
```

`unixnu.lock` pins the source revisions consumed by the build (including
`xnu = ac9718fb1af618d5ce8678d0dc6e8a58f252216f` and
`sm7675 = 032bcad2fd2023d5466c4ffc4a52f3883ba11bda`); `feeds.toml` pins the
additional drivers (`Adreno740`, `GopFramebuffer`, `AdrenoMetal`, `Ath12kWifi`)
and declares the local `QcomIris` driver (`drivers/QcomIris`). Resolve them once:

```bash
cd UniXNU && ./unixnu fetch
```

## 2. Proprietary firmware inputs

No proprietary firmware, iPadOS root image, or trust cache is committed to this
repository. Stage the device-extracted inputs in the local workspace (never in
Git) according to `proprietary-files.txt` and `board.toml`:

- GPU triplet (`gpu/gen71100_sqe.fw`, `gpu/gen71100_gmu.bin`, `gpu/gen71100_zap.mbn`)
  pinned in `board.toml [gpu.firmware_pins]`;
- Novatek touch firmware `novatek/novatek_nt36532_n81a_fw_csot.bin`;
- Iris VPU firmware `.cache/firmware/muyu-video/vpu30_2v.mbn`
  (2,331,336 B, SHA-256 `ade31bd36e5079ac59ec62cc7310ed4603d5bb80a4161c758485bec0ae518ee8`),
  pinned in `board.toml [video.firmware]` and extracted from the device's `/odm/firmware`.

The IPSW kernelcache used for prelinking is identified by
`board.toml [kernel.prelink].kernelcache_sha256 = 38e6d9fa5f789b8228f4617ef4c6d2a3fd8ab564abdc9b62920f1db53fc1780a`,
and the ADT build expects `unique_chip_id` to be supplied per build.

## 3. Patch series and build tag

`board.toml [kernel].patch_series` applies four layers in order:

```
arch:patches/xnu/series
soc:patches/xnu-12377/series
os:patches/xnu/series
device:patches/xnu-27/series
```

`patches/xnu-27/` contains the 55 device patches and its `series` is the exact
listing of that directory. Do not place 27-line patches in `patches/xnu/` (the
archived 17-line layer). The CI `validate` workflow enforces series/patch and
defconfig consistency on every push.

Every round gets a generated tag (`docs/BUILD-NAMING.md`); do not hand-type
legacy `uNNN` numbers:

```bash
cd ../UniXNU-muyu
python3 scripts/build-tag.py next --purpose gpu --note "what this round tests"
```

## 4. Kernel, payload, and boot image

Output goes to `UniXNU/out/muyu/ipados-27.0.1-24A446/muyu-gpu/`. Paths below
are relative to the `UniXNU` checkout:

```bash
cd ../UniXNU

./unixnu defconfig muyu-gpu_defconfig -D ../UniXNU-muyu

./unixnu build kernel -D ../UniXNU-muyu \
    --kernelcache out/ipsw/24A446/kernelcache.decompressed

./unixnu build payload -D ../UniXNU-muyu \
    --kernel out/muyu/ipados-27.0.1-24A446/muyu-gpu/kernel/kernel.macho \
    --unique-chip-id <16-hex-digits> \
    --owner-trust-cache <path-to-owner-trust.bundle> \
    --data-ramdisk <path-to-data-seed.dbr>
```

`[payload]` fixes `size_mib = 94`, `volume = "MUYUESP"`, and
`[payload.adt].owned_memory_size = 0x180000000` (6 GiB). The 8 GiB window was
tested and does not reach the kernel; 7 GiB and above are outside the usable
window, so 6 GiB is the current settled value (`docs/HANDOFF-2026-12-23.md` §11).

To wrap the payload for `vendor_boot`:

```bash
python3 ../UniXNU-muyu/scripts/patch-vendor-boot.py \
    --base <stock-vendor_boot-template.img> \
    --payload out/muyu/ipados-27.0.1-24A446/muyu-gpu/payload/payload.img \
    --output <vendor_boot_muyu.img>
```

`patch-vendor-boot.py` takes the header/DTB/fragment table/bootconfig from the
base image; live boot arguments come from the payload ADT. For automated test
rounds, compose the UEFI + payload image with `scripts/compose-muyu-v0-uefi.py`
plus the round's `compose*.py` so the menu carries the full mainline token set
(including `muyu-root-partition=unixnu`, `sheng-log=1`, `msgbuf=4194304`,
`uke-video=2`, `log-video=1`). An image assembled from an untouched legacy
`m6f-touch-frame-24A446.img` menu resets at ~98 s without SHLOG or USB
enumeration (`docs/HANDOFF-2026-12-23.md` §4).

## 5. Booting and retrieving logs

Use RAM boot only — do not flash `boot`, `vendor_boot`, or `recovery` during
experiments:

```bash
fastboot boot <image.img>                 # or --autoreset 180|300|600 for timed rounds
```

Record each image's SHA-256. SHLOG (`sheng-log=1`) is written to the **tail
32 MiB of the `unixnu` partition** (32 GiB, `sda33`), not `userdata`:

```bash
# From stock recovery (adb shell); retry if dd returns 0 bytes immediately after boot
adb shell 'dd if=/dev/block/by-name/unixnu bs=1M skip=32768 of=/sdcard/log-window.bin'
adb pull /sdcard/log-window.bin
```

The writer flushes XNU `msgbuf` on `LogPeriodMs = 250` (4 MiB window,
`docs/LOG-WINDOW-4M-20261218.md`). Live userland syslog over USB uses macOS
`usbmuxd` → `lockdownd` → `com.apple.syslog_relay`; pairing may report
`PasswordProtected` and the host must hold the socket open (see
`docs/USB-BRINGUP-20261218.md` §"usbmuxd / lockdownd over USB").

## 6. Checks before publishing a change

```bash
cd ../UniXNU-muyu
python3 scripts/audit-27-config.py
python3 ../UniXNU/scripts/porting-record.py check --device .
```

GitHub Actions runs `.github/workflows/ci.yml` (syntax + 27-line series/defconfig
consistency) and `.github/workflows/porting-record.yml` (official reusable
check, 15 structured areas). Non-Markdown changes must belong to an area's
`paths` in `porting.toml`, and that area's `findings` or `evidence` must be
updated in the same commit, otherwise `Device documentation` fails.

## 7. Build metadata and p134 reference

The exact source revision behind package134 is
`8c174fba22ac176777201b8422ae64e2e9f97cc8`
(`xnu: restore Uke SystemOS root identity and rooted-union Files/widget patches`,
2026-12-22 18:36:46 +0800). Public `main` is 29 commits newer. Sanitized p134
kernel sidecar (`kernel.json`, SHA-256 `161261a5…`), `comparison.json` extracts,
`rebuild-provenance.json`, and the later 2026-12-23 `kernel.map.json` /
`gop-build-report.json` snapshots are in `docs/evidence/p134/`. The README
there distinguishes exact p134 artifacts from later non-exact references.
