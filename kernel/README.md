# Historical Linux 6.15 storage gate

The historical physical Exynos v0.1 reused a previously tested custom Linux 6.15 research kernel, release `6.15.0-aria-rescue-storage-v2`, not the separate generic UEFI QEMU kernel. Its gate starts in `waiting`, with block-device host registration deferred and storage data operations denied except gated reads. The v0.1 RAM-only experiment does not activate the gate. A gate is not a hardware write blocker, and a software return timer cannot guarantee recovery from a kernel hang or a hardware failure.

`mmc-ro-plus-gate.patch` is the preserved historical Linux-derived diff (SHA256 `4df9299acbf932bde022bfb6ce0d1a52402aff5dee77c6bcb1f7af4ee3279a7e`). It is not a clean upstream patch submission and should not be applied blindly to an arbitrary Linux tree.

## Verified historical source inputs

An offline review of the retained source inputs and recipe established the exact historical kernel recipe below. The source archive and configuration bytes match the SHA512 checks recorded in the recipe; the recipe and base config bytes also match the retained Git objects. Upstream links identify the original source locations, not a fresh verification of current online availability or signatures.

- **Recipe:** [Nura pmaports stable v26.06, exact kernel-package tree](https://gitlab.nura.eco/nura/pmaports/-/tree/5c69b0b1e690f44f3f231700180f4253c3e4b64b/device/testing/linux-postmarketos-exynos7870), Git commit `5c69b0b1e690f44f3f231700180f4253c3e4b64b`, package `linux-postmarketos-exynos7870` version `6.15-r4`. APKBUILD SHA256 `48d80b1c54b8b402a8718d50bd6372125dc7deec2dcf07d3e6c5383193504a35`.
- **Linux base:** [`linux-6.15.tar.gz`](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.15.tar.gz), 245,008,961 bytes.
  - SHA256 `967d95f985db3e6c5a1aa182c21824f40a46693ed9eb6e95d1fedc558bc87f07`
  - SHA512 `a12a16c08c8867397c69c8eeb5a1a9195253cbcce8d0a9cc731c24d027d79040a9d2b598bcc2c6fca0f4a1f019216e652d2fc1a00025b15c064b7165a61ee9c3`
- **Exynos platform patch bundle:** [mainline-patches commit `5686e3b545bd34e80ec6e73604b8819d10e52a2c`](https://gitlab.com/exynos7870-mainline/mainline-patches/-/commit/5686e3b545bd34e80ec6e73604b8819d10e52a2c), [exact recipe archive URL](https://gitlab.com/exynos7870-mainline/mainline-patches/-/archive/5686e3b545bd34e80ec6e73604b8819d10e52a2c/mainline-patches-5686e3b545bd34e80ec6e73604b8819d10e52a2c.tar.gz), 125,923 bytes.
  - SHA256 `53248e857c74ed2f386914f5ed25d1bca39587ede57080105adde10b0963501a`
  - SHA512 `6ae251c24451851480a44f754cc1c7d07aef698c177b850c5f45f7018c767803c4609add27e5d9a747140e692180ad76f057e471cf0d3038e05050e40d8ea6db`
- **Base config:** `config-postmarketos-exynos7870.aarch64` from the recipe tree above, 159,204 bytes.
  - SHA256 `c013286f2ee54a4f8f5914e0cc6453c88993d80db64754a1bf2b895d6358ca8b`
  - SHA512 `e3426e2aacc93a0886716d13f9275a90d8111fbef20c4cab3e940f5f087cb95ced952d8d2b43d172723715d2965079c550e187fc206e5a24e07fda780a042c3b`

The platform commit identifies a patch archive, not a standalone Linux source revision. The underlying Linux source is the 6.15 release tarball. A stock packaged kernel is a different artifact from the custom rescue kernel.

## Historical build lineage and limitations

Historical build records show the prior V1 source checks passing, followed by upstream preparation and the local MMC patch. V2 reused the prepared V1 build copy, independently checked its local combined patch, and compared the patched source files against a fresh application of that patch. It did not repeat the complete upstream archive checks in its resumed build log. The physical v0.1 image reused the V2 kernel artifacts with historical before/after copy hash verification.

This establishes exact retained source inputs and historical artifact lineage, **not** a fresh clean rebuild, verified current online availability, exact compiler executable hashes, full environment pinning, or bit-for-bit reproducibility. No kernel, DTB, firmware, binary, config dump, upstream archive, or boot image is supplied. The generic QEMU and physical Exynos kernels are distinct and not interchangeable. Complete corresponding source/build materials and redistribution review would be required for any separate binary release.

Upstream references: [Linux](https://www.kernel.org/), [kernel licensing rules](https://www.kernel.org/doc/html/latest/process/license-rules.html), [Exynos 7870 Mainline Linux](https://gitlab.com/exynos7870-mainline/linux), [patch collection](https://gitlab.com/exynos7870-mainline/mainline-patches), [Nura kernel-package family](https://pkgs.nura.eco/package/main/postmarketos/aarch64/linux-postmarketos-exynos7870).

The Linux-derived patch retains the applicable [GPL-2.0-only license](../LICENSES/GPL-2.0-only.txt) and upstream notices; it is not MIT-licensed. Original project documentation is licensed separately as stated in [NOTICE.md](../NOTICE.md). Do not redistribute prebuilt kernel or firmware based on this source-only candidate.
