# Status and how to continue

**Last updated:** 2026-12-23 · **Device:** Xiaomi Pad 7 Pro (`muyu`, SM8635 "cliffs", Adreno 735)

> **2026-12-23: display-rotation ADT 修复提交（`4356df7`）；原生 PAC 恢复并首次上机取到 `MUYU PACFAIL` 现场.**
> `zz-muyu-user-pac-off.patch` 退役，新增 `zz-muyu-dyld-sign-diag.patch`（uke `sheng-sign:` 诊断），保留
> `zz-muyu-pacfail-trace.patch`；`-Oz` 四个探针对象回收 16 KiB 通过 prelink（package141，payload 内核
> `7a26bec0…`）。300 s 轮次 `cycles/gpu-metal-package141-nativepac-ar300/`：到 SpringBoard、无 panic，
> 37 条 PAC 违例集中在 `suggestd`（Espresso `E5RT::BufferObject::GetDataSpan()+16` 的 `autda x16,x17`）与
> `syncdefaultsd`（`-[SYDSyncManager recordIDForKey:inStoreWithIdentifier:]+136` 的 `autibsp`）。
> 测试注意：镜像须走 gm174 菜单 compose 并保留 `muyu-root-partition=unixnu`；SHLOG 窗口在 `unixnu` 分区尾部
> 32 MiB。详见 `docs/HANDOFF-2026-12-23.md`。

> **2026-12-19 late night: V1 addon artifacts stripped (gm179).** New addon
> `build/gpuaddon-icon-backlight-native-metal-only.bin` (31 entries, 12,898,584 bytes, sha256 `5d75ce82...`;
> V1 `NativeAdrenoMetal.bundle`/libvulkan/primelist/publish removed) and trust `...only.bundle` (5 modules,
> sha256 `54993b43...`), via `scripts/strip-gpu-addon-v1.py`. gm179 300 s: `UKE GPU ADDON files=31 same=31
> failed=0`, outside memory 247712 adopted / 42752 refused, 0 NativeAdreno recovery, no panic, NVT 18000
> frames contacts=3675 errors=0. AdrenoMetal `68c292a5` stays only as a build-input pin for
> `OriginalAcceleratorABI.h` (Adreno740 archive-15); not a runtime dependency.

> **2026-12-19 late night: AdrenoMetal/V1 frontend retired (gm178).** `publishMetal()` now always publishes
> NativeMetal V2; `sheng-gpu-metal` is only an on/off switch (default on, `=0` disables) and the menu no
> longer carries `sheng-gpu-metal=2` (xnu 960 / xnu-console 977 bytes). gm178 300 s: no panic, zero
> NativeAdreno recovery, NVT 18000 frames contacts 6780 errors 0, pool/outside lines unchanged; boot log
> equivalent to gm177. Remaining cleanup: strip the unused V1 `NativeAdrenoMetal.bundle`/libvulkan from the
> addon and drop the AdrenoMetal component/feed pin (offline tools still import `drivers/AdrenoMetal`).
> See the handoff.

> **2026-12-19:** current 27-line desktop/GPU details and the Uke NativeHidInput /
> Home investigation are in `docs/HANDOFF-2026-12-19.md`. The diagnostics section below
> has been scope-corrected: the retired channels were the custom USB CDC **kernel console**
> and the Linux/pstore reader. iOS userland syslog over USB still works.

> **2026-12-20: Uke display/scanout config applied; DPU direct scanout active.**
> The Uke board configuration (`panel-sync=2 scanout-boost=1 vsync=120 vsync-fixed=1
> dpu-scanout=2 fb-gpu=1` + sheng aliases) is now in `PE_builtin_boot_args`; gm187
> logged `direct flips=2093`, `fmt bgra=2093`, `copy=0`, `fallback=0`, avg latch
> ~5.4 ms, 300 s zero recovery. The clean gm188 image (31-entry addon) has 0 CPU
> copies and no panic, but one preemption recovery at 228 s (`dead=2`, status=0,
> replay=79). The user reports the previous Uke-config 300 s round was visually normal.
> A 600 s repeat hit the known early-boot hang at 27.255 s after `[usb] probe thread start`
> (one slot, uptime 0, no panic); it did not reach the UI. The clean 300 s repeat (gm189)
> had the same preemption recovery at 181.6 s (`dead=2`, status=0, replay=47), confirming
> the `reason=2` switch timeout is reproducible. The `sheng-gpu-preempt=1` isolation
> image failed to reach the UI: SpringBoard restarted repeatedly, `devicerecoverytool` ran
> at 186.1 s, and the screen stayed at the Apple logo then went black/rebooted (user saw
> USB online then offline). No panic or NativeAdreno recovery; preempt=1 is unusable.
> See the handoff section "2026-12-20: Uke display/scanout configuration applied".

> **2026-12-19 late: GPU private pool / outside memory enabled (gm177).** The
> schema-2 packaging path was missing `/chosen/darwinboot-memory-outside`;
> `board.toml` now sets `owned_memory_outside_ranges=64` and
> `prepare-muyu-s0-observe.py` inserts the table. gm177 logs
> `GPU private pool: 0x83c00000 + 0x8000000`, `memory outside the span:
> 244640 pages adopted, 42752 refused`, and `sheng gpu reserved pool` status 0;
> 300 s, no panic, zero NativeAdreno recovery, GPU published at 39.98 s.
> Remaining GPU work: selftest IOVA/BoMap, known-image/fps qualification,
> the four sandbox denials, and the AdrenoMetal pin. See the handoff.

