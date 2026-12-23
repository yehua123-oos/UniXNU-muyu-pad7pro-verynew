#!/usr/bin/env python3
"""Package a verified S0 or M6-F diagnostic kernel over the pinned M6E rollback image."""
import argparse
import json
from pathlib import Path
import runpy
import struct
import tempfile
import tomllib


SCRIPTS = Path(__file__).resolve().parent
BASE_BOOT = 'smp-s0-base-m6e-48787710953.img'
OUTPUT_BOOT = 'smp-s0-stages-24A446.img'
TOUCH_REQUEST_BOOT = 'm6f-touch-frame-24A446.img'
BOOT_SHA = '1e3fcbd02b5fad5fa88208a2b18817e3b0319edd9553cbe8755591d8970836c9'
PAYLOAD_SHA = 'df58dd124086696468a2b04fbd975c71c8258339568acb7e1fe8518e89271210'
KERNEL_SHA = 'fc95622c6f0c6592bac1b6447f026b478bc0a4a901209f8324cd0b43b30b62ec'
UEFI_SHA = '1e8b2df8ead7ddf28b410e36728b04070bc372aa46e9a01f7036f8869dfa79ef'
SEED_SHA = '7c5ba7883e75a8165d88d673ecaf351df1ad55a6a772689ad3d0de2045128a6a'
GOP_REF = '2848d67262707487eabdfc2eca4a84da49348bd2'
ARG = 'muyu-s0-diag=1'


def load(name):
    return runpy.run_path(str(SCRIPTS / name))


def s0_menu(raw, persistent=False):
    menu = tomllib.loads(raw.decode('utf-8'))
    if menu.get('boot') != {'default': 'xnu-console', 'timeout': 0}:
        raise ValueError('Expected the default M6E console entry')
    console, = [entry for entry in menu['entry'] if entry['id'] == menu['boot']['default']]
    if (console['type'], console['path'], console['initrd']) != (
            'xnu', 'Payloads/kernel.macho', 'Payloads/scratch-data.img'):
        raise ValueError('Unexpected S0 kernel or Data seed path')
    persist = 'sheng-data-persist=2' if persistent else 'sheng-data-persist=0'
    required = {'sheng-smp=0', 'armcpu-spi-ipi=0', persist, 'sheng-log=0',
                'native-ufs-root=1', 'native-ufs-allow-unverified=0', 'muyu-root-partition=unixnu'}
    console_required = {'muyu-panic-console=1', 'muyu-touch-drv=1', 'muyu-touch-latency=1'}
    forbidden = {'smp', 'armcpu-self-ipi', 'armcpu-diagnostics', 'muyu-logo-status', ARG.split('=')[0]}
    for entry in menu['entry']:
        if entry['type'] != 'xnu':
            continue
        tokens = entry['args'].split()
        if persistent:
            tokens = [persist if t == 'sheng-data-persist=0' else t for t in tokens]
        keys = [token.split('=', 1)[0] for token in tokens]
        if forbidden.intersection(keys) or len(set(keys)) != len(keys):
            raise ValueError('Unexpected or ambiguous CPU/diagnostic arguments')
        required_for_entry = required | console_required if entry is console else required
        if not required_for_entry <= set(tokens):
            raise ValueError('Unexpected single-core or M6E boot configuration')
    # 2026-12-17: the AKS service only exists after KeyStoreProbe/AppleKeyStoreState are
    # wired into the 27-line build.  Set the no-passcode MobileKeyBag state and let
    # the owned AppleKeyStore publish on every menu entry (was only a manual
    # postprocess boot arg on gm77/gm78).
    for entry in menu['entry']:
        if entry['type'] != 'xnu':
            continue
        tokens = [t for t in entry['args'].split()
                  if t not in ('-v', '-bravearktextconsole')
                  and not t.startswith(('sheng-aks-sls=', 'offline-key-events='))]
        tokens += ['sheng-aks-sls=3', 'offline-key-events=1']
        if persistent:
            tokens = [persist if t == 'sheng-data-persist=0' else t for t in tokens]
        new = ' '.join(tokens)
        if len(new.encode('utf-8')) > 1000:
            raise ValueError('AKS boot arguments exceed the 1000-byte limit')
        old_assignment = ('args = ' + json.dumps(entry['args'])).encode('utf-8')
        if raw.count(old_assignment) != 1:
            raise ValueError('Expected one unambiguous xnu boot argument assignment')
        raw = raw.replace(old_assignment, ('args = ' + json.dumps(new)).encode('utf-8'), 1)
        entry['args'] = new
    flags = console['args']
    updated_flags = flags + ' ' + ARG
    if len(updated_flags.encode('utf-8')) > 1000:
        raise ValueError('S0 boot arguments exceed the 1000-byte limit')
    assignment = ('args = ' + json.dumps(flags)).encode('utf-8')
    if raw.count(assignment) != 1:
        raise ValueError('Expected one unambiguous default boot argument assignment')
    updated = raw.replace(assignment, ('args = ' + json.dumps(updated_flags)).encode('utf-8'), 1)
    console['args'] = updated_flags
    if tomllib.loads(updated.decode('utf-8')) != menu:
        raise ValueError('The menu change is not limited to the S0 switch')
    return updated, updated_flags


