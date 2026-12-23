# WCN7850 WiFi port (Muyu / SM8635)

## Hardware identification

Muyu's wireless part is a **WCN7850 (`kiwi`) on PCIe0**, not the WCN6750 AHB used
by Uke:

- The recovery DT has the active node `/soc/qcom,cnss-kiwi@b0000000`
  (`compatible = "qcom,cnss-kiwi"`); there is no active qca6750 node.
- Recovery carries `/firmware/image/kiwi/{amss.bin,phy_ucode.elf,Data.msc,...}`
  (`amss.bin` is 7,458,880 bytes, `CI_WLAN.HMT.1.0-02352.5.1`).
- Mainline identifies PCIe0 endpoint `17cb:1107` (WCN7850) and its DTS uses the
  `qcom,wcn7850-pmu` supplies. The PCIe0 endpoint in the boot log is
  `1107:17cb` and the firmware reports `wcn7850 hw2.0`.

The port therefore uses the Sheng WCN7850/ath12k production stack, plus Uke's
launchd cache, owner trust, `/usr/libexec` union mount and supplicant mechanisms.

## Board-specific pieces

- **GPIO**: WLAN_EN = 35, WLAN_SW_CTRL = 34, PERST# = 33, CLKREQ# = 118,
  WGPO = 81. The TLMM window is 0x80000 bytes so GPIO 118 is reachable.
- **PCIe0**: GCC PCIe0 GDSC at 0x6b004, PHY GDSC at 0x6c000, both using
  `POLL_CFG_GDSCR` (CFG status is bit 16). On SM8635 the PHY collapse bit is
  **bit 1**, not SM8650's bit 3: `pcie_0_gdsc` uses collapse-mask bit 0 and
  `pcie_0_phy_gdsc` is overridden to bit 1 in the mainline SM8635 patch.
  TCSR clock request `TCSR_PCIE_0_CLKREF_EN` is at TCSR offset 0x31100
  (physical 0x1ff1100). The PHY sequence uses the SM8550 gen3x2 QMP tables.
- **Power**: S3E (SMPS3 PMIC E, 940 mV), L7B (1800 mV), L5B (1200 mV),
  S3B (976 mV), S2B (1316 mV), S1B (1864 mV), via RPMh ARC votes. PMK8550
  GPIO 3 is reused for the low-power sleep clock. Rails and the PMIC survey are
  logged as `[wifi-pmic]`/`[wifi-pon]`.
- **ADT**: `/chosen/mac-address-wifi0` and a top-level `wlan` node are injected
  by `scripts/make-muyu-adt.py` / `with_wifi_identity()` in
  `scripts/prepare-muyu-s0-observe.py`. The MAC is the FNV-1a value of
  `unique-chip-id`, so it is locally administered and stable per board.
- **DMA/SMMU**: `drivers/ShengUfs/NativeUfs.cpp` allocates a 96 MiB
  (wifi-dma-mib=48..128) physically contiguous DMA window at IOVA 0x10000000
  and a stage-1 SMMU context bank for stream 0x1401. It is created after DPU
  scanout setup and before WiFi starts.
- **Boot**: builtin boot args now include `wifi=5`; the board registers a weak
  `sheng_wifi_probe` in `LegacyDisplayProbe27.cpp` at bsd_autoconf. The worker
  waits up to 120 s for the addon firmware files.
- **Firmware**: `build-wifi-userspace.py` packages linux-firmware WCN7850
  `amss.bin`, `m3.bin`, `board-2.bin` under
  `/private/var/ngpu/firmware/ath12k/WCN7850/hw2.0`; hashes are pinned in
  `firmware/wcn7850/manifest.json`. The recovery stock `image/kiwi` set remains
  available if the generic BDF/RF needs to be replaced later.
- **Userspace**: the supplicant is built at the Ath12kWifi pin
  `b5c542ab11c9341020e7ce4a008fe51d8c6d308c`; its CDHash is embedded in the
  launchd cache. The cache gets an `org.unixnu.wifi.supplicant.plist` job and is
  trusted by a new owner module (category 0); the supplicant is category 5.
  The `xpc` cache is trusted, and `wifi-bin` is union-mounted over
  `/usr/libexec` by the WiFi launchd patch so `launchd_cache_loader` and
  `unixnu-wpa_supplicant` are both visible.
- **Sandbox fallback**: iPadOS 27's `wifid`/`wifip2pd` log
  `deny(1) iokit-open-service IO80211Interface` and then fall back to the
  `en0` Apple80211 ioctl path, which is the path this driver supports. Do **not**
  give this interface `NativeSandboxGrantProcess`: with the grant, `wifid`
  tries its (unsupported) `IO80211Interface` user client and stops issuing
  scans/joins. Uke's iPadOS code likewise omits the grant; its macOS
  `ShengEthernet` interface uses it because IONetworkingFamily provides the
  real IO80211 interface there.