> **2026-12-19 late: Uke HID touch fixed in source (gm173/gm174).** The combined
> NativeHidInput now publishes the Touch Screen collection first (the working
> MuyuButtonsHID arrangement), and the edge hook is the PAC-aware 24A446
> IOHIDFamily-2238.120.5 implementation. gm173 (edge off) and gm174 (edge on)
> ran 300 s with no panic; gm174 logs `MUYU EDGE hook installed=1 class=AppleUserHIDEventService`
> and bottom-edge contacts, with no ~194 s reset. The separate
> `sheng-touch-split=1` device blocked the NVT pump and is not used.
> User confirmation of ordinary touch and the Home gesture, plus the intermittent
> ~26 s no-autoreset hang, remain open. Source commit `064d7a1`; details in the
> handoff.

> **2026-12-18: CPU is 8-core in all current images.** The menu still carries the legacy `sheng-smp=0`, but the current `ArmCpu` parses only `smp`; all current cycle images pass `smp=1 armcpu-spi-ipi=1`. gm118 logs `cpu_start() cpu: 0..7` and `arm_cpu_init(): cpu 1..7 online` at 26.22 s; 330 s round, no panic, USB pairing/syslog working. The `cpu` ledger area is now `device-verified`.

> **2026-12-18: USB 3 path ready; SuperSpeed blocked by the cable.** The Cliffs
> USB 3 path is in (`MuyuQmpUsb3.h`, WCD939x route on SE0 with TLMM at
> 0x0f100000, QMP combo init, PIPE clock select, lane re-program from gpio122,
> `DCFG.DEVSPD=4` in `XDCI_CONTROLLER_RESET`): gm96-100 show `wcd CHIP_ID1=01`,
> `qmp ready=1`, `ss: superSpeed ok`, `dcfg=0x00200804`, but the core still
> enumerates at High Speed and LTSSM stays in Rx.Detect.Active.  The C-C cable
> on the iPad's Mac port answers Discover Identity with Cable VDO `0x00082a40`
> (bits 2:0 = 0: USB 2.0-only, 5 A passive charging cable), so the SuperSpeed
> pairs are not in the cable.  Next: retest with a USB 3-capable cable.
> Diagnostic sleeps are removed (`LogPeriodMs=2000`); gm102 re-verified USB 2
> High Speed enumeration end to end (stage 12 at 33.5 s, 331 s, no panic).
> Details: `docs/USB-BRINGUP-20261218.md`.
> **2026-12-18: USB device mode enumerated (USB 2).** `usb=1` runs the
> QcomDwc3 bring-up with the Cliffs board values (rails ldob2/ldob4/ldob7/
> ldob17/ldob3, tcsrcc gate 0x1ff1118, SID 0x40 SMMU takeover); gm95 reached
> `stage=12 id=33313130` and Apple's stack enumerated at High Speed (480 Mbps)
> (set address, configuration 1, AppleUSBDeviceMux activated), no panic, 330 s.
> The USB 3 path (WCD939x switch on i2c@a80000 + QMP Cliffs init + TLMM
> 0xf000000) is not ported yet; diagnostic sleeps and `LogPeriodMs=250` are
> still in the source.  Details: `docs/USB-BRINGUP-20261218.md`.
> **2026-12-17: desktop reached.** `sheng-gpu-wc=0` fixed the GPU hang (gm64-67,
> 0 recovery).  The lock-screen passcode prompt was an AKS service gap, not a
> password: KeyStoreProbe+AppleKeyStoreState are now linked, called from the
> late display probe, with `offline-key-events=1` and `sheng-aks-sls=3`.
> gm78 reached the desktop (PF 991/0, 0 recovery, NVT contacts 5700); user
> confirmed.  Strict per-porting/gpu checklist still fails on
> sheng-gpu-selftest=1 (gm70-75) -> GPU ledger status remains `implemented`.

**Lines in flight:** iPadOS 27.0.1 (24A446) — main line · iPadOS 17.7.11 (21H461) — fallback that still reaches the desktop
**Ledger:** `porting.toml` — 13 areas, every status backed by a citation

