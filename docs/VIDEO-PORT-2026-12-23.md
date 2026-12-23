# 视频播放（Iris 硬解 + VideoToolbox 半虚拟化）移植 — 起步记录（2026-12-23）

参考实现：`reference/UniXNU-uke`（uke / SM7675 Cliffs），见其 `docs/SAFARI-VIDEO.md` 与 `drivers/QcomIris/README.md`。
本文件只记录**已导入的源**与**尚未接线/阻塞项**；目前不影响现有构建（新文件尚未被 board.toml / 构建脚本引用）。

## 已导入（未接线）

- `drivers/QcomIris/`：从 uke 参考树整目录拷入；`deps/linux/` 4 个 Linux v7.3.3 文件（`iris_vpu_buffer.c/.h`、
  `iris_hfi_gen1_defines.h`、`iris_hfi_gen2_defines.h`）已拉取并与 `tools/source-lock.json` 的 SHA-256 核对一致
  （`tools/fetch-sources.py` 的 urllib 直连 git.kernel.org 会挂住，改用 curl）。
- `package/`：`Sm7675VideoCc.c/.h`、`Sm8550AppsSmmu.c/.h`、`UkeVideoProbe.cpp`、`VideoToolboxProbe.cpp`、
  `UkeWpss.h`、`UkeWpssMemory.h`（均从 uke 参考树原样拷入）。
- `patches/xnu-27/zzzz-uke-iris-kernel-segments.patch`（uke 的 xnu-12377 同名补丁：在 MakeInc.def 与 arm_vm_init.c 加
  `__UNIXNU_EXEC/__UNIXNU_RO/__UNIXNU_RW` 三个板级段）；**尚未加进 `patches/xnu-27/series`**。

## 尚未做的接线

1. `board.toml`：`[components] include` 加 `QcomIris`；`[kernel.embedded_components]` 加 `QcomIris = "build-muyu-gop-legacy-27.py"`；
   加 `[video.firmware]`（uke 的值：`bytes = 2331336`、`sha256 = 812970ddc0aaca8e16f8b40a807c548d81ed8a58e650e4fe834e380e7d1da015`，路径 `.cache/firmware/muyu-video/vpu30_2v.mbn`）。
2. `scripts/build-muyu-gop-legacy-27.py`：照 uke `scripts/build-native-legacy-display-27.py` 的 iris 段改：
   编译 `drivers/QcomIris/src/*.c` + `deps/linux/.../iris_vpu_buffer.c` + `Sm7675VideoCc.c` + `Sm8550AppsSmmu.c`（`-Oz` + include：iris/include、iris/kernel、iris/shim、iris deps linux、kits/ArmSmmu4K、remoteproc）；
   C++：`UkeVideoProbe.cpp`、`VideoToolboxProbe.cpp`、`iris/kernel/{IrisMedia,VtHost,VtParavirt}.cpp`（VtParavirt 需 `llvm-objcopy --remove-section=__DATA,__mod_init_func --globalize-symbol=__GLOBAL__sub_I_VtParavirt.cpp`）；
   把这些对象和 `GpuPowerProbe.o` 一样把 `__TEXT,__text`→`__UNIXNU_EXEC`、`__DATA,__data/__bss/__common`→`__UNIXNU_RW`；
   固件生成 `video-firmware.S`（`.section __UNIXNU_RO,__firmware` + `.incbin`，符号 `_uke_video_firmware` / `_uke_video_firmware_size`）并加入 archive / check_object / sources / build-report。
3. `patches/xnu-27/series`：把 `zzzz-uke-iris-kernel-segments.patch` 放末尾。
4. 启动参数：`unixnu-driver-args` 里补 `uke-video=2`（`0` 系统 codec、`1` 自检、`2` 自检+H.264/HEVC 硬解、`3` 再加编码；`log-video=1` 开固件日志）。

## 固件（已从本机设备取到）