- **Association event**: Uke's iPadOS 27 patch lets 540-byte Apple 802.11
  `KEV_IEEE80211_CLASS` events use an mbuf cluster (`MCLBYTES` + `m_getcl`);
  without it `kev_post_msg` returns `EMSGSIZE` (40) for the association-result
  event and userland never sees a completed join. The Muyu patch is
  `zzzzzzzzzzzzzzzzzzzzzzzzzz-muyu-wifi-association-event.patch`; WifiNet uses
  the 24A446 540-byte layout (the 548-byte macOS layout is selected only for
  `SHENG_WIFI_ETHERNET`).
- **Network plumbing**: `WifiNet` taps received and transmitted frames into
  `/dev/bpf` (`bpf_tap_in`/`bpf_tap_out`) and answers Apple80211
  `kRssiBounds` (106) with `{1,-127,0,-80}`, both required by 24A446's
  `wifid`/`configd` DHCP and gateway-ARP path. It publishes `/chosen/
  mac-address-wifi0` and sets the interface MAC to it.

## Build

The driver source is pinned in `feeds.toml` and compiled through
`scripts/build-ath12k-wifi.py`:

```sh
ATH12K_WIFI_DIR=/path/to/Ath12kWifi-b5c542a \
  ../.venv/bin/python scripts/build-wifi-userspace.py build/wifi-userspace ios27 \
    --firmware /path/to/wcn7850-firmware
./scripts/build-wifi-trust.py \
  --base build/owner-trust-icon-backlight-native-metal-only.bundle \
  --userspace build/wifi-userspace --cache build/icon-cache-wifi \
  --output build/owner-trust-wifi.bundle
../UniXNU/scripts/addon-add-dir.py build/gpuaddon-icon-backlight-native-metal-only.bin \
  build/gpuaddon-wifi.bin \
  wifi-bin build/wifi-userspace/bin etc/wifi build/wifi-userspace/etc/wifi \
  daemons build/wifi-userspace/daemons \
  firmware/ath12k/WCN7850/hw2.0 build/wifi-userspace/firmware \
  xpc build/icon-cache-wifi
```

Kernel build:

```sh
cd ../UniXNU
XNU_SOURCE_STORAGE_TABLES=userdata \
ATH12K_WIFI_DIR=/path/to/Ath12kWifi-b5c542a \
../.venv/bin/python ./unixnu build --os 27 -D ../UniXNU-muyu-gpu \
  ... \
  --local-module driver:Ath12kWifi=/path/to/Ath12kWifi-b5c542a kernel
```

The board includes `Ath12kWifi` in `board.toml`; supply the source either via
that local module or by fetching the `feeds.toml` pin.

## Device evidence

Cycle `wifi-wcn7850-3` (kernel `38fefcff…`, image `f86d6cc6…`):

- GDSC power = 3, PCIe0 link `ltssm=111`, endpoint `1107:17cb`, link in 13 ms.
- MHI/BHI mission mode; `amss.bin` 6,090,816 bytes, `board-2.bin` 2,431,968
  bytes, `m3.bin` 299,660 bytes; chip ID 0x2, board ID 0xff, firmware
  `WLAN.HMT...`; MSI SPI 141 attached.
- `wifi-net: en0 is up` with MAC `1e:e2:5c:80:3f:4f`; 101 channels
  (2g=14, 5g=27, 6g=60) reported.
- `wifid`/`airportd` ioctls returned six networks (LYQ20150721, CMCC-L577,
  TP-LINK_5G2_730C, XZY, teacherEnew, 5GLYQ20150721) and issued a password join:
  `wlan0: associated`, `wifi-net: join finished: module result 0`, link
  2442 MHz / -52 dBm.
- The `wifid`/`wifip2pd` sandbox denial is benign: it makes them take the
  Apple80211 ioctl path.
- Association result event: `wifi-net: join finished` and the SSID/BSSID/link
  events (`event 2/3/4 -> 0`); on the first run event 9 returned 40
  (`EMSGSIZE`), which the association-event patch addresses.

### Final cycle `wifi-wcn7850-6b` (kernel `7b2a01c2…`, image `185ef723…`)

The final image adds Uke's `kRssiBounds` reply and the 540-byte 24A446
association event; it is the configuration that completed the end-to-end path:

- `kRssiBounds` (type 106) now returns `0` (previously `102`), so `wifid` can
  auto-join negative-dBm networks.
- Scan results: 5 scans, 4 networks; password join completed;
  `wifi-net: event 9 bytes 540 -> 0`; link 2442 MHz, -56 dBm, 300 Mbps
  (MCS 15, NSS 2, 80 MHz).
- DHCP: `DHCPDISCOVER` -> `DHCPOFFER` -> `DHCPREQUEST` -> `DHCPACK`;
  `en0 address 192.168.1.136`, 24,634 packets in / 9,319 out by 291 s.