> **GPU branch update (2026-12-16):** the 2026-11-08 body below predates the
> 27-line GPU bring-up. The current GPU record is
> [`docs/GPU-KERNEL-20261215.md`](docs/GPU-KERNEL-20261215.md),
> [`docs/GPU-ADDON-20261216.md`](docs/GPU-ADDON-20261216.md) and
> [`docs/GPU-SCANOUT-20261216.md`](docs/GPU-SCANOUT-20261216.md). The GPU addon
> loads, the Metal plugin returned a device (`6802`/`6803`), and the follow-up
> scan-out presenter reached `GPU7 P4 e0`/`PF 1/0` with no panic. The 300 s
> run served one frame with a 17.1 s first-frame time and was left in recovery.
> The observer reports the addon runs (GPU scanout and CPU-display control) are
> black before the Apple logo; the no-addon baseline shows the Apple logo but
> no desktop. The presenter/default-surface alignment to the accepted uke did
> not change the addon black screen (`GPU7 P4 e0`, no `PF`). A no-addon +
> `sheng-gpu-metal=1` control shows the Apple logo and the lock screen, with
> the lock screen only a few seconds before the 300 s auto-reset; the addon
> black at 300 s may be the same cutoff. A 600 s addon CPU-display run
> (`gm16`) reached 211 processes but logged an `NativeAdreno recovery` loop
> (n=280, `dead=4`) and was black with no logo. A 300 s run with
> `sheng-gpu-preempt=0` and no dcvs (`gm18`) cut recoveries to 5 and `dead` to
> 0, but the observer still reports black/no logo. A control mounting the
> addon without the `sheng-gpu-metal` service (`gm19`) shows the Apple logo
> and lock screen. A non-publish addon with the Metal service (`gm20`) shows
> the Apple logo but not the lock screen; `.publish` is a userland marker that
> makes the plugin return the native Metal device, and the GPU-rendered UI is
> black when it does. The full target with preempt/dcvs off now serves frames
> (`gm21` 176, `gm22` 181) but the GPU UI content is still black even after the
> uke GLES renderer publication in `gm22`. Recovery device-tree/soc0
> establishes the device is SM8635/Cliffs (CLIFFSP, soc_id 642), and
> `GpuPowerBoard.h` was already byte-identical to uke's Cliffs header; the
> previous "SM8550 board code" note was wrong. The actual gap was LLCC:
> feed `sm7675` is now pinned to uke's `032bcad` (`Sm7675Llcc.h`), and
> `GpuPowerProbe` now calls `gpuSystemCacheInit()`. gm23 used uke's
> `qcom,cliffs7-llcc` capacity policy (SM7675 GPU9/3200, GPUHTW11/256) and
> logged `result=0 step=5 banks=4 init=3 activate=3`, but **this device's
> DTB is `qcom,cliffs-llcc`**; Cliffs/SM8635 must use the SM8550 table
> GPU9/3096 fixed=0, GPUHTW11/512 fixed=1. That policy is now corrected
> (a two-SoC-model trap; black predates LLCC anyway). The accepted uke boot args include `sheng-fb-bgra=1`, which
> gm1–gm23 omitted. It makes the `854f99a` plugin render sysmem/nocb into the
> plain 8-bit BGRA framebuffer this display path provides. gm24 adds only
> that argument (image
> `706c1be60e4250cc991739142368c0420d09a9ab1916a5f102fb7df80e95f08b`).
> The BGRA branch patch (`6e42`) applied, but the full 600 s gm24b run
> (`PF 176/0`) was still black/no logo. gm25 adds the remaining accepted uke
> args `sheng-gpu-preempt=2` and `sheng-gpu-dcvs=1` with BGRA (dropping only
> `muyu-s0-diag=1`; image `6ab8c35591f9316358c997acfa624b08c1e9051696a2c9e020df1aeb854da887`).
> gm25 also ran 600 s (`PF 181/0`, first PF t=345 s, 191 recoveries, `dead=4`)
> and was still black/no logo. Also, `sheng-smp=0` is a stale option: current
> ArmCpu reads `smp`, so every gm run was single-core while accepted uke was
> SMP. gm26 adds `smp=1 armcpu-spi-ipi=1` plus the accepted GPU args (image
> `681f6ed18ea7dcb068074239380e184d1899e7cf42da5531a7c0c774512c1f3d`).
> gm26 brought all eight CPUs online, no panic, `PF 301/0`, first PF at 78 s
> (was 345 s), 305 recoveries, `dead=4`; the screen was still black/no logo.
> The accepted uke board also has five `[payload] text_fixups` for
> `dyld_shared_cache_arm64e.01` (`SWContext::create_surface_from_iosurface`
> → `Context::track_surface`) which our board lacks; that is the next thing
> to check. Per the user, future cycles use 420 s.
> Adding those five text fixups (board/ADT) ran 421 s with `PF 181/0`; only
> four wrapper fixups applied, the `0x42c8718` entry did not run, and the
> screen stayed black/no logo. Our `GpuPowerProbe` still has two later-uke
> additions absent from accepted `c7aefb9` (GLES publication and attaching the
> accelerator to `native_adreno_published_service()` rather than platform);
> the next test removes those two and keeps LLCC.
> gm28 removed both, returning to accepted c7 manifest publication (linked
> `b8eb03b4…`, sealed `d68ebbfd…`); 421 s, `PF 181/0`, first PF 80 s, 187
> recoveries, still black/no logo. Next diagnostic omits `sheng-fb-gpu=1` but
> keeps addon/.publish/Metal: if the UI appears, GPU rendering is good and the
> GPU scanout copy is the fault; if black, the render path is the fault. Per
> the user, future cycles use 390 s.
> gm29 omitted `sheng-fb-gpu=1` and traced CPU swaps: swaps 1 and 2 at
> 103.0/104.6 s were `accepted=1 reason=0`, both CPU transfers returned 0
> (27,340,800 bytes), yet the screen was still black at the 132 s reset. So the
> compositor's **source surface itself is black** and the fault is in the GPU
> render path (the GPU scanout copy is not the culprit).
> Also corrected the LLCC capacity table: this device's DTB is
> `qcom,cliffs-llcc` (not `cliffs7`), so use SM8550/Cliffs GPU9/3096 fixed=0,
> GPUHTW11/512 fixed=1. New kernel linked `942663dd…`, sealed `bd568056…`,
> verification rc=0; gm30 tests it.
> gm30 ran 391 s with the corrected LLCC (attr 0x30600010 / 0x8000018):
> `PF 166/0`, first PF 72 s, 172 recoveries, still black/no logo. So the LLCC
> capacity correction also did not fix it. Next is a ZAP control: the `Z` row
> (boot-progress slot 2) is not saved by BootLog, and muyu's zap firmware is
> different from uke's; gm31 uses `sheng-gpu-zap=0` (skip ZAP/secure-mode).
> Per the user, cycles are now 350 s.
> gm31 (`sheng-gpu-zap=0`) ran 351 s: `PF 206/0`, first PF 78 s, 425
> recoveries, `dead=4`; scanout verify changed v4/1600→v4/0, but the screen
> was still black/no logo. Return to default `sheng-gpu-zap=4`; ZAP is not the
> cause either. The muyu zap ELF loadable range is 0x1000 and fits the 0x2000
> DTB `gpu_microcode_region` (the 12,088 file bytes are hash segment/etc.).
> **Breakthrough — gm32 with diagnostics on:** added uke `BootDiagExport.c`
> (BSD record) to the kernel archive and probe ZAP status log. gm32
> (`sheng-diag=1 log-gpu=1 sheng-diag-export=300`, 351 s) got **PF 4296/0**,
> first PF 134 s, avg 36 ms/frame, only **2** recoveries (vs 172–425), and
> the observer saw the **lock screen**. Probe log: `MUYU GPU ZAP: stage=9
> limit=4 ... secure=0` (default ZAP works). `diag_bytes=0`, so the file
> export did not happen. gm33 now isolates `sheng-diag=1` without
> `log-gpu=1`; the diagnosis flags evidently suppress the recovery loop.
> gm33 (`sheng-diag=1` only) was back to `PF 136/0`, 141 recoveries, first
> PF 78 s, so `sheng-diag` alone does not fix it. The gm32 lock screen must
> depend on `log-gpu=1` (or its combination with `sheng-diag`). Next: isolate
> `log-gpu=1` alone, find the log-gated behavior that suppresses the hang,
> and make a stable low-overhead fix. Work paused by the user on 2026-12-17
> 08:06; device in recovery, 16% charging.
> **sheng-lite check (2026-12-17):** both current boot-menu entries carry
> `sheng-lite=1`, and neither carries `sheng-lite-mask`; the console entry
> also carries `sheng-disable-jobs=com.apple.liveactivitiesd`. The kernel
> wires `BootWatchdogPolicy.c` through `zz-muyu-launch-policy.patch` and
> `verify-muyu-logo-kernel.py --launch-policy` confirms the
> `load_init_program` call; gm32 logged `sheng bring-up watchdogd launch
> policy: 0` at 30.86 s. So all **21** `lite_jobs` are disabled into
> launchd's `disabled.plist` on these boots (plus liveactivitiesd on the
> console entry). It is runtime boot-arg-gated: deleting `sheng-lite=1`
> would turn it off.
> gm34 (`log-gpu=1` only) fell back to PF 136/0, 144 recoveries. gm35
> (`sheng-diag=1 log-gpu=1`, no export) reproduced the **lock screen**:
> PF 4281/0, first PF 138 s, 2 recoveries, no manual reset. This was taken
> as the pair being sufficient; **gm49 later withdrew that conclusion**.
> Touch had no response because the
> per-run postprocess dropped base arg `muyu-touch-drv=1`, stopping the touch
> pump; gm36 restores it (image `7fd5d2e0…`, args 910/979 bytes).
> Touch needs two separate things: `muyu-touch-drv=1` and a nonzero
> `logoStatusFrames`. The frame counter only incremented with
> `muyu-display-trace=1`; but adding display-trace restores 145 recoveries
> (gm37/gm38) and hides the successful diag-pair state. Patched
> `LegacyDisplayProbe27.cpp` to increment `logoStatusFrames` outside the
> displayTrace block, rebuilt (linked `50b1a150…`, sealed `91e40b90…`), and
> gm39 with touch-drv/no display-trace starts the HuyuButtonsHID/touchscreen
> HID at ~103 s but **also** resumes the recovery loop (143, PF 136/0). This
> was initially blamed on the touch worker, but gm43 below disproves that
> attribution. Also gm36/gm36b hit an early
> reset (uptime 48/84 s) with touch-drv and no display-trace, before any PF;
> that stays open.
> gm40 (`sheng-gpu-preempt=0`) still `PF 136/0`, 142 recoveries (dead=0
> instead of 4) and HID at 103.7 s: preemption off does not fix it. Stopped
> at the user's request for the peak period; device is in recovery and the
> worktree is committed at the wrap-up commit.
> On resume: gm41 forced initial GPU perf=8 (900 MHz) → still PF 136/0,
> 142 recoveries. gm42 added `muyu-touch-delay=30` after the first frame
> before startHid (kernel 70cd4788…/190539f9…, package17): recovery began
> at 97.3 s, well before HID at 131.55 s, ending at 141. So a post-frame
> delay does not help. gm43 (new kernel + diag pair, no touch) also failed
> (`PF 131/0`, 140 recoveries), so the tiny frame-counter change (or its
> layout timing) lost the gm35 success; touch was not proven to be the cause.
> gm44 (`dcvs=0 perf=8`, constant 900 MHz) still failed (140 recoveries).
> We then backported upstream Adreno `87371ec` (BV-progress in
> `madeProgress`) into `reference/NativeAdreno-bvfix`, built kernel
> `1f0a4a82…`/`910720bf…` (package18), and gm45 tests it with touch but
> without the diag pair.
> gm45 still failed (PF 136/0, 141 recoveries, HID 105.8 s): BV fix alone is
> not enough. gm46 now adds the diag pair back on that kernel.
> gm46 also failed (PF 136/0, 142 recoveries). We then reverted the frame
> increment hot-path change and touch delay, used the original Adreno740,
> and only changed `muyu_touch27_display_frames()` to use the always
> incremented `native_legacy_transfer_calls` when logoStatusFrames stays
> zero. Kernel `cc1cca92…`/`6e3fae0e…`, package19; gm47 tests diag pair +
> touch without displayTrace.
> gm47 still failed (PF 136/0, 142 recoveries, HID 104.1 s). gm48 is the
> same-kernel no-touch control to see whether the only extra function
> (called by the touch worker) perturbs gm35's success by itself.
> gm48 (no touch) also failed (142 recoveries), and **gm49 re-ran the exact
> gm35 image unchanged: PF 136/0, 143 recoveries**. The gm32/gm35 lock
> screen was **not reproducible**. Withdraw the diag-pair "sufficient"
> claim: that success was a transient timing/scheduling lottery, not a
> code-level fix; the small source/layout changes gm43/gm48 also lose it.
> A structural fix is needed.
> gm50 (wc=0, clean args) early-reset at uptime 84 s with no PF (same
> unexplained early reset as gm36). gm51 also disabled cameracaptured (it
> loses its GPU errors) but still 145 recoveries. Next: gm52 ports uke
> b56f08a's two concrete fixes — skip SGI 1..15 self-probe when
> armcpu-spi-ipi=1, and run native_adreno_preempt_irq via thread_call.
> gm52 (b56 fixes) still 138 recoveries. gm53 added a diagnostic
> `sheng-gpu-no-hangcheck=1` that skips hangcheck: **0 recoveries, 0 PF**,
> GPU3 ring r47/6b stuck. So it is a real GPU command-stream hang, not a
> hangcheck false positive. Next: compile-test uke/current Adreno740 pin
> `712b83d` (includes Nov11 fence-wake, BV progress, ring-switch fixes).
> gm54 used latest uke Adreno740 712b83d + AdrenoMetal 68c292a plus the XNU
> gpupool-device-pager-close patch. First boot early-reset at 24 s; repeat
> gm54b ran 351 s with PF 131/0, 138 recoveries. External-preflight log
> confirms new driver active; no fix. Back to accepted driver for next tests.
> gm55 guilty-job log: all 141 recoveries owner=61 = backboardd (render
> server), ring0, prio0, small 12-180 word IBs. Diagnostic patch
> patches/adreno740/0003-guilty-job-log.patch. gm56 repeats wc=0 for a
> conclusive result (gm50 had early-reset at 84 s).
> gm56 repeated gm50 wc=0: early reset again at 84 s (2/2), so wc=0 is
> rejected. gm57 wires native_adreno_gpu_interrupt(status) from gpuIrq to
> the latest driver fence-wake completion path (uke post-b56 integration)
> and tests the clean config — linked 2bd64a40…, sealed 8f859a6d….
> gm57 with native_adreno_gpu_interrupt still 135 recoveries. Official
> Sm8635Platform kit == Sm7675Platform (CRLF only). gm58 persist=2:
> NativeRamBlock has no Data of this seed; early-reset @36s. AdrenoMetal
> checkout restored to accepted 854f99a; device recovery.
> Recovery stock kgsl read: Adreno735, 11 OPPs, preemption=1, ifpc=1, hwcg=1,
> l3_vote=1, acd=1, LLC slices=1. ACV BCM was 0; fixed to 10687500, gm59
> still 127 recoveries. Added sheng-gpu-acd/ifpc boot args; gm60 tests both.
> gm61 ACD-only 128 rec; gm62 IFPC-only early reset@84s. Stock kgsl
> preempt_level=1 (ours sheng-gpu-preempt=2; never tried 1). gm63 tests level 1.
> gm63 preempt=1: PF121/0, 129 rec, dead=0 ring0 (preempt=2 had dead=4
> ring1) — both fail. Early reset is generic ~10%, so wc=0 not proven bad;
> gm64 reruns the wc=0 image for a third sample.
> gm64 (wc=0, no touch): PF4386/0, 0 recovery, lock screen. gm65 (wc=0 +
> touch-drv=1): PF1326/0, 0 recovery, lock screen + touch confirmed;
> NVT contacts=3212/hid=2838. Winning images gm64 5e8a69d5…, gm65 ccd9ff39…;
> passcode page is the known first-install Data seed (skip_setup); auth not
> bypassed. More wc=0 repeats still needed.
> gm66 (current source, wc=0+touch): PF1516/0, 0 rec, NVT contacts=5685.
> gm64/65/66 all zero recovery → sheng-gpu-wc=0 is the fix. GpuPowerProbe
> now defaults sheng-gpu-wc=0 (sheng-gpu-wc=1 restores old A/B). Next gm67
> validates default without wc arg.
> No pixel-correctness or frame-rate qualification is made yet.

