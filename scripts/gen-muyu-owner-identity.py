#!/usr/bin/env python3
"""Generate package/OwnerBootIdentity.h for this board's iPadOS 27 line.

The owner boot set identity matches Uke/Sheng's VerifiedRoot.OwnerBootSet.v1:
`native_owner_publish_boot_manifest()` computes

    sha384("VerifiedRoot.OwnerBootSet.v1\\0" || 1 || sha384(OS envelope) || 2 || sha384(SystemOS envelope))

and compares that value with /chosen/boot-manifest-hash and /chosen/owner-boot-manifest-domain. The boot
policy sidecar is header-only, so NativeUfs reconstructs each envelope from the signed header in the
RootPolicies bundle (`manifest.header.bin`, 544 bytes) followed by the block-hash table in the root
image (`manifest.bin[544:]`). `native_verified_block_manifest_sha384()` hashes exactly those bytes.
The per-policy digests below are the sha256 of each envelope's signed header, so a policy rebuilt for
another OS changes them and the loader refuses the old bundle.

    scripts/gen-muyu-owner-identity.py --policy-dir <dir with OS/ and SystemOS/ manifest.header.bin + manifest.bin>
    scripts/gen-muyu-owner-identity.py --print   # show the values without writing

Host only, no device I/O.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
HEADER_BYTES = 160 + 384          # vr header + RSA-3072 signature, see kits/VerifiedRoot/include/verified_root.h
DOMAIN = 'VerifiedRoot.OwnerBootSet.v1'
ORDER = ('OS', 'SystemOS')
SHIPPED_POLICIES = ROOT / 'scripts/policies/ipados-27.0.1-24A446'


def signed_policy_headers(directory):
    headers = []
    for name in ORDER:
        path = directory / name / 'manifest.header.bin'
        if path.is_file():
            header = path.read_bytes()
        else:
            path = path.with_name('manifest.bin')
            with path.open('rb') as stream:
                header = stream.read(HEADER_BYTES)
        if (len(header) != HEADER_BYTES or
                struct.unpack_from('<8sII', header) != (b'VROOT01\0', 1, 160)):
            raise ValueError(f'{path}: invalid signed VerifiedRoot header')
        headers.append(header)
    return headers


def domain_bytes():
    return (DOMAIN + '\0').encode()


def boot_set_hash(directory):
    headers = signed_policy_headers(directory)
    digests = []
    for name, header in zip(ORDER, headers):
        path = directory / name / 'manifest.bin'
        if not path.is_file():
            raise ValueError(f'{path}: missing signed policy envelope')
        envelope = path.read_bytes()
        if (len(envelope) < HEADER_BYTES or
                struct.unpack_from('<8sII', envelope) != (b'VROOT01\0', 1, 160)):
            raise ValueError(f'{path}: invalid signed VerifiedRoot envelope')
        blocks = struct.unpack_from('<Q', header, 32)[0]
        metadata = path.with_name('verification.json')
        if metadata.is_file():
            expected_blocks = json.loads(metadata.read_text())['blocks_verified']
            if blocks != expected_blocks:
                raise ValueError(f'{path}: header has {blocks} blocks, expected {expected_blocks}')
        expected = HEADER_BYTES + blocks * 32
        if len(envelope) != expected:
            raise ValueError(f'{path}: envelope is {len(envelope)} bytes, expected {expected}')
        reconstructed = header + envelope[HEADER_BYTES:]
        digests.append(hashlib.sha384(reconstructed).digest())
    domain = domain_bytes()
    return hashlib.sha384(domain + b'\x01' + digests[0] + b'\x02' + digests[1]).digest()


def c_array(name, values):
    body = ',\n    '.join('{' + ', '.join(f'0x{byte:02x}' for byte in chunk) + '}' for chunk in values)
    return f'static const uint8_t {name}[{len(values)}][32] = {{\n    {body},\n}};\n'


def c_bytes(name, data):
    return ('static const uint8_t ' + name + f'[{len(data)}] = {{'
            + ', '.join(f'0x{byte:02x}' for byte in data) + '};\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--policy-dir', type=Path, default=SHIPPED_POLICIES,
                        help='directory holding OS/ and SystemOS/ signed headers or envelopes')
    parser.add_argument('--out', type=Path, default=ROOT / 'package/OwnerBootIdentity.h')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--print', action='store_true', help='print the values and the header to stdout')
    mode.add_argument('--check', action='store_true', help='check the committed header against the signed inputs')
    parser.add_argument('--kernel', type=Path, help='also check the compiled boot identity and signed-header digests')
    args = parser.parse_args()
    hash_value = boot_set_hash(args.policy_dir)
    domain = domain_bytes()
    digests = [hashlib.sha256(header).digest() for header in signed_policy_headers(args.policy_dir)]
    print(f'boot_set_hash (sha384 of {DOMAIN!r} + NUL): {hash_value.hex()}')
    print(f'domain        (ASCII {DOMAIN!r} + NUL): {domain.hex()}')
    for name, digest in zip(ORDER, digests):
        print(f'{name} signed-header sha256: {digest.hex()}')
    if args.kernel:
        kernel = args.kernel.read_bytes()
        if any(value not in kernel for value in (hash_value, domain, b''.join(digests))):
            raise SystemExit(f'{args.kernel} lacks the compiled Muyu root policy identity')
    header = ('/* Generated by scripts/gen-muyu-owner-identity.py; do not edit. */\n'
              '#pragma once\n#include <stdint.h>\n\n'
              '/* /chosen/boot-manifest-hash and [payload.adt] boot_manifest_hash must carry this value. */\n'
              + c_bytes('owner_boot_set_hash', hash_value)
              + '\n/* /chosen/owner-boot-manifest-domain must carry this value. */\n'
              + c_bytes('owner_boot_set_domain', domain)
              + '\n/* sha256 of each policy envelope\'s signed header, in OS, SystemOS order. */\n'
              + c_array('owner_policy_header_sha256', digests))
    if args.print:
        print(header)
        return
    if args.check:
        if args.out.read_text(encoding='utf-8') != header:
            raise SystemExit(f'{args.out} differs from the signed root policies')
        return
    args.out.write_text(header, encoding='utf-8', newline='\n')
    print(f'wrote {args.out}')


if __name__ == '__main__':
    main()