def check_inventory(fat, files):
    directories = {'': {'EFI'}, 'EFI': {'UniXNU'}, 'EFI/UniXNU': {'Payloads', 'unixnu.toml'},
                   'EFI/UniXNU/Payloads': {name.rsplit('/', 1)[1] for name in files
                                           if name.startswith('EFI/UniXNU/Payloads/')}}
    for path, expected in directories.items():
        cluster = fat.find(path)['cluster'] if path else fat.root_cluster
        entries = fat.entries(cluster)
        actual = {name for name, entry in entries.items() if name not in ('.', '..')
                  and not entry['attributes'] & 0x08}
        if actual != expected:
            raise ValueError(f'Unexpected FAT contents in {path or "/"}')
        for name in actual:
            full = f'{path}/{name}' if path else name
            if bool(entries[name]['attributes'] & 0x10) != (full in directories):
                raise ValueError(f'Unexpected FAT entry type: {full}')


def verified_kernel(work, verifier, sha, *, touch_request_trace=False):
    folder = work / 'kernel'
    linked = folder / 'kernel.macho'
    report = verifier['verify'](linked, json.loads((folder / 'kernel.json').read_bytes()),
                                json.loads((folder / 'gop-build-report.json').read_bytes()))
    exported = json.loads((folder / 'muyu-logo-verification.json').read_bytes())
    if (report['gop_revision'] != GOP_REF
            or any(exported.get(key) != value for key, value in report.items())):
        raise ValueError('CI report does not match the verified kernel and pinned GOP revision')
    trace = report.get('muyu_touch27', {})
    if touch_request_trace:
        if trace.get('touch_request_trace') != verifier['TOUCH_REQUEST_TRACE'] or 'lift_trace' in trace:
            raise ValueError('The linked kernel has no verified M6-F touch and display request timelines')
    elif trace.get('lift_trace') != 'bounded-queue-and-display-milestones' or 'touch_request_trace' in trace:
        raise ValueError('The linked kernel has no verified legacy S0 lift timeline; M6-F requires --touch-request-trace')
    kernel = linked.read_bytes()
    if sha(kernel) != report['kernel_sha256']:
        raise ValueError('Linked kernel changed during verification')
    probe = verifier['verify_s0_cpu_probe'](kernel)
    if not probe or probe != exported.get('muyu_s0_cpu_probe'):
        raise ValueError('CI report does not verify the linked S0 CPU probe')
    return kernel, probe


def write_payload(fat, original, files, changed, path, fat_type, reformat):
    fits = True
    for name in changed:
        entry = fat.find(name)
        if not entry or len(files[name]) > len(fat.chain(entry['cluster'])) * fat.cluster_bytes:
            fits = False
            break
    if fits:
        for name in changed:
            fat.write_file(name, files[name])
        with path.open('xb') as stream:
            stream.write(fat.data)
        mode = 'same-fat-layout'
    else:
        # The pinned kernel chain has no spare cluster. Rebuild only the FAT
        # container if the compiled diagnostic does not fit its allocation.
        reformat(path, files, len(original))
        mode = 'rebuilt-fat-layout'
    checked = fat_type(path)
    check_inventory(checked, files)
    if any(checked.read_file(name) != data for name, data in files.items()):
        raise ValueError('Packed S0 files differ from the verified inputs')
    packed = bytes(checked.data)
    if mode == 'same-fat-layout':
        for name, data in changed.items():
            checked.write_file(name, data)
        if checked.data != original:
            raise ValueError('Unexpected FAT change outside the kernel, integrity record and menu')
    return packed, mode


