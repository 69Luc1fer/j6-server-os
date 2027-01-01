# J6 Server OS

**A lightweight Linux server experiment for the Samsung Galaxy J6 (2018).**

**Project team: Lucifer&Aria.** Lucifer is the human project owner; Aria is the AI development collaborator.

J6 Server OS explores how an older smartphone can become a small Linux server while keeping its existing operating system recoverable. The first milestone, v0.1, demonstrates a minimal ARM64 userspace, authenticated SSH, temporary RAM-only operation on real hardware, and an automatic return to the previous system.

The second milestone, v0.2, adds isolated synthetic integration fixtures for five services. See [v0.2 source and historical verification](v02/README.md).

The third milestone, v0.3, demonstrates a temporary read-only microSD file-backed root with systemd, restricted status access and automatic stock return on the historical device. It is not autonomous cold boot or an A/B installation. See [v0.3 source and historical verification](v03/README.md).

> **Research milestone · source only.** This source candidate is not an installer, a firmware release, or a production-ready server. It includes selected source code and documentation, not bootable images or third-party binaries. The inherited v0.1 build/test workflow is confined to isolated QEMU experiments; v0.2 and v0.3 are selected historical source snapshots without complete build or deployment paths.

## Target hardware

| Item | Target |
| --- | --- |
| Device | Samsung Galaxy J6 (2018), SM-J600F |
| Device codename | `samsung-j6lte` |
| SoC / architecture | Samsung Exynos 7870 / ARM64 |
| Userspace baseline | Alpine Linux 3.24.4 with selected postmarketOS/Nura packages |
| Init and remote access | systemd 261; key-authenticated non-root SSH |
| Historical physical kernel | Custom Linux 6.15 research kernel |

Other Galaxy J6 variants and other devices have not been verified.

## What v0.1 demonstrated

The historical experiments established two separate baselines:

1. **PC laboratory:** an AArch64 QEMU guest booted through UEFI with an ext4 root, systemd as PID 1, a serial login prompt, and key-authenticated non-root SSH. The final minimal guest had zero failed systemd units.
2. **Physical phone:** a separate Exynos-targeted candidate reused a tested Linux 6.15 kernel. It entered a temporary RAM-only environment through kexec and returned automatically to the existing OS. Block-device registration was intentionally deferred; the storage gate was never activated in the RAM-only proof.

These are historical results, not tests performed by a public installer.

### Physical proof of concept

| Measurement | Observed |
| --- | ---: |
| Load/unload state | 0 → 1 → 0 |
| Guest-reported startup duration | 4.056 s |
| Successful authenticated status samples | 14 |
| Available RAM during the first run | 1.63–1.66 GiB |
| Firmware flashing | None |
| Return to the existing system | Verified |

The startup duration comes from the guest display; it is **not** a full power-on-to-ready measurement. A separate instrumented run collected 11 memory snapshots: around 217 MiB of occupied RAM, including about 163 MiB of RAM-backed filesystem content, with 1.65–1.67 GiB available. Memory accounting categories overlap; the difference is not a standalone measurement of all operating-system overhead.

### Service work in scope

The historical laboratory work assessed individual compatibility with AdGuard Home, Tailscale, DHCP, a Rust-based bot and PTZ control under isolated, synthetic conditions. In the physical v0.1 RAM-only experiment those external services remained disabled. The service binaries and real configurations are not part of this source snapshot.

There is no v0.1 claim of physical Wi-Fi, live DNS/DHCP, Telegram, camera control, tailnet connectivity, autonomous cold boot, or persistent storage migration.

## Repository layout

