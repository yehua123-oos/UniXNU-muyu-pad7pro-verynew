# Kernel build notes

This file replaced an obsolete description of the sibling `UniXNU-uke` CI
workflow (`configs/uke_defconfig`, `configs/uke-full_defconfig`,
`.github/workflows/build-kernel.yml`), none of which exist in this repository.

For the actual 27-line `muyu-gpu_defconfig` build — macOS/Xcode/LLVM toolchain,
`./unixnu fetch`, `defconfig` → `build kernel` → `build payload` →
`patch-vendor-boot.py`, `fastboot boot`, and SHLOG retrieval — see
[`BUILD.md`](BUILD.md).

The workflows present here are:

- `.github/workflows/ci.yml` — fast push checks: YAML/TOML/shell/Python syntax,
  and 27-line `patches/xnu-27/series` ↔ patch directory ↔ `defconfig`
  consistency. It does **not** run `scripts/check-xnu-patch-set.sh`, which is a
  17-line (`xnu-10063` / `patches/xnu`) checker and fails against the 27-line
  four-layer `patch_series` on `xnu-12377`.
- `.github/workflows/porting-record.yml` — calls the official reusable
  `UniXNU/UniXNU/.github/workflows/porting-record.yml@main` check.

The kernel build requires macOS with Xcode; the payload and boot-image steps do
not. Proprietary firmware and the iPadOS root/trust-cache inputs are excluded
from the repository (see `proprietary-files.txt`).