def with_gmu_memory(data):
    """Add the board's GMU payload pool to an existing ADT's /device-tree."""
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    properties = {'reg': struct.pack('<QQ', 0xC8000000, 0x02000000)}
    existing = [child for child in root.children if child.name == 'gmu-memory']
    if existing:
        actual = {prop.name: prop.value for prop in existing[0].properties if prop.name != 'name'}
        if len(existing) != 1 or actual != properties or existing[0].children:
            raise ValueError('Existing ADT gmu-memory node differs from the board pool')
        return data
    node = load('make-muyu-adt.py')['node']
    updated = data[:4] + struct.pack('<I', len(root.children) + 1) + data[8:] + node(
        'gmu-memory', list(properties.items()))
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if (check_end != len(updated) or check.name != 'device-tree'
            or [child.name for child in check.children].count('gmu-memory') != 1):
        raise ValueError('ADT gmu-memory addition did not round-trip')
    return updated


def with_persistent_data(data):
    """Drop /chosen/ephemeral-storage from the ADT: a persistent Data disk is not
    ephemeral, so datamigrator runs and writes survive a reboot (sheng-data-persist=2)."""
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen = [child for child in root.children if child.name == 'chosen']
    if len(chosen) != 1:
        raise ValueError('Expected one /chosen node in the ADT')
    props = chosen[0].properties
    index = [i for i, prop in enumerate(props) if prop.name == 'ephemeral-storage']
    if not index:
        return data
    if len(index) != 1:
        raise ValueError('Duplicate /chosen/ephemeral-storage property')
    i = index[0]
    start = props[i].value_offset - 36
    if i + 1 < len(props):
        stop = props[i + 1].value_offset - 36
    else:
        stop = adt['align'](props[i].value_offset + len(props[i].value), 4)
    if not (chosen[0].offset < start < stop <= len(data)):
        raise ValueError('ADT ephemeral-storage property range is invalid')
    updated = data[:start] + data[stop:]
    count = len(props) - 1
    updated = updated[:chosen[0].offset] + struct.pack('<I', count) + updated[chosen[0].offset + 4:]
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    chosen2 = [child for child in check.children if child.name == 'chosen']
    if (check_end != len(updated) or len(chosen2) != 1
            or any(prop.name == 'ephemeral-storage' for prop in chosen2[0].properties)
            or len(chosen2[0].properties) != count):
        raise ValueError('ADT persistent-data edit did not round-trip')
    return updated


def with_gpu_addon(data):
    """Add the empty GpuAddon slot to an existing ADT's /chosen/memory-map.

    DarwinBoot rejects a payload kernel.macho.gpuaddon unless the ADT has the
    matching /chosen/memory-map/GpuAddon range.  It fills that range with the
    addon's address and size before launching the kernel.  The core's
    payload builder emits this property only when it is given an addon; this
    packaging path has to do the same.
    """
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    memory_map, = [node for node in chosen.children if node.name == 'memory-map']
    properties = [item.name for item in memory_map.properties]
    if 'GpuAddon' in properties:
        value = next(item.value for item in memory_map.properties if item.name == 'GpuAddon')
        if value != bytes(16):
            raise ValueError('Existing ADT GpuAddon slot is not an empty 16-byte range')
        return data
    expected = ['name', 'PackedRAMDisk', 'TrustCache', 'RootPolicies']
    if properties != expected:
        raise ValueError('Unexpected ADT /chosen/memory-map properties: ' + ', '.join(properties))
    for name in expected[1:]:
        value = next(item.value for item in memory_map.properties if item.name == name)
        if len(value) != 16 or any(value):
            raise ValueError(f'ADT memory-map {name} is not an empty 16-byte range')

    # Match the core payload builder's order: RAMDisk, TrustCache, GpuAddon,
    # RootPolicies.  The loader accepts any order, but keep the same ABI.
    values = []
    for item in memory_map.properties:
        if item.name == 'RootPolicies':
            values.append(('GpuAddon', bytes(16)))
        values.append((item.name, item.value))

    # Rebuild with the one changed child; all other bytes stay identical.
    def rebuild(node, target):
        if node is target:
            override = values
        else:
            override = None
        out = struct.pack('<II', len(override if override is not None else node.properties), len(node.children))
        if override is not None:
            for name, value in override:
                out += struct.pack('<32sI', name.encode(), len(value))
                out += value + bytes(-len(value) % 4)
        else:
            for item in node.properties:
                out += struct.pack('<32sI', item.name.encode(), len(item.value))
                out += item.value + bytes(-len(item.value) % 4)
        for child in node.children:
            out += rebuild(child, target)
        return out

    if rebuild(root, None) != data:
        raise ValueError('ADT round-trip changed the tree before the GpuAddon insertion')
    updated = rebuild(root, memory_map)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT GpuAddon addition did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    check_map, = [node for node in check_chosen.children if node.name == 'memory-map']
    check_properties = {item.name: item.value for item in check_map.properties}
    if check_properties.get('GpuAddon') != bytes(16):
        raise ValueError('ADT GpuAddon slot is missing after insertion')
    for name in expected[1:]:
        if check_properties.get(name) != bytes(16):
            raise ValueError(f'ADT memory-map {name} changed during insertion')
    return updated