| Directory | Contents |
| --- | --- |
| `src/` | RAM initialization template, bounded return supervisor, status command, minimal systemd and SSH units |
| `tools/` | Adapted supervisor build and QEMU-only packaging/test recipes |
| `base/` | Historical package-version inventory, package selection and disposable-base preparation |
| `kernel/` | Historical Linux storage gate patch and provenance notes |
| `docs/` | Build prerequisites, the local experiment workflow and limitations |
| `tests/` | Small offline tests using synthetic, nonbootable input archives and v0.2 source scope |
| `v02/` | Selected original service fixtures, runtime helpers and isolated unit templates |
| `v03/` | Read-only SD-root research: historical Linux diffs, QEMU-only source adaptations, reference units, synthetic review model |

Start with [Build and validation](docs/BUILD.md). The historical physical and virtual kernels are **not interchangeable**. The adapted recipe requires independently acquired clean external inputs, with reviewed provenance and checked hashes. The exact historical kernel source recipe, platform patch archive and base config content hashes have been identified in the retained inputs; the upstream archives and historical package cache are not included. A fresh clean build or bit-for-bit reproduction has not been verified.

The original adapted draft passed five small synthetic packaging tests. The reviewed source candidate passes 18 inherited offline packaging checks, including post-v0.1 packaging hardening, plus 5 v0.2 source-scope checks and 18 v0.3 source/contract checks (41 total). The new v0.3 tests check a pure synthetic review model and source scope, not actual storage or kernel behavior. The historical physical images are not distributed or modified. No complete QEMU boot, fresh kernel build or physical run has been performed using this sanitized source tree and external inputs.

## Safety

- Never flash a device or write storage based on this research snapshot. The adapted packaging recipe rejects non-QEMU boards and supplies no physical deployment path.
- A deferred storage gate is not a hardware write blocker. A successful timer-based return is not a guarantee against a kernel hard hang, failed flash or power loss.
- Use a disposable virtual machine and keep independent backups and a recovery path. Do not supply production configurations, credentials or a copy of a live system.

## Direction

The next research priorities are documented reproducibility, isolated service compatibility, robust storage and network handling, and recovery testing. These are goals, not features or promised release dates. The historical read-only single-file SD root of v0.3 does not establish persistent writable services or a production storage policy.

## Upstream acknowledgements

J6 Server OS is independent research based on work from:

- [Linux](https://www.kernel.org/) and [the Linux kernel licensing rules](https://www.kernel.org/doc/html/latest/process/license-rules.html).
- [Samsung Exynos 7870 Mainline](https://gitlab.com/exynos7870-mainline/linux) and its [patch collection](https://gitlab.com/exynos7870-mainline/mainline-patches).
- [postmarketOS pmaports](https://gitlab.postmarketos.org/postmarketOS/pmaports), [Nura kernel package family](https://pkgs.nura.eco/package/main/postmarketos/aarch64/linux-postmarketos-exynos7870) and [Alpine Linux](https://www.alpinelinux.org/).
- [systemd](https://github.com/systemd/systemd), [BusyBox](https://busybox.net/) and [OpenSSH](https://github.com/openssh/openssh-portable).
- [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome) and [Tailscale](https://github.com/tailscale/tailscale), assessed as external components, not project-owned software.

This is not an official Samsung, Alpine, postmarketOS/Nura, AdGuard Home or Tailscale release.

### Licensing and provenance

Original independent project scripts, templates, source and documentation are available under the [MIT License](LICENSES/MIT.txt), Copyright (c) 2026 Lucifer. The Linux-derived storage gate and v0.3 SD-root patches remain separately GPL-2.0-only ([license text](LICENSES/GPL-2.0-only.txt)), with applicable upstream notices retained. Package inventory facts and upstream references do not grant new licenses to upstream packages. See the exact [license scope and attribution](NOTICE.md). No blanket relicensing of third-party materials is implied.

The source-only candidate does not include complete corresponding kernel build inputs, binaries or firmware. Its reviewed upstream provenance is documented in [kernel/README.md](kernel/README.md), with the limits of historical build verification stated explicitly.

For the milestone summary, see [CHANGELOG.md](CHANGELOG.md).
