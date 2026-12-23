#!/usr/bin/env python3
"""Stage the native supplicant and its launchd job for the existing Data addon.

ios27: the job joins the launchd cache (the runtime merges daemons/). macos27: the job is a plist of /Library/LaunchDaemons
(daemons_prefix in the report), which launchd loads itself, and the supplicant runs from /private/var/ngpu/bin."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("target", choices=("ios27", "macos27"))
parser.add_argument("--firmware", type=Path, default=root / ".cache/firmware/wcn7850")
parser.add_argument("--binary", type=Path,
                    help="use this already-built signed supplicant instead of building it with the component tool")
parser.add_argument("--expect-cdhash")
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
(out / "report.json").unlink(missing_ok=True)
component = Path(os.environ.get("ATH12K_WIFI_DIR") or root / "drivers/Ath12kWifi")
firmware_prefix = re.search(r'^#define SHENG_WIFI_FIRMWARE_PREFIX "([^"]+)"$',
    (root / "package/WifiFirmware.h").read_text(), re.M).group(1)


def embedded_cdhash(path):
    """Verify every signed page and special blob, then compute the CDHash.

    The host's /usr/bin/codesign may be the XNU no-op shim; its success is not
    evidence of signature verification, so validate the embedded data directly.
    """
    data = path.read_bytes()
    magic = struct.unpack_from('<I', data, 0)[0]
    if magic not in (0xfeedfacf, 0xfeedface):
        raise SystemExit('not a Mach-O: ' + str(path))
    ncmds = struct.unpack_from('<I', data, 16)[0]
    offset, signature = 32, None
    for _ in range(ncmds):
        command, size = struct.unpack_from('<II', data, offset)
        if command == 0x1d:  # LC_CODE_SIGNATURE
            sig_offset, sig_size = struct.unpack_from('<II', data, offset + 8)
            signature = data[sig_offset:sig_offset + sig_size]
            break
        offset += size
    if not signature:
        raise SystemExit('the supplicant carries no code signature')
    blob_magic, blob_length, count = struct.unpack_from('>III', signature, 0)
    if blob_magic != 0xfade0cc0 or blob_length > len(signature) or count > 32:
        raise SystemExit('unexpected embedded signature container')
    signature = signature[:blob_length]
    for index in range(count):
        slot, slot_offset = struct.unpack_from('>II', signature, 12 + index * 8)
        if slot != 0:
            continue
        directory = signature[slot_offset:]
        length = struct.unpack_from('>I', directory, 4)[0]
        directory = directory[:length]
        limit = struct.unpack_from('>I', directory, 32)[0]
        if limit != sig_offset:
            raise SystemExit('Mach-O signature does not cover the full pre-signature image')
        spec = importlib.util.spec_from_file_location('cache_signatures', root / 'scripts/build-icon-service-cache.py')
        if not spec:
            raise SystemExit('no icon-cache signature verifier')
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        return verifier.verify_signature(data[:limit], signature)
    raise SystemExit('no CodeDirectory blob in the signature')
firmware_source = args.firmware
firmware_identity = json.loads((root / "firmware/wcn7850/manifest.json").read_text())
firmware_manifest = firmware_identity["files"]
if not {'amss.bin', 'm3.bin', 'board-2.bin'} <= firmware_manifest.keys():
    raise SystemExit("missing required WCN7850 firmware inputs")
shutil.rmtree(out / 'firmware', ignore_errors=True)
(out / 'firmware').mkdir()
for name, expected in firmware_manifest.items():
    if name not in ('amss.bin', 'amss2.bin', 'm3.bin', 'board-2.bin'):
        raise SystemExit("unsupported WCN7850 firmware name")
    source = firmware_source / name
    if source.is_file():
        data = source.read_bytes()
    else:
        url = (firmware_identity['repository'].rstrip('/') + '/-/raw/' + firmware_identity['revision']
               + '/' + firmware_identity['directory'].strip('/') + '/' + name)
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
    if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
        raise SystemExit("WCN7850 firmware differs from manifest: " + name)
    if not source.is_file():
        source.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=source.parent, prefix=name + '.', delete=False) as cache:
            temporary = Path(cache.name)
            cache.write(data)
        try:
            os.replace(temporary, source)
        finally:
            temporary.unlink(missing_ok=True)
    (out / 'firmware' / name).write_bytes(data)
# Unattended testing only: UNIXNU_WIFI_JOIN names a local file (network name on the first line, key on the second) that goes to the
# firmware directory as join.txt; with the kernel argument wifi-aj=1 the board joins that network by itself (WifiNet.cpp autoJoin).
# Never set for a release: the file holds a network key.
join = os.environ.get("UNIXNU_WIFI_JOIN")
if join:
    (out / 'firmware' / 'join.txt').write_bytes(Path(join).read_bytes())
macos = args.target == "macos27"
supplicant_target = "macos" if macos else "ios"
if args.binary:
    signed_source = args.binary
else:
    subprocess.run([sys.executable, component / "tools/build-supplicant.py", "--target", supplicant_target], check=True)
    signed_source = component / f"out/wpa-{supplicant_target}/bin/wpa_supplicant"
for name in ("bin", "etc/wifi", "daemons"):
    (out / name).mkdir(parents=True, exist_ok=True)
binary = out / "bin/unixnu-wpa_supplicant"
shutil.copy2(signed_source, binary)
binary.chmod(0o755)
entitlements = out / "entitlements.plist"
# iOS puts a daemon without this entitlement in a container; macOS has no containers for root daemons.
entitlements.write_bytes(plistlib.dumps({} if macos else {"com.apple.private.security.no-container": True}))
subprocess.run(["codesign", "--force", "--sign", "-", "--pagesize", "4096", "--identifier",
    "org.unixnu.wifi.supplicant", "--entitlements", entitlements, binary], check=True)
subprocess.run(["codesign", "--verify", "--strict", binary], check=True)
detail = subprocess.run(["codesign", "--display", "--verbose=4", binary], check=True,
                        capture_output=True, text=True).stderr
match = re.search(r"^CDHash=([0-9a-f]{40})$", detail, re.M)
if not match: raise SystemExit("signed supplicant has no CDHash")
cdhash = embedded_cdhash(binary)
if args.expect_cdhash and cdhash != args.expect_cdhash:
    raise SystemExit("supplicant CDHash differs from the build: " + cdhash)
if cdhash != match[1]:
    raise SystemExit("codesign CDHash and embedded CodeDirectory differ")
(out / "etc/wifi/wpa_supplicant.conf").write_text("# Networks arrive from the native Wi-Fi control channel.\nap_scan=1\n")
job = {"Label": "org.unixnu.wifi.supplicant", "ProgramArguments": [
    "/private/var/ngpu/bin/unixnu-wpa_supplicant" if macos else "/usr/libexec/unixnu-wpa_supplicant", "-Dsheng", "-ien0",
    "-c/private/var/ngpu/etc/wifi/wpa_supplicant.conf", "-q", "-s"],
    "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 3, "UserName": "root",
    "Umask": 0o77, "ProcessType": "Interactive"}
# -s: warnings and errors go to syslog, so logd keeps them in its bounded store; no log file grows on Data.
(out / "daemons/org.unixnu.wifi.supplicant.plist").write_bytes(plistlib.dumps(job))
files = [path for name in ("bin", "etc/wifi", "daemons", "firmware") for path in sorted((out / name).rglob("*")) if path.is_file()]
component_report = (component / f"out/wpa-{supplicant_target}/report.json")
(out / "report.json").write_text(json.dumps({"built": True, "target": args.target,
    "cdhash": cdhash, "identifier": "org.unixnu.wifi.supplicant",
    "bytes": binary.stat().st_size, "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
    "embedded_signature_pages_verified": True,
    "hardware_verified": False, "firmware_prefix": firmware_prefix,
    "daemons_prefix": "Library/LaunchDaemons" if macos else "daemons",
    "files": {str(path.relative_to(out)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
    "supplicant": json.loads(component_report.read_text()) if component_report.is_file() else None}, indent=2) + "\n")
print(f"staged signed native Wi-Fi service: {out}; CDHash {cdhash}")