def with_text_fixups(data):
    """Install the accepted 24A446 dyld-cache text fixups in /chosen."""
    board = tomllib.loads((Path(__file__).resolve().parents[1] / 'board.toml').read_text(encoding='utf-8'))
    entries = board.get('payload', {}).get('text_fixups', [])
    if not entries:
        raise ValueError('board.toml has no payload.text_fixups')
    encoded = b''.join(entry.encode('ascii') + b'\0' for entry in entries)
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    existing = [item.value for item in chosen.properties if item.name == 'text-fixups']
    if existing:
        if existing != [encoded] or len(existing) != 1:
            raise ValueError('Existing ADT text-fixups differs from board.toml')
        return data

    def encode(node, add=False):
        properties = [(item.name, item.value) for item in node.properties]
        if add and node is chosen:
            properties.append(('text-fixups', encoded))
        out = struct.pack('<II', len(properties), len(node.children))
        for name, value in properties:
            out += struct.pack('<32sI', name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child, add)
        return out

    if encode(root) != data:
        raise ValueError('ADT round-trip changed the tree before the text-fixups addition')
    updated = encode(root, True)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT text-fixups addition did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    if [item.value for item in check_chosen.properties if item.name == 'text-fixups'] != [encoded]:
        raise ValueError('ADT text-fixups property is missing after insertion')
    return updated


def with_outside_memory(data):
    """Add the DarwinBoot outside-memory table to /chosen when board.toml asks for it.

    DarwinBoot fills the empty (base, size) table from the final EFI memory map.
    The kernel's window-outside-memory patches adopt the runs and reserve one
    bounded GPU pool from them; GpuMemoryPool hands that pool to NativeAdreno.
    """
    board = tomllib.loads((Path(__file__).resolve().parents[1] / 'board.toml').read_text(encoding='utf-8'))
    options = board.get('payload', {}).get('adt', {})
    slots_value = options.get('owned_memory_outside_ranges')
    if not slots_value:
        return data
    slots = int(str(slots_value), 0)
    if not 1 <= slots <= 64:
        raise ValueError(f'owned_memory_outside_ranges must be 1..64, got {slots_value!r}')
    additions = [('darwinboot-memory-outside', bytes(16 * slots))]
    kept = b''
    for item in options.get('owned_memory_outside_reserved', []):
        base, _, size = str(item).partition(':')
        base, size = int(base, 0), int(size, 0)
        if not size or base % 0x1000 or size % 0x1000:
            raise ValueError(f'owned_memory_outside_reserved {item!r} is not whole 4 KiB pages')
        kept += struct.pack('<QQ', base, size)
    if kept:
        additions.append(('darwinboot-memory-outside-kept', kept))
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    existing = {item.name: item.value for item in chosen.properties}
    need = []
    for name, value in additions:
        if name in existing:
            if existing[name] != value:
                raise ValueError(f'Existing ADT {name} differs from board.toml')
        else:
            need.append((name, value))
    if not need:
        return data

    def encode(node, add=False):
        properties = [(item.name, item.value) for item in node.properties]
        if add and node is chosen:
            properties.extend(need)
        out = struct.pack('<II', len(properties), len(node.children))
        for name, value in properties:
            out += struct.pack('<32sI', name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child, add)
        return out

    if encode(root) != data:
        raise ValueError('ADT round-trip changed the tree before the outside-memory addition')
    updated = encode(root, True)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT outside-memory addition did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    check_props = {item.name: item.value for item in check_chosen.properties}
    for name, value in additions:
        if check_props.get(name) != value:
            raise ValueError(f'ADT {name} is missing after insertion')
    return updated


