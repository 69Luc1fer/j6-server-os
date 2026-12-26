# Licensing and attribution

**Project team:** Lucifer&Aria

Lucifer is the human project owner and copyright holder for the project's original, independently authored material to the extent of applicable rights. Aria is credited as an AI development collaborator, not as an independent copyright owner.

## MIT-licensed original material

The original independent project scripts, templates, source and documentation in the following paths are available under the [MIT License](LICENSES/MIT.txt), with the copyright notice **Copyright (c) 2026 Lucifer**:

- `.gitignore`, `README.md`, `CHANGELOG.md`, `NOTICE.md`, `docs/BUILD.md`, `kernel/README.md`
- `base/prepare-clean-root.py`
- `src/` (the project's independent RAM initialization, return supervisor, status command, and systemd/SSH configuration templates)
- `tools/` and `tests/`
- `v02/` (selected independent fixture source, templates, and documentation, excluding separately supplied upstream components)

This grant applies only to original project material for which Lucifer holds the applicable rights, and does not supersede upstream rights or preserved notices.

## Linux-derived patch: GPL-2.0-only

`kernel/mmc-ro-plus-gate.patch` is Linux-derived material under [GPL-2.0-only](LICENSES/GPL-2.0-only.txt), with applicable upstream copyright and license notices retained. It is **not** MIT-licensed. Upstream Linux and Exynos 7870 Mainline contributors retain their own rights; see [kernel provenance](kernel/README.md).

## Package inventory and third-party references

`base/package-versions.json` and `base/world.txt` record factual package/version/selection information. These lists do not grant a license to the listed package source, binaries or any upstream material. Linux, Alpine Linux, postmarketOS/Nura, Exynos 7870 Mainline, systemd, BusyBox, OpenSSH, AdGuard Home and Tailscale are independent upstream projects, governed by their own licenses. No third-party package binary, firmware image or other redistributable build output is included.

No blanket relicensing of upstream components is intended. This source release candidate does not include complete corresponding kernel build inputs, and does not authorize redistribution of separately obtained binaries or images.