- 设备在 recovery 下用 root adb 从 Android 固件分区取：`/odm/firmware/vpu30_2v.mbn`（同目录还有 `vpu30_2v_unsigned.mbn` 2,324,688 B）。
- 已存到 `.cache/firmware/muyu-video/vpu30_2v.mbn`：**2,331,336 B**，SHA-256 **`ade31bd36e5079ac59ec62cc7310ed4603d5bb80a4161c758485bec0ae518ee8`**。
  与 uke 的 pin（`812970dd…`）**不同**（uke 的来自 OS4.0.4.0.XOZCNXM，muyu 的是 HyperOS 3.0.307.0.WOYCNXM / Android 16 的 ODM 固件；大小相同 2,331,336 B）。
- 因此 `board.toml [video.firmware]` 要改成 muyu 自己的：`path = ".cache/firmware/muyu-video/vpu30_2v.mbn"`、`bytes = 2331336`、`sha256 = "ade31bd36e5079ac59ec62cc7310ed4603d5bb80a4161c758485bec0ae518ee8"`（未改 board.toml）。

## 阻塞 / 风险

- ~~固件缺失~~：已解决（见上）。
- **板级胶水**：`UkeVideoProbe.cpp` 依赖 `uke_wpss_memory_copy/uke_wpss_memory_zero`（`UkeWpssMemory.h`）以及 `UkeUsbBoard.h` 的完整版
  （uke 版有 `lck_mtx_t uke_apps_smmu_mutex` / `AppsSmmuLock`；muyu 的 `package/UkeUsbBoard.h` 只是 11 行极简兼容头，只有 `AppsSmmuLock.h`）→ 需要用 muyu 自己的 SMMU/sleep 基础改；
  `Sm7675RemoteProc.h`/`Sm7675Scm.h`/`QcomMdt.h`/`QcomRpmh.h`/`QcomScm.h` 在 feeds kit `Sm7675Platform/remoteproc` 有；`ArmSmmu4KLive.h` 在 `reproduce/UniXNU/kits/ArmSmmu4K`。
- **GPU/显示侧配套**：uke 的播放要 AdrenoMetal 视频表面回收修复（`975462f5…`）+ 视频导入弱缓存 + BackBoard IOSurface 使用计数修复（见 `reference/UniXNU-uke/docs/SAFARI-VIDEO.md`）；muyu 当前用的 AdrenoMetal 模块是否含该修复需核对。
- uke 的 `UkeVideoProbe.cpp` 有 801 行平台适配（Cliffs 电源/时钟/SCM/内存窗口），muyu 是 SM8635 同族但板级文件不同，需按 muyu 的 `MuyuRpmhRsc`/`MuyuGmuSmmu`/`ShengPowerBus` 等改写。

## 已接线（2026-12-23 下午）

- `board.toml`：`[components] include` 加 `QcomIris`；`[kernel.embedded_components]` 加 `QcomIris = "build-muyu-gop-legacy-27.py"`；
  新增 `[video.firmware]`（`.cache/firmware/muyu-video/vpu30_2v.mbn`，2331336 B，sha `ade31bd3…`）。
- `patches/xnu-27/series`：末尾加入 `zzzz-uke-iris-kernel-segments.patch`（xnu 补丁应用成功，日志 `== kernel: patch zzzz-uke-iris-kernel-segments.patch`）。
- `feeds.toml`：加 `[[source]] name="QcomIris" kind="driver" local="drivers/QcomIris"`。
- `reproduce/UniXNU/components.toml`（UniXNU 上游仓库本地改动，未提交）：追加了上游 main 的 `QcomIris` 组件条目（此前报 `unknown component: QcomIris`）。
- `scripts/build-muyu-gop-legacy-27.py`：照 uke 的脚本插入 iris 段：编译 `drivers/QcomIris/src/*.c`、`deps/linux/.../iris_vpu_buffer.c`、
  `Sm7675VideoCc.c`、`Sm8550AppsSmmu.c`（`compile_probe(process_record, …)`）；`compile_cpp` 编译 `UkeVideoProbe.cpp`、`VideoToolboxProbe.cpp`、
  `IrisMedia.cpp`、`VtHost.cpp`、`VtParavirt.cpp`（VtParavirt 用 objcopy 去 `__DATA,__mod_init_func`）；补 `Sm7675Scm.cpp`、`Sm7675RemoteProc.cpp`
  （来自 `kits/Sm7675Platform/remoteproc`，否则链接缺 `sm7675_scm_call`/`sm7675_remote_vote`）；对象移入 `__UNIXNU_EXEC`/`__UNIXNU_RW`；
  生成 `video-firmware.S`（`.section __UNIXNU_RO,__firmware` + `.incbin`）并进 archive / check_object / sources。