def with_memory_size(data):
    """Apply board.toml owned_memory_size to the archived baseline ADT.

    The M6E baseline carries the old 4.75 GiB window (0x130000000); DarwinBoot reads
    /chosen/darwinboot-memory-size (the kernel's owned span).  6 GiB (0x180000000) boots on
    hardware (2026-12-23, cycles/gpu-metal-package146-mem6-ar180); 7 and 8 GiB do not enter the
    kernel at all (kernel VA cannot hold the linear page array), so do not raise it further.
    """
    board = tomllib.loads((Path(__file__).resolve().parents[1] / 'board.toml').read_text(encoding='utf-8'))
    size_value = board.get('payload', {}).get('adt', {}).get('owned_memory_size')
    if not size_value:
        return data
    size = int(str(size_value), 0)
    if not 0x10000000 <= size <= 0x200000000 or size % 0x200000:
        raise ValueError(f'owned_memory_size {size_value!r} is not a valid window size')
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    prop, = [item for item in chosen.properties if item.name == 'darwinboot-memory-size']
    if len(prop.value) != 8:
        raise ValueError('darwinboot-memory-size is not 8 bytes')
    want = struct.pack('<Q', size)
    if prop.value == want:
        return data
    updated = data[:prop.offset] + want + data[prop.offset + 8:]
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT memory-size edit did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    if next(item for item in check_chosen.properties if item.name == 'darwinboot-memory-size').value != want:
        raise ValueError('ADT darwinboot-memory-size is missing after the edit')
    return updated


def with_wifi_identity(data):
    """Add the wifid hardware identity the archived M6E baseline predates.

    The schema-2 board generator now emits /wlan and /chosen/mac-address-wifi0,
    but this packaging path starts from an archived baseline ADT and patches it
    in place.  Keep that baseline in step with the generator so wifid's
    device-tree condition is met and MobileGestalt has the same address
    WifiProbe uses for the endpoint.
    """
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    properties = {item.name: item.value for item in chosen.properties}
    seed_raw = properties.get('unique-chip-id')
    if not seed_raw or len(seed_raw) != 8:
        raise ValueError('Muyu ADT has no unique-chip-id for the Wi-Fi address')
    seed = struct.unpack('<Q', seed_raw)[0]
    make = load('make-muyu-adt.py')
    mac = make['wifi_mac'](seed)
    existing_mac = properties.get('mac-address-wifi0')
    if existing_mac is not None and existing_mac != mac:
        raise ValueError('Existing ADT mac-address-wifi0 differs from unique-chip-id')
    existing_wlan = [node for node in root.children if node.name == 'wlan']
    if existing_wlan:
        if len(existing_wlan) != 1:
            raise ValueError('ADT has more than one wlan node')
        compat = next((item.value for item in existing_wlan[0].properties if item.name == 'compatible'), b'')
        if b'qcom,wcn7850' not in compat:
            raise ValueError('Existing ADT wlan node is not the WCN7850 identity')
    else:
        wlan = adt['Node']('wlan', '/wlan', [
            adt['Property']('name', b'wlan\0', 0),
            adt['Property']('compatible', b'qcom,wcn7850\0', 0),
            adt['Property']('status', b'okay\0', 0),
        ], [], 0)
        root.children.append(wlan)

    def encode(node, add=False):
        properties = [(item.name, item.value) for item in node.properties]
        if add and node is chosen and existing_mac is None:
            properties.append(('mac-address-wifi0', mac))
        out = struct.pack('<II', len(properties), len(node.children))
        for name, value in properties:
            out += struct.pack('<32sI', name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child, add)
        return out

    updated = encode(root, True)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT Wi-Fi identity addition did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    check_props = {item.name: item.value for item in check_chosen.properties}
    if check_props.get('mac-address-wifi0') != mac:
        raise ValueError('ADT mac-address-wifi0 is missing after insertion')
    check_wlan = [node for node in check.children if node.name == 'wlan']
    if len(check_wlan) != 1:
        raise ValueError('ADT wlan node is missing after insertion')
    return updated


def with_owner_identity(data, boot_set_hash, domain):
    """Set /chosen/boot-manifest-hash and owner-boot-manifest-domain to the VerifiedRoot owner boot set."""
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    wanted = {'boot-manifest-hash': boot_set_hash, 'owner-boot-manifest-domain': domain}
    found = {prop.name for prop in chosen.properties if prop.name in wanted}
    if found != set(wanted):
        raise ValueError(f'ADT /chosen lacks owner boot identity properties: {sorted(set(wanted) - found)}')
    if all(prop.value == wanted[prop.name] for prop in chosen.properties if prop.name in wanted):
        return data

    def encode(node, replace):
        out = struct.pack('<II', len(node.properties), len(node.children))
        for item in node.properties:
            value = wanted.get(item.name, item.value) if replace and node is chosen else item.value
            out += struct.pack('<32sI', item.name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child, replace)
        return out

    if encode(root, False) != data:
        raise ValueError('ADT round-trip changed the tree before owner boot identity edit')
    updated = encode(root, True)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    check_props = {item.name: item.value for item in check_chosen.properties}
    if check_end != len(updated) or any(check_props.get(name) != value for name, value in wanted.items()):
        raise ValueError('ADT owner boot identity edit did not round-trip')
    return updated