This file is the hand-off. Read it first, then:

| Document | Why |
| --- | --- |
| `docs/HANDOFF-2026-11-08.md` | the last session: eight rebuilt rounds reconstructed from artefacts, and the restore to stock |
| `docs/SCREEN-ONLY.md` | where diagnostics are going — the panel is now the only channel |
| `docs/BUILD-NAMING.md` | how builds are named and tagged from now on |
| `porting.toml` | per-area state, findings, limits and the next action for each |

## Where the device is right now

Stock `boot` / `vendor_boot` / `recovery` were flashed back at **2026-11-08 16:18** (local) and
nothing has been flashed since. Why is not recorded — `docs/HANDOFF-2026-11-08.md` §7 marks it
`unknown`, and it is the one open question in that file.

Nothing has been verified on the tablet after that restore. `userdata` still holds the iPadOS
root, so stock Android has no valid data partition to mount: treat the device as **parked**, not
recovered. Continuing means flashing a matched `boot` + `vendor_boot` pair for the same build to
slot a (see *Build and flash*).

## The two lines

| Line | Reaches | Blocker |
| --- | --- | --- |
| **27.0.1 (24A446)** — main | launchd runs boot tasks; `apfs` mounts `SystemCryptex`; the owner cache enumerates `dyld_shared_cache_arm64e` | dyld never requests a slide, so threaded pointers inside cache pages are never rebased |
| **17.7.11 (21H461)** — fallback | the desktop, CPU-composed at ~1.4 fps; touch works | GPU GX rail; then thermal, which has never been implemented |

