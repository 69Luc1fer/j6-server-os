# Build and validation — QEMU only

This source candidate documents earlier experiments. The workflow below packages only the inherited v0.1 research snapshot and is for a **disposable PC-side virtual environment**, not a physical Galaxy J6. It does not package or boot v0.2 or v0.3; the latter are selected source-only reference snapshots. Do not attempt to adapt these commands into a physical procedure. Do not flash, boot a phone with generated artifacts, modify a partition or apply an unreviewed kernel patch to a live system.

## Prerequisites

The external inputs are intentionally absent from the source snapshot:

- An independently reviewed Linux 6.15 source tree and AArch64 cross toolchain. The historical return supervisor used freestanding static code, with its syscall numbers and flags checked against the ARM64 headers. The build helper accepts a cross-compiler prefix and an explicit source path.
- An independently reviewed, gated AArch64 kernel compatible with QEMU's `virt` machine. A generic UEFI kernel and the historical Exynos kernel are different targets, and a normal kernel may not expose the required `/sys/kernel/aria_mmc_gate/state`. Do not bypass the storage gate. Consult [kernel provenance notes](../kernel/README.md); the exact historical upstream base bundle/configuration is pinned by content hash but not included. A clean rebuild has not been performed for this publication candidate.
- A clean, disposable AArch64 Alpine/postmarketOS/Nura rootfs archive (`tar.zst`) preserving ownership and permissions. [Package inventory](../base/package-versions.json) records 95 historical name/version/architecture/repository facts, while [world.txt](../base/world.txt) records the top-level package intent. Neither includes package payloads, package checksums or signing material. Historical verification used signed indexes/control/data and locked accounts; 85 entries had direct signature evidence and 10 were checked through the historical trusted indexed data. This is not a verification of packages downloaded now.
- Linux PC tools: Python 3, zstd, OpenSSH tools, OpenSSL, QEMU AArch64 and the AArch64 compiler/binutils.

Obtain packages and sources from trusted upstream channels and verify them separately. Ensure the disposable base contains only reviewed package files, locked accounts, no machine identity and no host SSH keys or local configuration. Never substitute a copy of a running device or the host's live root. The optional `base/prepare-clean-root.py` records historical clean-base adjustments for an explicitly confirmed new directory named `rootfs`; it does not install packages or produce a complete base system. Check ownership, permissions and privacy before packing.

A SHA256 records the exact bytes chosen for the test. It does **not** establish that those bytes are trustworthy.

## Local experiment recipe

Supply independently verified paths and hashes; keep all generated files outside the source tree in a private disposable workspace. The supervisor output filename and the packaging work directory must be new.

```sh
CROSS_COMPILE=aarch64-linux-gnu- sh tools/build-supervisor.sh \
  /path/to/reviewed/linux /path/to/new/return-supervisor

python3 -I -B tools/pack-qemu.py \
  --rootfs /path/to/reviewed/clean-rootfs.tar.zst \
  --rootfs-sha256 '<verified SHA256>' \
  --supervisor /path/to/new/return-supervisor \
  --supervisor-sha256 '<verified SHA256>' \
  --new-workdir /path/to/new/private-qemu-workdir \
  --mode normal

python3 -I -B tools/test-qemu.py \
  --kernel /path/to/reviewed/gated-qemu-compatible/Image \
  --kernel-sha256 '<verified SHA256>' \
  --workdir /path/to/new/private-qemu-workdir \
  --mode normal
```

The packer adapts the historical RAM initialization by refusing non-QEMU boards and replacing physical USB identifiers with placeholders. It creates disposable, local SSH credentials for that work directory. Keep these credentials, compressed images, build output and logs private; do not add the workspace to version control. The supplied test uses restricted SLIRP and loopback-only forwarding, no physical device or disk attachment.

Each mode must use a fresh work directory. Optional synthetic modes are `hold`, `panic`, `sshfail`, `prearm` and `secondary`. Test expectations are bounded return, isolated networking, a dormant storage gate, authenticated restricted status access and no arbitrary shell. Failure must remain a failure/HOLD, not a reason to disable a guard.

This recipe has not undergone a full boot with the sanitized source tree and independently acquired external inputs. The original historical QEMU UEFI and Exynos physical results do not demonstrate reproducibility of this complete public workflow.

## Small offline checks

```sh
python3 -I -B tests/test-pack-qemu.py
```

The reviewed source-only candidate passes 18 tiny tests using synthetic, deliberately nonbootable archives and temporary directories (the initial adapted draft passed five). These validate packaging shape, fresh disposable SSH keys, credential exclusion for known paths, QEMU-only restriction, synthetic HOLD, input hash/account rejection, preflight ordering, hardlink and unsafe ancestor rejection, expanded archive payload limits, reserved CPIO trailer and out-of-range metadata rejection, final hierarchy validation, trailing tar padding/truncated compression rejection, and generated output containment/private workspace refusal. They perform no actual QEMU boot or hardware/network test.

The post-v0.1 packaging hardening does not modify the historical kernel patch or core runtime sources. The clean-base helper uses preflight checks and atomic replacement on a new quiescent disposable tree; never run it on a live system or a tree with nested mounts. The packer bounds payload including expanded hardlink aliases and permits only bounded zero padding following tar EOF. The build/pack/test tools reject generated output inside the source tree, and the test requires private generated workdir/files. These are safety checks, not a sandbox for hostile kernel or rootfs inputs. Independently review inputs and run in an isolated disposable PC-side environment.

A full validation requires the independently reviewed inputs above and a separate laboratory run. Investigate mismatches instead of weakening the checks.

## v0.2 and v0.3 source review only

From the repository root, the independent source-scope and synthetic
contract tests for the later selected milestones are:

```sh
python3 -B -m unittest discover -s tests -p 'test_v02_source.py'
python3 -B -m unittest discover -s tests -p 'test_v03_source.py'
```

The 5 v0.2 checks and 18 v0.3 checks complement the 18 earlier packaging
tests. They do not start services or QEMU, access a disk device or physical
phone, configure loop devices or reboot the host. The new v0.3 model is
an in-memory evaluator of hypothetical facts, not evidence collection.
Reference runtime/kernel sources are included for inspection only.
See [v0.2](../v02/README.md) and [v0.3](../v03/README.md) for the limits of
the historical tests and the omissions in this source-only candidate.