def with_cpu_cluster_types(data):
    """E/P cluster types for the archived M6E baseline ADT.

    The schema-2 hardware tree (dts/muyu.dts) carries unixnu,cluster-type on
    every CPU, but this packaging path patches the archived baseline ADT in
    place, so keep the baseline in step with the generator. XNU reads
    cluster-type as the integer character 'E' or 'P'; AMP/Edge needs an
    explicit type or the topology falls back to SMP. Stock DT grouping:
    CPUs 0-2 are the 0x400 silver domain, CPUs 3-7 the faster 0x69a/0x733
    domains (the same split as UniXNU-uke).
    """
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    cpus, = [node for node in root.children if node.name == 'cpus']
    expected = {'cpu0': b'E', 'cpu1': b'E', 'cpu2': b'E',
                'cpu3': b'P', 'cpu4': b'P', 'cpu5': b'P', 'cpu6': b'P', 'cpu7': b'P'}
    seen = set()
    for cpu in cpus.children:
        kind = expected.get(cpu.name)
        if kind is None:
            raise ValueError(f'ADT has unexpected CPU node {cpu.name}')
        seen.add(cpu.name)
        value = struct.pack('<I', ord(kind))
        existing = next((item for item in cpu.properties if item.name == 'cluster-type'), None)
        if existing is not None:
            if existing.value != value:
                raise ValueError(f'ADT {cpu.name} cluster-type differs from the stock E/P split')
        else:
            cpu.properties.append(adt['Property']('cluster-type', value, 0))
    if seen != set(expected):
        raise ValueError('ADT CPU nodes do not cover cpu0..cpu7')

    def encode(node):
        properties = [(item.name, item.value) for item in node.properties]
        out = struct.pack('<II', len(properties), len(node.children))
        for name, value in properties:
            out += struct.pack('<32sI', name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child)
        return out

    updated = encode(root)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT CPU cluster-type addition did not round-trip')
    check_cpus, = [node for node in check.children if node.name == 'cpus']
    got = {cpu.name: {item.name: item.value for item in cpu.properties}.get('cluster-type')
           for cpu in check_cpus.children}
    want = {name: struct.pack('<I', ord(kind)) for name, kind in expected.items()}
    if got != want:
        raise ValueError('ADT CPU cluster-type is missing after insertion')
    return updated