The 17 line exists because it is a place to stand: it boots a working userland on the same
kernel and the same panel, so anything that breaks the 27 line can be bisected against it.

## 27 line: what works

The shared-cache chain took roughly thirty rounds and four real fixes; they are the expensive
part of this port, so they are listed rather than summarised:

1. **`map_with_linking_np` rejected 16 KiB device pages** — the kernel compared
   `mwli_page_size != PAGE_SIZE`; the uke port compares `!= 4 * PAGE_SIZE`. (u91)
2. **dyld pager fixups at 16 KiB** — `vm_dyld_pager.c` carried over from uke: `seg->page_size`,
   `page_shift`, whole-page assembly, key 0 signed as well. (u92)
3. **`T0SZ_USER` at 47 bits** — the turn: the pager went 63 → 822 pages, `mwl` calls 1 → 24,
   and launchd started running boot tasks. (u98)
4. **Chain traversal verified correct**: `rb` from 21.7 k to 370 k rebases, `slid_error=0`. (u95/u101)

The 14:36 panel readout on u155 (transcribed in `docs/HANDOFF-2026-11-08.md` §5) shows the
further of the two: `apfs` mounting `SystemCryptex` on pid 1's request, owner cache walking the
dyld shared-cache file list. The kernel main line has been in userland for a while — the
diagnostic USB never was a prerequisite for that.

