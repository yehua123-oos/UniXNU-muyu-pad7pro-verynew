# package134 build metadata (sanitized)

Sanitized reference metadata for the package134 build. All files here are text
JSON and contain no personal usernames, absolute host paths, device serials,
credentials, or proprietary firmware.

## Exact p134 artifacts

| File | Origin | SHA-256 |
| --- | --- | --- |
| `kernel.json` | p134 payload `EFI/UNIXNU/PAYLOADS/KERNEL_M.JSO`, byte-exact | `161261a55cb5087448a6004fcde51a8d605600c031696fecbac2226917626670` |
| `comparison-extract.json` | sanitized extract of p134 `comparison.json` (build hashes and ADT flags only) | — |
| `rebuild-provenance.json` | reconstructed from p134 `comparison.json` + exact device-tree commit | — |

The p134 kernel referenced by `kernel.json` is
`46cd40275f4aeb0316982206a2740e60d5e8ff3a60683f2a0ffbe7dcc82024c3`
(96,616,448 B). The corresponding device-tree revision is
`8c174fba22ac176777201b8422ae64e2e9f97cc8`
(2026-12-22 18:36:46 +0800,
`xnu: restore Uke SystemOS root identity and rooted-union Files/widget patches`),
which is **29 commits behind** public `main`.

The two bootable p134 images are:

- `cycle-ukeufs-wifi-ukedisp-firstboot.img` — 122,597,376 B,
  `99454b216bf3eb81b6db7c8ba3c650f881b90afba89f6f678097f3730691d601`
- `cycle-ukeufs-wifi-ukedisp-noar.img` — 122,597,376 B,
  `53b94fb18a9da5ef0f2238d47614c380b0c7cb3ca3b4c1c7a1249eb09f82292c`

At 117 MiB each they exceed GitHub's 100 MiB Git blob limit and are distributed
as release assets outside this source repository.

## Non-exact later snapshots (2026-12-23)

| File | Size | SHA-256 | Note |
| --- | ---: | --- | --- |
| `kernel.map.json` | 3,189,743 B | `3e3fcdfa2d0f4eb9575ef901dc5787e4dacbadbee780802878dc04c5740e06e3` | built 2026-12-23 19:24, **not** p134-exact |
| `gop-build-report.json` | 43,851 B | `3e26411c22388fcd42c4e8386f2d0a8836da480c016e98d402da288e25dd3fe0` | built 2026-12-23 19:25, **not** p134-exact |

Unpacking a p134 `.img` yields the runtime payload (`KERNEL.MAC`, `KERNEL_M.ADT`,
`KERNEL_M.JSO`, `KERNEL_M.TRU`, `UNIXNU.TOM`) but **not** the symbol map,
GOP build report, full provenance, or source tree. Those two files are provided
as build-reference examples from a later mainline build and must not be treated
as byte-for-byte p134 outputs.

## Trust cache / bundle note

There is no standalone `.bundle` file in the p134 cycle directory or its FAT32
payload. `owner-trust-wifi.bundle` (SHA-256
`378d196ef1e3b479485ff5d675855a7012157bae671191decd6c937f246b2313`) is
embedded verbatim as `KERNEL_M.TRU` / `kernel.macho.trustcache`.
