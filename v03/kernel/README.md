# Historical v0.3 Linux storage changes

These are selected Linux-derived source diffs retained from the December 2026
research, not a complete kernel source tree or a device build procedure.
Both preserve the applicable upstream GPL-2.0-only license, not MIT.
See [baseline kernel provenance](../../kernel/README.md) for the Linux 6.15
archive, Exynos platform patch bundle and Nura package recipe/configuration
already identified for the earlier milestone.

| Historical source | SHA-256 | Relationship |
| --- | --- | --- |
| `base-mmc-ro-gate-ext4.patch` | `4534af435229b30fee8c86cb46d1904d62b05f6f1c8c87ac13aa433989f9d677` | The earlier MMC gate patch, byte-for-byte prefix, plus acquisition-stage ext4 guards |
| `sd-root-loop.patch` | `5820d597c15ecea910ff63ad56985ab17831969319f8ed9315722f6665e8a378` | Final four-file extension to the acquisition-stage base: MMC gate header/implementation, ext4 superblock and loop driver |

The base represents an offline acquisition kernel lineage, not an independently
physically exercised intermediate release. The final historical v0.3 kernel
retained the earlier MMC request/open/ioctl safeguards and added a narrowly
gated SD partition and file-backed loop root. Only an explicit clean read-only
ext4 mount without journal loading/recovery was admitted; source storage and
the loop block device had to be read-only. The loop configuration was
constrained to one non-partition instance and read-only backing from the
recognized SD partition. Physical hardware-specific board matching in these
source diffs is historical platform logic, not a deployment interface or
per-device media identity.

Historical static validation compared the patched source against an independent
application of the base and final delta and inspected the linked guards and
kernel configuration. The subsequent integrated test used a specific kernel
and root image already retained in the local laboratory. Its historical
kernel release was `6.15.0-aria-v03-sd-root`. Neither historical kernel binaries
nor the root image, DTB, exact configuration dump, credentials, build trees,
private artifact pins, or original boot/transport procedure are distributed.

The two diff files are included for source review only. Do not apply them to
an arbitrary tree, use the inherited v0.1 recipe to build v0.3, or treat the
diffs as an installer. The release candidate has not been used to perform a
fresh build, QEMU boot or physical J6 run. A complete corresponding-source
review would be required before any separate binary distribution. Kernel
read-only policies are not assurances about internal controller activity,
power loss, filesystem bugs or arbitrary kernel/hardware failure.