def with_display_properties(data):
    """Panel geometry in /chosen: display-dot-pitch (345 DPI) only. Do not write
    display-rotation: LegacyDisplayProbe27 falls back to 0 (upright GOP) when the
    property is absent, and writing a value here would affect other boards."""
    wanted = {'display-dot-pitch': struct.pack('<I', 345)}
    adt = load('verify-m5-adt.py')
    root, end = adt['parse_node'](data, 0, 0, '')
    if end != len(data) or root.name != 'device-tree':
        raise ValueError('Expected a complete Muyu ADT')
    chosen, = [node for node in root.children if node.name == 'chosen']
    existing = {item.name: item.value for item in chosen.properties}
    for name, value in wanted.items():
        if name in existing and existing[name] != value:
            raise ValueError(f'Existing ADT {name} differs from the Uke display configuration')
    need = [(name, value) for name, value in wanted.items() if name not in existing]
    if not need:
        return data

    def encode(node, add=False):
        properties = [(item.name, item.value) for item in node.properties]
        if add and node is chosen:
            properties.extend(need)
        out = struct.pack('<II', len(properties), len(node.children))
        for name, value in properties:
            out += struct.pack('<32sI', name.encode('ascii'), len(value))
            out += value + bytes(-len(value) % 4)
        for child in node.children:
            out += encode(child, add)
        return out

    if encode(root) != data:
        raise ValueError('ADT round-trip changed the tree before the display property addition')
    updated = encode(root, True)
    check, check_end = adt['parse_node'](updated, 0, 0, '')
    if check_end != len(updated) or check.name != 'device-tree':
        raise ValueError('ADT display property addition did not round-trip')
    check_chosen, = [node for node in check.children if node.name == 'chosen']
    check_props = {item.name: item.value for item in check_chosen.properties}
    for name, value in wanted.items():
        if check_props.get(name) != value:
            raise ValueError(f'ADT {name} is missing after insertion')
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, help='Archived SMP-S0-BASE M6E directory')
    parser.add_argument('verified_work', type=Path, help='Verified diagnostic CI directory containing kernel/')
    parser.add_argument('output', type=Path, help='A new output directory; never overwrite an existing image')
    parser.add_argument('--seal-script', type=Path, required=True)
    parser.add_argument('--touch-request-trace', action='store_true',
                        help='Require the verified M6-F trace and write the separate M6-F image')
    parser.add_argument('--adt-gmu-memory', action='store_true',
                        help='Add the 0xC8000000/32 MiB gmu-memory node to the payload ADT')
    parser.add_argument('--text-fixups', action='store_true',
                        help='Install the board payload.text_fixups in the ADT /chosen property')
    parser.add_argument('--gpu-addon', type=Path,
                        help='Add a make-gpu-addon.py NGPUADD2 file as kernel.macho.gpuaddon '
                             'and its /chosen/memory-map/GpuAddon ADT slot')
    parser.add_argument('--owner-trust-cache', type=Path,
                        help='Replace the payload trust cache with the owner bundle for the GPU addon')
    parser.add_argument('--data-seed', type=Path,
                        help='Replace the verified baseline Data seed with a DBRDISK1 file '
                             '(used for the Setup Assistant seed test)')
    parser.add_argument('--persistent-data', action='store_true',
                        help='Drop /chosen/ephemeral-storage and set sheng-data-persist=2 so Data '
                             'writes (setup state, pairing records) survive a reboot')
    args = parser.parse_args()
    if bool(args.gpu_addon) != bool(args.owner_trust_cache):
        parser.error('--gpu-addon and --owner-trust-cache must be given together')
    display = load('prepare-muyu-display-v0.py')
    touch = load('prepare-muyu-o81-tm-test.py')
    fat_type = load('prepare-m5-entry-probe.py')['Fat32']
    sha = display['sha']
    boot = (args.baseline / BASE_BOOT).read_bytes()
    fat = fat_type(args.baseline / 'payload.img')
    original = bytes(fat.data)
    if (sha(boot), sha(original), boot[-len(original):]) != (BOOT_SHA, PAYLOAD_SHA, original):
        raise ValueError('Expected the pinned M6E boot image and its byte-identical payload')
    config, kernel_path, integrity = display['CONFIG'], display['KERNEL'], display['HMAC_FILE']
    names = (config, kernel_path, integrity, *display['SIDECARS'])
    check_inventory(fat, names)
    files = {name: fat.read_file(name) for name in names}
    if (sha(files[kernel_path]), json.loads(files[integrity])['kernel_sha256'], sha(files[display['DATA_SEED']])) != (
            KERNEL_SHA, KERNEL_SHA, SEED_SHA):
        raise ValueError('The baseline kernel, integrity record or Data seed is not M6E')
    if args.data_seed:
        files[display['DATA_SEED']] = args.data_seed.read_bytes()
    adt_name = kernel_path + '.adt'
    if args.persistent_data:
        files[adt_name] = with_persistent_data(files[adt_name])
    if args.adt_gmu_memory:
        files[adt_name] = with_gmu_memory(files[adt_name])
    if args.text_fixups:
        files[adt_name] = with_text_fixups(files[adt_name])
    if args.gpu_addon:
        files[adt_name] = with_gpu_addon(files[adt_name])
    adt_before_cpu = files[adt_name]
    files[adt_name] = with_cpu_cluster_types(files[adt_name])
    cpu_changed = files[adt_name] != adt_before_cpu
    files[adt_name] = with_wifi_identity(files[adt_name])
    owner_identity = load('gen-muyu-owner-identity.py')
    policy_dir = args.verified_work / 'tree/scripts/policies/ipados-27.0.1-24A446'
    adt_before_owner = files[adt_name]
    files[adt_name] = with_owner_identity(files[adt_name], owner_identity['boot_set_hash'](policy_dir),
                                          owner_identity['domain_bytes']())
    owner_changed = files[adt_name] != adt_before_owner
    adt_before_display = files[adt_name]
    files[adt_name] = with_display_properties(files[adt_name])
    display_changed = files[adt_name] != adt_before_display
    adt_before_outside = files[adt_name]
    files[adt_name] = with_outside_memory(files[adt_name])
    outside_changed = files[adt_name] != adt_before_outside
    adt_before_memory = files[adt_name]
    files[adt_name] = with_memory_size(files[adt_name])
    memory_changed = files[adt_name] != adt_before_memory
    trust_name = kernel_path + '.trustcache'
    addon_name = kernel_path + '.gpuaddon'
    if args.gpu_addon:
        files[trust_name] = args.owner_trust_cache.read_bytes()
        files[addon_name] = args.gpu_addon.read_bytes()

    verifier = load('verify-muyu-logo-kernel.py')
    kernel, probe = verified_kernel(args.verified_work, verifier, sha, touch_request_trace=args.touch_request_trace)
    display['verify_root_policy_pair'](files, kernel, policy_dir)
    fw_offset, fw_bytes, tianma = touch['firmware_offset'], touch['FIRMWARE_BYTES'], touch['TM_FIRMWARE']
    old_start = fw_offset(files[kernel_path], tianma, sha)
    start = fw_offset(kernel, touch['FIRMWARE_SHA256'], sha)
    firmware = files[kernel_path][old_start:old_start + fw_bytes]
    updated_menu, flags = s0_menu(files[config], persistent=args.persistent_data)
    with tempfile.TemporaryDirectory() as staging:
        candidate, seal = display['seal'](kernel[:start] + firmware + kernel[start + fw_bytes:],
                                          args.seal_script, flags, Path(staging))
    if fw_offset(candidate, tianma, sha) != start:
        raise ValueError('Tianma firmware does not round-trip in the sealed kernel')
    if verifier['verify_s0_cpu_probe'](candidate) != probe:
        raise ValueError('S0 CPU probe no longer matches the CI report after packaging')

    changed = {name: files[name] for name in (kernel_path, integrity, config)}
    if args.data_seed:
        changed[display['DATA_SEED']] = files[display['DATA_SEED']]
    if (args.persistent_data or args.adt_gmu_memory or args.text_fixups or args.gpu_addon
            or cpu_changed or outside_changed or memory_changed or display_changed or owner_changed):
        changed[adt_name] = files[adt_name]
    if args.gpu_addon:
        changed[trust_name] = files[trust_name]
        changed[addon_name] = files[addon_name]
    files.update({kernel_path: candidate, integrity: seal, config: updated_menu})
    args.output.mkdir(exist_ok=False)
    payload, layout = write_payload(fat, original, files, changed, args.output / 'payload.img',
                                    fat_type, display['reformat'])
    boot_path = args.output / (TOUCH_REQUEST_BOOT if args.touch_request_trace else OUTPUT_BOOT)
    report = display['compose'](boot, original, payload, boot_path)
    packed = boot_path.read_bytes()
    ramdisk = len(boot) - len(original)
    if (report['uefi_kernel_sha256'] != UEFI_SHA or packed[:16] != boot[:16]
            or packed[20:576] != boot[20:576] or packed[596:ramdisk] != boot[596:ramdisk]
            or packed[ramdisk:] != payload):
        raise ValueError('Unexpected change outside the v0 ramdisk size, image ID and payload')
    report.update(baseline_boot_sha256=BOOT_SHA, linked_kernel_sha256=sha(kernel), kernel_sha256=sha(candidate),
                  payload_sha256=sha(payload), firmware_sha256=tianma, menu_sha256=sha(updated_menu),
                  firmware_file_offset=hex(start), added_argument=ARG, fat_layout=layout,
                  adt_persistent_data=args.persistent_data,
                  adt_gmu_memory=args.adt_gmu_memory,
                  adt_text_fixups=args.text_fixups,
                  adt_gpu_addon=bool(args.gpu_addon),
                  adt_wifi_identity=True,
                  adt_owner_boot_manifest=owner_changed,
                  adt_cpu_cluster_types=True,
                  adt_display_properties=display_changed,
                  adt_outside_memory=outside_changed,
                  adt_memory_size=memory_changed,
                  gpu_addon_sha256=sha(files[addon_name]) if args.gpu_addon else None,
                  owner_trust_sha256=sha(files[trust_name]) if args.gpu_addon else None,
                  sidecars_sha256={name: sha(files[name]) for name in display['SIDECARS']},
                  muyu_s0_cpu_probe=probe, status='offline-pass', device_tested=False)
    if args.touch_request_trace:
        report['touch_request_trace'] = verifier['TOUCH_REQUEST_TRACE']
    text = json.dumps(report, indent=2) + '\n'
    with (args.output / 'comparison.json').open('x', encoding='utf-8') as stream:
        stream.write(text)
    print(text, end='')


if __name__ == '__main__':
    main()