- The `wifid`/`wifip2pd`/`configd` `iokit-open-service IO80211Interface`
  denials remain; they are the fallback trigger and do not prevent DHCP once
  the interface is up and `/dev/bpf` receives the frames.
- No panic; the device returned to fastboot at 300 s and recovery decoded the
  log at `cycles/wifi-wcn7850-6b/logs/muyu-1fc5ec9d`.

### Repeat run `wifi-wcn7850-7` (same image, 300 s)

- Association completed at pLog 78.371 s (`event 9 bytes 540 -> 0`); DHCP ACK
  for `192.168.1.136` at 80.505 s; ARP, IPv4/IPv6 and routes were configured.
- At pLog 88.810 s a userland request sent `kDisassociate` (type 22):
  `wifi-net: leave`, `explicit link down`, `wlan0: deauthenticating ... Reason:
  3=DEAUTH_LEAVING`. The round did not rejoin within 300 s.
- The owner confirmed this was not a manual action. The driver/firmware stayed
  healthy (PCIe0 `17cb:1107`, MHI mission mode, GDSC power=3); no panic.
- This looks like boot-time connection-manager/network-selection timing rather
  than a WCN7850/ath12k failure. Next diagnostic: longer window and userland
  `wifid` logs around the local disassociate.

## Safari / WebKit attempt

Safari pages did not load because AMFI launch constraints killed the page
processes before they could run (`WebKit.WebContent`, `WebKit.GPU`,
`WebKit.Networking`, and the Safari helper XPCServices). This happens even
when WiFi/DHCP is healthy, so it is not a "wait longer" effect.

The missing Uke V4.9.5 piece is the SystemOS union root identity: the union
above `/` became rootvnode without `MNT_ROOTFS`. The Uke
`uke-systemos-root-identity` patch was ported to Muyu (commit `276e03e`). On
cycle `wifi-wcn7850-8` (image `d83a2953…`) it logged:

```text
MUYU SYSTEMOS ROOTFS: status=0 before=14809021 after=1480d021
```

However, that same boot repeatedly restarted SpringBoard before reaching the
desktop and launchd then rebooted to recovery (~171 s). The owner confirmed no
manual interaction; the change is not safe yet and was reverted in `b66f429`.
Safari therefore remains unverified. Re-applying this fix requires the
companion SystemOS/root-union/widget behavior to be understood first, or a
narrower WebKit launch-constraint fix.

### Rootfs plus application-identity result

The SpringBoard failure was narrowed to the persistent user Data:

- Fresh scratch Data with the rootfs fix reached the desktop and ran the full
  300 s without a SpringBoard corpse (image `f17476a5…`). The root identity
  patch itself is sound.
- Persistent Data with only the rootfs fix hit the SpringBoard restart loop.
  The persistent home screen launches `FitnessWidget`, which is absent on
  fresh Data.
- Merging the Uke application-identity set (`uke-files-volume-trace`,
  `uke-files-union-view`, `uke-widget-volume-paths`,
  `uke-widget-file-identity`, `uke-widget-app-volume`, plus
  `uke-vfs-union-below-walk` and `uke-root-union-shutdown`, commit `07ef2e9`)
  made the persistent Data boot reach the desktop with **zero SpringBoard
  corpses** (image `cdb3b58d…`, kernel `2a26c170…`, round
  `wifi-webkit-1-retry`). `FitnessWidget` still logs a GPU user-client sandbox
  denial, but the desktop stays up.
- On that round `MobileSafari` started at 193 s, but no WebContent launch was
  logged; at ~225 s `backboardd`/SpringBoard restarted and the system continued
  (no panic, no recovery reboot). Safari page loading therefore still needs a
  targeted user test. The candidate lives on branch `wifi-webkit`.

### WiFi early disconnect and delayed interface

Caller logging in `WifiNet` showed both the associate and the early
disassociate come from `wifid` (pid 50). Without a delay, `wifid` associated at
pLog 78.3 s and disassociated 10.4 s later; the interface had been up since
about pLog 31 s. Delaying en0 publication with `wifi-net-delay=180` moved the
interface up to pLog 150.4 s: `wifid` performed its startup disassociate at
150.6 s, associated at 154.5 s, joined at 154.9 s, received DHCP
`192.168.1.136` at 157.1 s, and sent no further disassociate through the
300 s round.

The combined candidate (`wifi-webkit-3`, kernel `2a60b85f…`, image
`de4e740d…`) also fixed the Safari block:

```text
[ 178.403] MobileSafari[350]
[ 181.584] WebContentExtension.appex/com.apple.WebKit.WebContent[367]
```

