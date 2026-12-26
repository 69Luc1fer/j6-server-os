# v0.2 — isolated service integration

This is a selected, source-only snapshot of the second historical research milestone (23 December 2026). It is **not a device installer**, complete root filesystem, or bootable image. v0.1 remains the baseline for the isolated QEMU packaging example.

The milestone extended the RAM-only environment with five separately supplied ARM64 programs exercised in four short-lived, private-network fixture units: the bot and PTZ pair, AdGuard Home, Tailscale and DHCP. The test inputs were deliberately synthetic; no live Telegram bot, camera, tailnet, production DNS or DHCP was validated.

## Historical results

| Experiment | Recorded outcome |
|---|---|
| Generic QEMU integration | 16 authenticated status samples; all service fixtures passed at 16.43 s; automatic return at 68.87 s |
| Exynos-targeted candidate in QEMU | 15 authenticated status samples; fixtures passed at 16.64 s; automatic return at 67.67 s |
| Physical candidate load/unload | Verified before execution |
| Physical Galaxy J6 (23:26 EET) | Five ARM64 service binaries passed in four isolated fixture units; automatic return to existing OS in about 185 s; sampled available RAM remained at least 1.59 GiB |

These are historical measurements, not results of rebuilding this repository. The two QEMU experiments and the physical test used different candidate contexts. The physical experiment did not establish production readiness, Wi-Fi operation, persistent storage, cold boot or safety in every recovery scenario.

## Included source

- `runtime/`: status and attestation helpers, memory instrumentation, SSH configuration **template**, and a reviewed adaptation of the native return supervisor. The supervisor has been narrowed to the QEMU board profile; the physical board branch is not distributed in this release.
- `fixtures/`: original independent mock endpoints and service integration scripts. The bot/PTZ scripts use loopback-local synthetic HTTP endpoints and deliberately fake credentials. The DHCP fixture uses the documentation-only 192.0.2.0/24 network; other addresses are confined to the fixture namespace. The equivalent base64 HTTP authorization string in the AdGuard fixture represents an intentionally synthetic username/password pair, not a production secret.
- `units/`: original systemd service and target templates for the historical RAM guest.

This is a mixed historical source snapshot, not an exact export of either tested image. The fixture units and memory timer are the generic v0.2 versions; the later Exynos candidate also used MemoryAccounting and higher-rate sampling. The attestation, memory and status runtime helpers match the Exynos sources, while the return supervisor is adapted to QEMU only.

The fixtures refer to guest paths and independently supplied tools and binaries that are intentionally absent. Do not run them on a host or install the unit templates into a live system. Historical root filesystem, keys, binary service layer, checksum manifests containing private identifiers, physical transport controllers, init and packaging/launch helpers are omitted. There is no complete v0.2 build or deployment procedure in this snapshot. The inherited v0.1 recipe does not package v0.2.

## Source checks

Run `python -m unittest discover -s tests -p "test_v02_source.py"` from the repository root for offline source-scope checks. The checks do not launch a service, change host networking, access hardware or use SSH. They exercise packaging scope only, not service functionality or historical measurements. The release preparation additionally syntax-checked the shell scripts, both original Rust fixture sources (metadata only), the C helper and the adapted supervisor for AArch64.

This snapshot contains no third-party binaries, firmware, production credentials or real workload data. See [licensing and attribution](../NOTICE.md).