- `drivers/QcomIris/src/IrisMmu.c`：本地补 `#ifndef ArmSmmu4KDevice / #define ArmSmmu4KDevice 0`（本树 ArmSmmu4K kit 还没有这个常量）。

## 当前进度：编译/链接通过，卡在 prelink

- `archive-16-build-muyu-gop-legacy-27`（含 Iris 编译与固件对象）**通过**；XNU development 链接这次缺的两个符号
  （`sm7675_scm_call`、`sm7675_remote_vote`）补上 `Sm7675Scm.cpp`/`Sm7675RemoteProc.cpp` 后解决。
- 最新失败点：`prelink.log` — `ValueError: Unclassified native segment __UNIXNU_EXEC`
  （`kits/XnuPrelink/fileset_layout.py:145` 不认识新加的 `__UNIXNU_EXEC/RO/RW` 三个原生段；本树 XnuPrelink 与远端 main 都没有 `UNIXNU` 处理）。
  需要给 XnuPrelink 的分类/安置逻辑加上 `__UNIXNU_*`（uke 的 UniXNU 分支里有对应支持但不在公开 main 里），或把三个段改回并入 `__TEXT_EXEC/__DATA`（会重新挤 prelink 余量）。

## 2026-12-23 15:00–15:17：prelink 打通，Iris 固件在设备上自检通过

- `kits/XnuPrelink/fileset_layout.py`（reproduce/UniXNU 内，本地改动未提交）：`Layout.__init__` 识别 `__UNIXNU_EXEC/__UNIXNU_RO/__UNIXNU_RW`，
  按 `allocate()` 顺序给出 16 KiB 对齐区间并注册进 `roots`（emitter 据此发 LC_SEGMENT_64，prot 取原生段）。
- 构建通过：`kernel.macho` sha `9ceadefd…`；`segment_layout`：`__UNIXNU_EXEC` 0xfffffff00cc44000 size 0x20000、
  `__UNIXNU_RO` 0xfffffff00cc64000 size 0x23c000（含固件 ~2.33 MiB）、`__UNIXNU_RW` 0xfffffff00cea0000 size 0x2c000。
- `package/LegacyDisplayProbe27.cpp`：照 uke 的 `LegacyDisplayProbe.cpp` 在 `native_legacy_display_late_probe()` 的探针序列里加
  `extern "C" void uke_video_probe(void);` 与 `uke_video_probe();`（此前 `UkeVideoProbe` 从没被调用，首轮 p145 无任何 Iris 日志）。
- package145（无 probe 调用）/ package146（有）+ compose（gm174 菜单 + `uke-video=2 log-video=1` + autoreset 180）上机：
  - p145（`gpu-metal-package145-video-iris-ar180`）：boot 正常 181 s，无 Iris 日志（预期）；
  - p146（`gpu-metal-package146-video-iris2-ar180`，`logs/muyu-22fb6704`）30.6 s：
    `UKE Iris: staging firmware at 0x9899c000 span 0x800000` → `staged 15 firmware segments, authenticating PAS 9` →
    `[video] ... PROD_IRIS3_2P ...` → **`UKE Iris: PAS and HFI startup and shutdown passed`**（HFI 自检通过，mode=2 随后 publish VT）。
  - 但 105 s 起出现「崩溃风暴」（SpringBoard 30/296、spotlightknowledged、MobileSlideShowSpringBoard、devicerecoverytool 5 corpse）→
    launchd 117.26 s shutdown → 117.79 s MACH Reboot（uptime 117，早于 autoreset 180）。p143 首轮（无视频改动）也出现过同样的崩溃风暴，
    需再跑几轮判断是否为既有偶发。