There was no `Launch Constraint Violation (enforcing)` and no SpringBoard
corpse. MobileSafari and WebContent start, but actual page-content delivery
still needs the owner's confirmation. The 180 s interface delay is a
workaround for the boot-time `wifid` race, not its root cause. The known
~27 s early boot hang still occurs intermittently; two rounds were retried
before the stable run.

### Working 300 s configuration and later PAC blocker

Two display/GPU experiments were rejected:

- `sheng-gpu-wc=0` together with the Uke exact-scanout arguments rendered no
  UI (stuck at the Apple logo).
- `wc=1` with or without those arguments produced Adreno preemption-switch
  recoveries (`reason=2`); in `wifi-webkit-5` eight recoveries led to
  `backboardd` SIGBUS and repeated SpringBoard/backboardd restarts.
- `sheng-gpu-preempt=0` avoided Adreno recoveries but SpringBoard itself hit
  `Corpse failure, too many` within ~160 s.

The 300 s working combination is the **pre-Uke display configuration**, no
`kBeaconScanCache` (type 390) change, `sheng-gpu-wc=0`, `sheng-gpu-preempt=2`,
`sheng-gpu-dcvs=1`, `sheng-vsync=60`, the rootfs/application-identity patches,
and the 180 s WiFi interface delay. Round `wifi-webkit-8` (300 s) logged:

- `NativeAdreno recovery`: **0**
- `backboardd` / `SpringBoard` corpses: **0**
- `IOMFB swap_wait_gated`: **0**
- `SYSTEMOS ROOTFS: status=0`
- DHCP `192.168.1.136`; traffic reached 481,755 packets in over 300 s
- `MobileSafari`, `com.apple.WebKit.Networking`, `com.apple.WebKit.GPU` and
  `WebContent` all active; the owner confirmed the network connected and a web
  page opened.

The type-390/beacon-cache implementation fixed the Settings scan-cache error
(`Get beacon cache failed` disappeared) but every image carrying it developed
GUI restart loops; it was reverted. WiFi autojoin and Safari page loading do
not require type 390 in this configuration. The 600 s version
`wifi-webkit-8-600` is built from the same kernel/addon.

Subsequent boots exposed a blocker that is not visible in the 300 s window:

- `wifi-webkit-8-600` (same kernel/addon as image8 except autoreset) stayed at
  the Apple logo. Live USB syslog showed SpringBoard and backboardd alive, but
  `chronod` repeatedly died. Kernel log:
  `pac_exception_triage: process chronod hit a pac violation`,
  `[chronod: killed] exiting with signal 9`. `chronod`-time log had no
  Adreno/IOMFB faults.
- `wifi-webkit-9` disabled `com.apple.chronod`: `chronod` disappeared, but
  swiping from lock screen to the desktop made SpringBoard hit
  `pac_exception_triage ... subcode=0xd65f0fff` (a PAC-signed return) and
  restart. `appstored` and `storekitd` were also PAC-looping. Kernel counts:
  Adreno=0, backboardd Corpse=0, IOMFB=0, SpringBoard Corpse=2, PAC=48.
- `wifi-webkit-10` also removed `-disable_aslr`; it never enumerated USB and
  ended with SpringBoard Corpse=17 and PAC=39, so removing `-disable_aslr` is
  not the fix.

The remaining failure is therefore in the **arm64e userland pointer-auth
path** (SpringBoard/chronod/App Store services), not WiFi, rootfs identity,
display scanout, or Adreno. Uke's normal configuration has
`CONFIG_XNU_OWNER_BOOT_MANIFEST=y` while Muyu's GPU config has it off; this is
the leading untested prerequisite for the SystemOS rootfs fix. A config edit
was attempted, but the incremental build retained the old kernel hash and had
no `.owner-boot-manifest-mode` stamp, so the change was not actually built and
was reverted for this handoff.

## Open checks

- Confirm whether the stock `board-2.bin` (linux-firmware) is sufficient for
  all RF channels; the recovery `image/kiwi` firmware is the fallback.
- The driver source is still supplied through `ATH12K_WIFI_DIR` on the build
  command line; commit the feed fetch/lock to make it self-contained.
- The early-connect -> DHCP -> userland-disassociate sequence in the repeat
  round needs a userland-side explanation before the WiFi result is called
  long-term stable.
- Rebuild from a clean XNU configuration with
  `CONFIG_XNU_OWNER_BOOT_MANIFEST=y` and verify the owner manifest compile
  macro/stamp before testing; investigate the arm64e PAC failures in
  SpringBoard, chronod, appstored and storekitd.
- Confirm long-term stability beyond 300 s and display sleep/wake once the PAC
  blocker is fixed.
- Settings' scan-cache list still needs a safe `kBeaconScanCache` (type 390)
  implementation if manual network selection is required; autojoin and Safari
  networking already work without it.
- Explain the boot-time `wifid` disassociate and, if possible, replace the
  180 s interface delay with an event/readiness wait.