## 27 line: the current blocker

**dyld does not ask for a slide.** Cache pages therefore keep unresolved threaded pointers and
the first job that touches one dies. The last build (`kernel/kernel.json`, 16:13) also reports
`loadable=false` with `IOHIDFamily` missing — and u159 was flashed anyway. That decision is
recorded as a finding in `porting.toml` under `configuration`, because nobody wrote down why.

Two facts that bound the search: `-disable_aslr` is still in the live config (the uke line does
not use it, and it has not been re-tested without), and `DoNotUseSEP` from the `is-qian` fork is
still unwired (`[payload.adt] filesystems = false`) — without it an unencrypted Data-role volume
is refused once `/private/var` has to be mounted for real.

## 17 line: what works, and where it stopped

| Area | State |
| --- | --- |
| UEFI (`fastboot boot`), UniXNU menu, payload from `vendor_boot` | works |
| XNU → BSD init → iPadOS desktop | works |
| Display | works, CPU-composed (~1.4 fps) |
| Physical buttons, Novatek touch (`muyu-touch-drv=1`) | works (native IOService) |
| GPU: CX power, GPUCC clock tree, GPU SMMU | works (hardware-verified) |
| GPU: GMU cold start + full HFI startup | **works** (2026-10-30, `cold=0 ph=7 proto=0`) |
| GPU: GX rail, CP, command submission, Metal | **not implemented** — paused 2026-11-02 by the maintainer's decision |
| Thermal sensors (TSENS) | survey written and built (`muyu-thermal=<n>`); **never run on the device** |
| Thermal policy, DVFS, watchdog | **not implemented** |

The GX rail is the reason the GPU stopped: `gpu_cc_gx_gdsc`'s parent supply is the RPMh ARC
voter `pm_v6c_s6_gfx_voter_level`, so `CFG_GDSCR.POWER_UP_COMPLETE` (bit 16) never sets. A
CPU-side RSC sender exists (`package/MuyuRpmhRsc.{h,c}`, probe mode 17, host-tested by
`scripts/check-muyu-rpmh-host.py`) and was flashed, but **the on-device readout was never
collected**. Nine register tables and probe modes 1–17 are still in `docs/GPU-PROBE-RUNBOOK.md`;
nothing needs rediscovering, it needs one flash.

## Diagnostics: kernel panel/SHLOG; iOS syslog over USB

**Scope correction (2026-12-19).** The 2026-11-08 decision retired the custom USB CDC ACM
kernel console and the Linux/pstore kernel-log reader. It did not retire Apple's iOS
userland syslog over USB, which was verified working in gm149/gm150/gm156/gm161: macOS
`usbmuxd` → lockdownd `StartSession` → `StartService com.apple.syslog_relay` → TLS stream.
Kernel diagnostics still use the panel + SHLOG; for a running iOS userland (for example
SpringBoard/backboardd HID questions), use live USB syslog. See
`docs/USB-BRINGUP-20261218.md` and `docs/DESKTOP-20261218.md`.

Decided 2026-11-08 for the custom kernel channels (`docs/SCREEN-ONLY.md`):

- **USB CDC ACM — abandoned.** About 29 rounds (u128–u159). `DEPCFG` is accepted and never
  starts executing; the UTMI/eUSB2 PHY appears to sit in suspend. Ordered SUSPHY clears after
  endpoint commands came too late.
- **Linux init_boot + pstore — built, never flashed, now shelved.** v1's hand-rolled boot header
  was rejected by ABL at 14:59; v3/v4 use the stock `init_boot` header and read ramoops at
  `0xa7000000`. v1–v4 appear in no ledger line at all.
- **Panel — device-verified, and the only channel that has ever produced conclusions.**

**Both dead channels were then removed, not just declared dead** (2026-11-08, `docs/ABANDONED-CHANNELS.md`):
the CDC ACM driver and its protocol header, the 17-line `MuyuUsbDebug.c` copy, the whole
`package/linux-log/` reader, both packer scripts, the `zzzzzzzzzzz-muyu-debug.patch` that registered
`muyu_usb.c`/`muyu_pstore.c`, the `libMuyuUsbDebug.a` force-load hook and the `-DXNU_MUYU_USB=1`
define in the legacy build, the three `muyu_usb*` boot arguments in both board files, and the last
copy of `muyu_usb_debug.c` inside the wip screen patch (its `files.arm64` registration went with it).
What deliberately survives: `muyu_debug.c`/`muyu_log_ring.h` (the console ring the panel uses), the
guarded `weak` hooks in `muyu_vc_status_paint()`, and the dated handoff narratives. Note that
`"sheng-log=1"` is **not** part of this removal — it is implemented by `package/BootLog.c` +
`package/BravearkLastLog.c`, not by the deleted `muyu_pstore.c`.

