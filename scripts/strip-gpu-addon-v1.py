#!/usr/bin/env python3
"""Remove the retired AdrenoMetal V1 plugin files from a GPU addon and its owner trust bundle.

The V1 plugin is `addons/NativeAdrenoMetal.bundle/` (binary, libvulkan_freedreno.dylib, gpu-build.json,
Info.plist, CodeResources), `addons/NativeAdrenoMetal.publish` and `addons/NativeAdrenoMetal.primelist`.
The active NativeMetal V2 bundle is `addons/NativeAdrenoMetalV2.bundle/` plus `addons/NativeAdrenoShaderCacheWorker`.

Addon layout (make-gpu-addon.py): "NGPUADD2", u32 count, u32 0, u64 total bytes, then per file
u32 path bytes (with NUL), u32 mode, u64 size, u64 compressed size, padded path, padded zlib stream.

Trust bundle (DarwinBoot ValidTrustCaches): u32 count, count u32 module starts, then modules of
(u32 version=2, 16-byte identity, u32 entry count, entries of 20-byte cdhash + 4 flag bytes).
A trust module whose entries include a removed executable's cdhash is dropped with it.
"""
import argparse
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

V1_PREFIXES = (
    'addons/NativeAdrenoMetal.bundle/',
    'addons/NativeAdrenoMetal.publish',
    'addons/NativeAdrenoMetal.primelist',
)


def entries(data):
    if data[:8] != b'NGPUADD2':
        raise SystemExit('not an NGPUADD2 addon')
    count, zero, total = struct.unpack_from('<IIQ', data, 8)
    if zero != 0 or total != len(data):
        raise SystemExit('unexpected addon header')
    offset = 24
    out = []
    for _ in range(count):
        pathlen, mode, size, csize = struct.unpack_from('<IIQQ', data, offset)
        start = offset
        offset += 24
        name = data[offset:offset + pathlen].split(b'\0')[0].decode()
        offset += (pathlen + 7) & ~7
        compressed = data[offset:offset + csize]
        offset += (csize + 7) & ~7
        raw = data[start:offset]
        if len(zlib.decompress(compressed)) != size:
            raise SystemExit(f'size mismatch for {name}')
        out.append((name, raw, mode, compressed))
    if offset != len(data):
        raise SystemExit('trailing addon bytes')
    return out


def cdhash_of(data):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'file'
        path.write_bytes(data)
        path.chmod(0o755)
        result = subprocess.run(['codesign', '-d', '--verbose=4', str(path)], capture_output=True, text=True)
        for line in result.stderr.splitlines():
            if line.startswith('CDHash='):
                return bytes.fromhex(line.split('=', 1)[1])
    raise SystemExit('no CDHash for a removed executable')


def modules_of(data):
    count = struct.unpack_from('<I', data)[0]
    if not 0 < count <= 128:
        raise SystemExit('bad trust module count')
    starts = list(struct.unpack_from(f'<{count}I', data, 4)) + [len(data)]
    modules = [data[starts[i]:starts[i + 1]] for i in range(count)]
    for module in modules:
        version, _, entries_count = struct.unpack_from('<I16sI', module)
        if version != 2 or len(module) != 24 + entries_count * 24:
            raise SystemExit('unexpected trust module shape')
    return modules


def module_hashes(module):
    count = struct.unpack_from('<I', module, 20)[0]
    return {module[24 + 24 * i:24 + 24 * i + 20] for i in range(count)}


def valid_bundle(data):
    count = struct.unpack_from('<I', data)[0]
    if not 0 < count <= 128:
        return False
    for index in range(count):
        start = struct.unpack_from('<I', data, 4 + 4 * index)[0]
        end = struct.unpack_from('<I', data, 8 + 4 * index)[0] if index + 1 < count else len(data)
        if start < 4 + 4 * count or start & 3 or end > len(data) or end - start < 24 or \
                struct.unpack_from('<I', data, start)[0] != 2:
            return False
        entries_count = struct.unpack_from('<I', data, start + 20)[0]
        if end - start != 24 + entries_count * 24:
            return False
        for entry in range(entries_count):
            at = start + 24 + entry * 24
            if not 1 <= data[at + 20] <= 4 or (entry and data[at - 24:at - 4] >= data[at:at + 20]):
                return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--addon-in', type=Path, required=True)
    parser.add_argument('--trust-in', type=Path, required=True)
    parser.add_argument('--addon-out', type=Path, required=True)
    parser.add_argument('--trust-out', type=Path, required=True)
    args = parser.parse_args()

    parsed = entries(args.addon_in.read_bytes())
    keep, drop = [], []
    for item in parsed:
        (drop if item[0].startswith(V1_PREFIXES) else keep).append(item)
    if not drop:
        raise SystemExit('the addon has no AdrenoMetal V1 entries to remove')
    removed_hashes = set()
    for name, _, _, compressed in drop:
        data = zlib.decompress(compressed)
        if data[:4] in (b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe'):
            removed_hashes.add(cdhash_of(data))
    if not removed_hashes:
        raise SystemExit('no removed executable cdhash')

    body = b''.join(item[1] for item in keep)
    out_addon = struct.pack('<8sIIQ', b'NGPUADD2', len(keep), 0, 24 + len(body)) + body
    if [item[0] for item in entries(out_addon)] != [item[0] for item in keep]:
        raise SystemExit('new addon did not round-trip')

    modules = modules_of(args.trust_in.read_bytes())
    kept_modules = [m for m in modules if not (module_hashes(m) & removed_hashes)]
    if len(kept_modules) == len(modules):
        raise SystemExit('no trust module matched the removed cdhashes')
    cursor, starts = 4 + 4 * len(kept_modules), []
    for module in kept_modules:
        starts.append(cursor)
        cursor += len(module)
    out_trust = struct.pack(f'<{len(kept_modules) + 1}I', len(kept_modules), *starts) + b''.join(kept_modules)
    if not valid_bundle(out_trust):
        raise SystemExit('new trust bundle fails the loader shape checks')

    args.addon_out.write_bytes(out_addon)
    args.trust_out.write_bytes(out_trust)
    print(f'addon entries {len(parsed)} -> {len(keep)}; removed:')
    for name, _, _, _ in drop:
        print('  -', name)
    print(f'trust modules {len(modules)} -> {len(kept_modules)}')
    print(f'addon {args.addon_out} {len(out_addon)} bytes')
    print(f'trust {args.trust_out} {len(out_trust)} bytes')


if __name__ == '__main__':
    main()
