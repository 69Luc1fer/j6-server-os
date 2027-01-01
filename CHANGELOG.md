# Release notes

## v0.3 — temporary read-only SD-backed root (source candidate)

- Historical single-file ext4 root on the existing microSD filesystem; both outer media and inner loop root were read-only with journal loading suppressed.
- Separate native return timers and bounded gate/boot stages; restricted status SSH and systemd PID 1 after the root transition.
- Five historical QEMU success/failure scenarios passed with unchanged full disposable-card digests; a separate temporary physical J6 run passed (53 statuses, 45 disk proofs, 1.778–1.786 GiB available RAM, zero failed guest units), returned to the previous system, and preserved the tested root file digest.
- Selected exact GPL-2.0-only kernel diffs, QEMU-only adapted helper source, reference units and a new synthetic in-memory review model. The latter validates supplied facts only.
- No binaries, image, full v0.3 build/launch workflow, physical deployment procedure, credentials or private device configuration. No A/B, autonomous cold boot, persistent writable services, production workload or universal recovery guarantee. The earlier v0.1 QEMU recipe does not build v0.3.
- 18 new offline source/contract checks, 41 total with inherited tests. This is not a repeat of historical QEMU or physical tests.

See [v0.3 verification and limitations](v03/README.md).

## v0.2 — isolated service integration (source candidate)

- Five independently supplied ARM64 service programs exercised in four isolated synthetic fixture units (bot/PTZ, AdGuard, Tailscale, DHCP).
- Historical generic and Exynos-targeted QEMU integrations passed; the latter candidate was also tested temporarily on the physical Galaxy J6 and returned automatically to the existing system.
- Selected original source fixtures, memory and attestation helpers, SSH/unit templates, and a QEMU-only adaptation of the return supervisor are included.
- No production workload, Wi-Fi, persistent storage, autonomous cold boot, complete rebuild, or physical deployment path is claimed.

See [v0.2 verification and limitations](v02/README.md). The v0.1 historical notes follow unchanged.

## v0.1 — RAM-only proof of concept (source candidate)

The first milestone investigates a small ARM64 Linux server environment on a Samsung Galaxy J6 (2018, SM-J600F). It is a historical research snapshot, not a device installer or production release.

### Added

- Minimal ARM64 userspace based on Alpine 3.24.4 and selected postmarketOS/Nura packages, with systemd, non-root SSH and RAM-only initialization.
- A bounded native return supervisor, minimal status command and separate temporary boot/recovery checks.
- Historical Linux-derived storage-gate patch with upstream provenance notes; the gate stays inactive during the RAM-only experiment.
- Package-version inventory, adapted QEMU-only local build/pack/test recipes and small offline regression tests.
- Memory instrumentation notes and historical measurement summary.

### Historical verification

- A separate QEMU UEFI guest booted with an ext4 root, systemd PID 1, authenticated non-root SSH and zero failed units.
- A real SM-J600F accepted the load/unload sequence 0→1→0; a subsequent temporary kexec boot produced 14 authenticated statuses and returned automatically. Guest-reported startup: 4.056 s; available memory: 1.63–1.66 GiB.
- An instrumented physical run collected 11 memory snapshots: approximately 217 MiB occupied including 163 MiB of RAM-backed filesystem content, with approximately 1.65–1.67 GiB available. These are not additive process-memory figures.
- The initial adapted source candidate passed five tiny synthetic packaging checks. The reviewed source-only candidate passes 18 offline checks after packaging hardening; no full adapted QEMU boot or physical run is claimed.

### Source-release licensing and packaging (after the historical experiment)

- Historical kernel input recipe, source archive and configuration hashes verified from retained material; V2 reuse lineage distinguished from a clean rebuild.
- Project team attribution: Lucifer&Aria. Copyright for original independent project material: Lucifer; MIT license. Linux-derived patch separately GPL-2.0-only. See [NOTICE.md](NOTICE.md).

- Preflight disposable-root paths and credential exclusions before writes, refuse hardlinks and unsafe ancestors, and replace controlled files atomically.
- Bound expanded archive payload and trailing padding; reject malformed CPIO names, metadata and hierarchy.
- Require generated build and QEMU workspaces outside the repository, private local credentials and bounded child cleanup.
- These are offline packaging improvements only; historical phone kernel and runtime sources are unchanged.

### Known limitations

- The generic QEMU and Exynos kernels are distinct. No boot images, prebuilt firmware, physical deployment instructions or third-party service binaries are included.
- The exact historical kernel source recipe and inputs are pinned in [kernel/README.md](kernel/README.md); archives and package cache are not included. No fresh clean rebuild, bit-for-bit reproducibility or binary redistribution claim.
- Wi-Fi, persistent SD-root or cold boot, actual DNS/DHCP/Telegram/PTZ/tailnet workloads and recovery from arbitrary hardware faults are not verified features of this milestone.
- The isolated physical experiment did not activate its storage gate or external production services and did not flash firmware.

Read [Build and validation](docs/BUILD.md) and the [project overview](README.md) before attempting an isolated experiment.