Everything the screen needs already exists on the 17 line: a single-source build tag, automatic
page rotation, previous-panic replay, crash-report painting, a watchdog. It was lost on the 27
line at the link and config layer — its `kernel.macho` keeps only `_boot_progress_poll`/`_tag`,
no `STACK64`, and 25 bootargs against the 17 line's 68. `docs/SCREEN-ONLY.md` §4 is a five-step
re-plant, not a rewrite.

## Build and flash

**One board file, format 2.** `unixnu` reads `<device>/board.toml` and nothing else, and that file
is the 27 line:

| File | Schema | Line |
| --- | --- | --- |
| `board.toml` | 2, `schema_version = 2`, four-layer series | 24A446 — the repository's official identity |
| tag `line-ipados-17` | 1, dated 2026-11-08 | 21H461 — archived, not a second board |

A 27-line build starts from a clean checkout: no file to copy into place. The 17 line is taken out in
its own worktree (`git worktree add ../UniXNU-muyu-17 line-ipados-17`) when that image is needed.

Builds are tagged `<line>-<purpose>-<MMDD><letter>` — `27-scr-1108a`. The tag is generated, not
typed into `printf`s (that is how a u155 image once read u151):

```bash
python3 scripts/build-tag.py next --purpose scr --note "what this round is for"
python3 scripts/build-tag.py show        # the tag this build will carry
```

Then the three steps, with the 24A446 kernelcache. One framework checkout (the merged `UniXNU`),
and the output directory is the resolver's: `out/muyu/<os_profile>/<config>/`:

```bash
cd UniXNU && python3 unixnu build kernel -D ../UniXNU-muyu \
    --kernelcache out/ipsw/24A446/kernelcache.decompressed
python3 unixnu build payload -D ../UniXNU-muyu \
    --kernel out/muyu/ipados-27.0.1-24A446/muyu-userland/kernel/kernel.macho \
    --unique-chip-id 0000000000000001 --owner-trust-cache /tmp/muyu-static-system.bundle \
    --data-ramdisk ../fw/data-seed/muyu-data-200g.dbr
python3 ../UniXNU-muyu/scripts/build-tag.py check out/muyu/ipados-27.0.1-24A446/muyu-userland/kernel/kernel.macho
```

`vendor_boot` is assembled by `scripts/patch-vendor-boot.py` from `fw/vendor_boot_lite.img`; the
full sequence, including the `set_active a` and the pair-flashing rule, is in the workspace
`AGENTS.md`. The 17 line keeps its own commands (with `--kernelcache out/ipsw/21H461/...`) and still
builds from the tag, but its output lands in a format 1 directory (`out/muyu/`), not under the
27-line path.

## Keeping the 27 line clean

This line was carried by many agents in sequence, so the failure mode is never a build error — it
is a silent disconnect: a series file that was declared but never committed, a defconfig that does
not exist, a boot argument whose parser was renamed or never committed. All of it builds fine and
all of it does nothing. `scripts/audit-27-config.py` checks for exactly those:

```bash
python3 scripts/audit-27-config.py          # exit 1 on any disconnect
```

What it enforces, and why each one earns its place:

| Check | The fault it catches |
| --- | --- |
| all four `patch_series` layers resolve | a series that does not exist (the build stops dead) and a layer pointing at nothing |
| `patches/xnu-27/series` == its directory, in filename order | a device patch present but never applied, or a series entry whose file is gone |
| `patches/xnu/` and `patches/xnu-27/` do not overlap | one line's patch being applied to the other — the 17 line globs its directory, so it takes whatever is in there |
| the applied set has no duplicates | the same patch reached through two layers (`patches.py` raises) |
| `kernel.defconfig` exists in `configs/` | a build silently falling back to another config |
| every `kernel_args` entry has a parser (this repo, the framework, or a justified XNU-native list) | the inert-option class of bug |
| `device:` / `scripts/` / `kits/` references resolve, here or in a framework checkout | paths to files deleted three hand-overs ago |
| no live mention of the 2026-11-08 removals | dangling references to the removed USB/Linux channels |
| wip patch copies == `drivers/MuyuDebug/` | two copies of one driver drifting apart |
| the soc layer resolves through `[board] soc_source` + `feeds.toml`, not by globbing a sibling repo | an audit that counts patches from a different SoC repository than the build uses |
| the audit's patch count equals `unixnu status --json` | the re-implementation above drifting away from the framework it models |

State at 2026-11-08 23:05: **13 ok, 9 external, 0 fail, 33 kernel_args, 74 patches** (the framework
resolver agrees: 74, soc `UniXNU-sm7675-common-01e86595`).

### The patch structure is the 17 line's, not a list somebody maintained

A `schema_version 1` board (the 17 line's `board.toml`) never names a series: the build script
globs `patches/xnu/*.patch` and `kits/XnuPrelink/patches/*.patch` and applies them in filename
order. **The directory is the series.** A `schema_version 2` board has to write the list down, so
the 27 line keeps the same rule in a form the framework can read:

```
board.toml
  arch:patches/xnu/series        64   UniXNU/profiles/arch/arm64e/…
  soc:patches/xnu-12377/series    2   UniXNU-sm7675-common/…  (sheng-platform-power, native-smp-secondary)
  os:patches/xnu/series           4   UniXNU/profiles/os/ipados-27.0.1-24A446/…
  device:patches/xnu-27/series    4   this repository
                                  ──
                                  74
```

The soc row used to say `UniXNU-sm8635-common` and 1 patch: the board has always selected
`sm7675`, and the audit was counting a sibling repository by glob instead of reading
`soc_source`. It reads `feeds.toml` now, and the number agrees with the resolver.

`patches/xnu-27/series` is nothing but the listing of `patches/xnu-27/`, in filename order — the
same shape as `UniXNU-uke`, and the audit fails if the two ever disagree. Nothing from another
layer is copied in: an earlier version of this file pasted 67 framework patches in as absolute
paths, which is exactly how it drifted out of step with the framework without anyone noticing.

**Two directories, but one live.** `patches/xnu-27/` is the board's device layer (4 patches).
`patches/xnu/` is the 17 line's (16 patches: video console, last-panic replay, watchdog policy,
hold-reboot, the launchd traces) and is kept so tag `line-ipados-17` builds; the board names it
nowhere, and the audit fails if a file appears in both. The direction that used to bite — a 27-line
patch parked in `patches/xnu/` applied to a 17-line kernel, or a 17-line patch moved out of it and
silently dropped — cannot happen with the 17 line archived.

