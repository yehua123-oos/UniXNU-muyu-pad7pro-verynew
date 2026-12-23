# AGENTS.md — 本仓库协作规则

本文件面向任何接手本公开仓库的 AI / 协作者。开始工作前按顺序读完本文与
[`BUILD.md`](BUILD.md)、[`docs/HANDOFF-2026-12-23.md`](docs/HANDOFF-2026-12-23.md)、
[`porting.toml`](porting.toml)。违反 §3 / §4 视为错误，不是风格问题。

## 0. 这是什么仓库

小米平板 7 Pro（`muyu`，SM8635 / 骁龙 8s Gen 3）运行 **UniXNU + iPadOS 27.0.1
(24A446)** 的公开设备源码仓库，格式 2 `board.toml`。17 线（iPadOS 17.7.11 /
21H461）只作为归档标签 `line-ipados-17` 保留。

| 项 | 值 |
| --- | --- |
| 主线配置 | `configs/muyu-gpu_defconfig`（`board.toml [kernel].defconfig`） |
| 主线补丁层 | `arch:patches/xnu/series` → `soc:patches/xnu-12377/series` → `os:patches/xnu/series` → `device:patches/xnu-27/series` |
| 内核基线 | `unixnu.lock` 中 `xnu = ac9718fb1af618d5ce8678d0dc6e8a58f252216f` |
| 内存窗口 | `payload.adt.owned_memory_size = 0x180000000`（6 GiB） |
| 上机方式 | `fastboot boot` RAM 启动，不写分区 |
| 日志通道 | SHLOG 在 `unixnu` 分区尾 32 MiB；运行期 syslog 走 `usbmuxd` → `lockdownd` → `com.apple.syslog_relay` |
| 当前主要阻塞 | 无音频输出设备导致 `AudioQueue` 启动失败 `-66681`，视频停在 1 帧 |

不要再使用 2026-10-28 旧规则里的 `$HOME/pad7pro-xnu` 路径、`fastboot flash`
入口、`tools/muyu-flash-mode.sh` 唯一入口或已移除的 USB CDC / pstore 日志通道。

## 1. 先读什么（按顺序）

1. `BUILD.md` —— 本主线的真实工具链、构建、上机、日志读取命令
2. `docs/HANDOFF-2026-12-23.md` —— 最新交接（原生 PAC、6 GiB 窗口、Iris p149/p150、SHLOG 分区）
3. `porting.toml` —— 15 个区域的现状、证据、限制与下一步
4. `docs/ABANDONED-CHANNELS.md` —— 已删除通道的测量数据，避免重造

历史 `STATUS.md`、`docs/HANDOFF-2026-11-*.md` 中的 "blocked on dyld's slide"、
"GPU paused" 等结论已过时，不得照抄。

## 2. 官方优先

官方网站 <https://unixnu.com> 与 <https://github.com/UniXNU/UniXNU> 是主体；
本仓库是实现与证据补充，不是替代。

1. **先查后写**：实现驱动/机制前先在官网与官方仓库（含 `/reference/components`
   规范 ID）查是否已有实现；有则接入或移植，没有才自己写，并写明查过什么。
2. **用规范名**：`ShengUfs` / `GopFramebuffer` / `AppleKeyStoreState` / `Adreno740`
   / `AdrenoMetal` / `QcomIris` / `Ath12kWifi`。`NativeUfs` / `NativeKeyStoreEvents`
   等只是历史别名。
3. **改动落在补丁/组件层**：优先 `patches/xnu-27/series`、组件 pin、`board.toml`、
   板级 `package/`，不要整目录复制上游文件后原地改。
4. **27 线与 17 线补丁隔离**：`patches/xnu-27/` 和 `patches/xnu/` 不可混放；
   27 线的 `series` 必须与目录内 `.patch` 精确一一对应（CI 会校验）。
5. **冲突以官方为准**：本地行为与官方冲突时先在 `porting.toml` 记录差异与理由，
   不允许静默偏离。

## 3. 公开仓库合规

- **禁止提交**：个人用户名、本机绝对路径（如 `/Users/<name>`、`C:\Users\<name>`）、
  设备序列号、凭据、会话记录、私有固件二进制、iPadOS 根镜像、trust cache 二进制。
  占位符统一用 `$HOME`、`$TEMP`、`<device-serial>`。
- **新增非 Markdown 文件**（脚本、固件清单、JSON 证据等）必须在 `porting.toml`
  对应区域的 `paths` 中登记，并在同一提交更新该区域的 `findings` 或 `evidence`，
  否则 `Device documentation` CI 会报 `add its owner area and paths to porting.toml`。
- `board.toml`、`feeds.toml`、`unixnu.lock` 的改动需同步 `unixnu.lock` pin 与
  `porting.toml` 证据；不要留下 7 位短 SHA，验证证据的 `revision` 必须是 40 位。
- 提交前本地运行：
  ```bash
  python3 scripts/audit-27-config.py
  python3 ../UniXNU/scripts/porting-record.py check --device .
  ```

## 4. 上机与安全硬约束

1. **只用 `fastboot boot` RAM 启动**，不手敲 `fastboot flash boot` /
   `fastboot flash vendor_boot` / `fastboot flash recovery` / `fastboot reboot`。
   定时轮次用 `--autoreset 180|300|600`。
2. **`fastboot getvar` 不要接 `head` / `grep -m1`** —— SIGPIPE 会让设备端
   fastboot 服务卡死，只能强制关机重进。先 `fastboot getvar all > /tmp/fb.txt 2>&1`
   再检索。
3. **充电必须用墙充（5 V / 2 A+）**；电脑 USB 500 mA 会让设备陷入充电图标↔启动死循环。
4. **注意发热**：本 port 无 thermal zone、无 DVFS、`wdt=-1`，长时间测试需间歇监控，
   不要无人值守地挂着。
5. **不要锁回 bootloader**（`fastboot flashing lock`），不要在设备 UI 中点抹掉/还原。
6. **SHLOG 在 `unixnu` 分区尾 32 MiB**（不是 `userdata` 尾）；`adb exec-out dd`
   在 recovery 刚起时偶发 0 字节，重试即可。
7. **测试镜像必须走 `compose-muyu-v0-uefi.py` + 轮次 `compose*.py`**，保留
   `muyu-root-partition=unixnu`；旧 `postprocess-log-boot.py` 会删掉该 token，
   导致约 98 s 复位、无 USB 枚举、无 SHLOG。
8. **不要删 `UniXNU/out/ipsw`** —— IPSW 解包缓存（kernelcache 与根镜像）需联网才能恢复。
9. **删任何东西前先确认不是唯一副本**；本地未提交改动、交接文档、设备固件都可能是唯一副本。
10. **结论要带证据**：SHA-256、秒数、计数器与复现命令，不写"应该/可能"。

## 5. 当前下一步（2026-12-23）

1. 音频输出设备 bring-up，使 `AudioQueue` 能启动，解除视频停帧；
2. 反汇编两处 `MUYU PACFAIL` 违例点，确认是未签名指针还是 key slot 不一致；
3. 观察 UEFI 最终内存图，决定是否扩展 6 GiB 窗口外的 outside memory 表；
4. 补齐 p134 精确源码的可复现构建记录（当前 `main` 比 p134 新 29 个提交）。