**Against u159: 74 patches instead of 72.** Two additions, both real: `arm64e-threaded-starts.patch`
(the arch layer has carried it since and the pasted list missed it) and
`native-smp-secondary.patch` (the SM7675 SoC layer's second patch, absent from the 1-patch sm8635
checkout the old count came from).

The rest of the cleanup: the `configs/muyu-27_defconfig` reference now points at the
`muyu-userland_defconfig` the board actually names, and four inert arguments
(`native-source-storage`, `-bravearkdeferredconsole`, `muyu-ignition-trace`,
`braveark-hold-reboot`) became comments with the reason and the real name attached.

**`braveark-hold-reboot` is the one to notice.** It was live on the 17 line (u88 parked on its
panic screen), and on the 27 line it does nothing: its two patches live in `patches/xnu/`, which
this line does not read. So a 27-line panic reboots and the panel loses the text — the single
thing a panel-only channel cannot afford. Wiring those two patches in (they are a pair) is the
first item of the screen re-plant.

The framework deviation recorded here earlier is closed: `UniXNU` is now the one checkout. It was
unshallowed, merged onto upstream `f924843`, and the eight 27-line commits that had only ever
existed in the second clone were merged in on top, so the same series cannot build two different
kernels depending on which directory you `cd` into.

## Next steps, in order

1. **Answer `docs/HANDOFF-2026-11-08.md` §7.** One line: why stock images went back at 16:18.
2. **Re-plant the screen stack** (`docs/SCREEN-ONLY.md` §4). Turn on `CONFIG_XNU_BOOT_PROGRESS`
   and `CONFIG_XNU_NATIVE_LEGACY_DISPLAY`, wire the four units back into the fileset, set the
   build tag, and make the `check-boot-*.py`
   set a gate before flashing. (The `muyu_usb_debug.c` registration in `bsd/conf/files.arm64` is
   already gone — removed with the driver on 2026-11-08.) Until the panel can state its own version
   and replay the previous panic, every round costs a photograph and a guess.
3. **One 27-line build under the new instrumentation**, `27-scr-…`, flashed as a pair, and read
   the panel. The target is not progress — it is confirming the dyld-slide blocker still
   reproduces when the rig can actually report.
4. **Then the blocker itself**: why dyld never requests a slide, and which job first touches an
   unrebased threaded pointer.
5. **Thermal is still unaddressed on both lines.** No zone, no DVFS, `wdt=-1`: the tablet cannot
   protect itself from sustained load. One read-only survey flash (`muyu-thermal=2`) settles
   whether the sensors are readable at all.

GPU stays paused unless the maintainer asks; the tables, the probe modes and the GX result are
all still here.

## Hard limits to know

- No thermal management and no DVFS; long experiments heat the tablet.
- `memory` is `unknown` in `porting.toml` on purpose — there is no citable evidence yet, so it is
  not promoted to `implemented`.
- `ShengGmu.c`'s poll caps a single wait at 10 ms; the A735 firmware finishes well inside it.
- ACD and IFPC are off (they need AOSS/ACD and power-collapse prerequisites).
- GPLL0's GPU vote (GCC `0x52000` bit 15/16) does not stick; the GMU uses PLL1, so it only
  matters for hub/axi votes.

## Where things live

| Path | What |
| --- | --- |
| `fw/` | 353 images, including `fw/stock/` (the restore set) and the `vendor_boot_27-u1xx.img` series |
| `logs/flash-ledger.tsv` | 2651 lines: every flash, its sha256, and what was on screen |
| `logs/*.jpg` | panel photographs — the primary evidence of the whole project |
| `docs/` | 21 documents; `HANDOFF-2026-11-0{7,8}.md` are the two long ones |
| `drivers/MuyuDebug/` | the screen/USB sources, rescued out of `.cache/xnu-work` on 2026-11-08 |
| `patches/xnu/wip/` | `muyu-screen-wip-20261108.patch` — the full diff those sources came from, not yet split |
| `/tmp/spike27` and `/tmp/spike27-out` | the temp tree the 27 line was built from before 2026-11-08; no longer an input, kept only because its logs are cited |

## Syncing this repository

Two remotes: `muyu` → `yehua123-oos/UniXNU-muyu` (tracked by `main`), `origin` →
`tattwamashi/UniXNU-braveark` (the upstream this port derives from). Push goes to `muyu`:

```bash
git -c credential.helper=osxkeychain push muyu main
```

The credential lives in the macOS login keychain (`github.com`, account `yehua123-oos`). Note
that the 2026-11-07 handoff (§12.7) records a token being echoed in a session and recommends
revoking it — if that was done, store a fresh one before pushing.

## If you want to take over

Open an issue on this repository. Everything needed to reproduce the state is here: the register
tables, the probe modes, the generator scripts and their checks, the flashed-image hashes, the
photographs, and the reasoning behind each decision — including the ones that turned out wrong.
