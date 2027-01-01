"""Offline v0.3 source review and synthetic contract tests.

Never execute helper source, invoke packages, boot a guest, access a block
device or modify an existing filesystem.
"""
from dataclasses import replace
import hashlib
import pathlib
import re
import unittest
from v03.contract import (
    EarlyFacts, MediaFacts, ImageFacts, RootFacts, ReadyFacts,
    VIRTUAL_BOARD, KERNEL_RELEASE, IMAGE_NAME,
    early_ok, media_ok, image_ok, root_ok, ready_ok, evaluate,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
V = ROOT / "v03"
EXPECTED = {
    "README.md", "contract.py",
    "kernel/README.md", "kernel/base-mmc-ro-gate-ext4.patch",
    "kernel/sd-root-loop.patch",
    "runtime/return-supervisor.c", "runtime/secondary-supervisor.c",
    "runtime/loop-attach.c", "runtime/aria-sd-proof",
    "runtime/aria-sd-status", "runtime/sshd_config.base",
    "units/aria-sd-proof.service", "units/aria-sd-ready.service",
    "units/aria-sd-sshd.service", "units/aria-sd.target",
}
EXPECTED_HASHES = {
    "base-mmc-ro-gate-ext4.patch":
        "4534af435229b30fee8c86cb46d1904d62b05f6f1c8c87ac13aa433989f9d677",
    "sd-root-loop.patch":
        "5820d597c15ecea910ff63ad56985ab17831969319f8ed9315722f6665e8a378",
}


class SourceScope(unittest.TestCase):
    def test_exact_allowlist(self):
        self.assertEqual({p.relative_to(V).as_posix() for p in V.rglob("*")
                          if p.is_file() or p.is_symlink()}, EXPECTED)

    def test_regular_nonexecutable_text_only(self):
        for rel in EXPECTED:
            with self.subTest(path=rel):
                p = V / rel
                self.assertTrue(p.is_file())
                self.assertFalse(p.is_symlink())
                self.assertFalse(p.stat().st_mode & 0o133)
                self.assertEqual(p.stat().st_nlink, 1)
                self.assertNotIn("\x00", p.read_text(encoding="utf-8"))

    def test_exact_historical_patch_pins_and_parent(self):
        for name, digest in EXPECTED_HASHES.items():
            with self.subTest(path=name):
                raw = (V / "kernel" / name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        earlier = (ROOT / "kernel/mmc-ro-plus-gate.patch").read_bytes()
        base = (V / "kernel/base-mmc-ro-gate-ext4.patch").read_bytes()
        self.assertTrue(base.startswith(earlier))
        self.assertIn(b"+++ b/fs/ext4/super.c", base[len(earlier):])
        self.assertIn("GPL-2.0-only", (V / "kernel/README.md").read_text())

    def test_virtual_only_supervisors(self):
        for name, seconds in (("return-supervisor.c", 90),
                              ("secondary-supervisor.c", 100)):
            with self.subTest(source=name):
                s = (V / "runtime" / name).read_text()
                self.assertIn(f"#define QEMU_LIMIT {seconds}", s)
                self.assertIn(VIRTUAL_BOARD, s)
                self.assertIn(KERNEL_RELEASE, s)
                self.assertNotIn("J6_LIMIT", s)
                self.assertNotIn("samsung,j6lte", s)
                self.assertLess(s.index("int limit=profile();"),
                                s.index("s64 timer=call(SYS_TIMERFD_CREATE"))
                self.assertLess(s.index("if(p[0].revents&POLLIN)"),
                                s.index("if(fifo>=0&&(p[1].revents&POLLIN))"))

    def test_virtual_loop_prechecks_before_device_access(self):
        s = (V / "runtime/loop-attach.c").read_text()
        self.assertIn(VIRTUAL_BOARD, s)
        self.assertIn(KERNEL_RELEASE, s)
        self.assertIn('exact("/sys/kernel/aria_mmc_gate/state"', s)
        self.assertIn('static const char gate[]="registered\\n"', s)
        self.assertLess(s.index("if(!qemu_gate())end(13);"),
                        s.index("s64 backing=op("))
        self.assertLess(s.index("if(!qemu_gate())end(13);"),
                        s.index('s64 ctl=op("/dev/loop-control")'))
        self.assertIn("cfg.info.flags=1", s)
        self.assertIn("O_NOFOLLOW|O_CLOEXEC", s)
        self.assertNotIn("samsung,j6lte", s)
        self.assertNotIn("LOOP_SET_FD", s)
        self.assertNotIn("LOOP_CLR_FD", s)

    def test_proof_virtual_and_no_raw_identifiers(self):
        s = (V / "runtime/aria-sd-proof").read_text()
        self.assertIn(VIRTUAL_BOARD, s)
        self.assertIn(KERNEL_RELEASE, s)
        self.assertIn("wrong_virtual_outer", s)
        self.assertIn("secondary_not_armed", s)
        self.assertLess(s.index("fail wrong_board"), s.index("fail pid1"))
        self.assertNotIn("samsung,j6lte", s)
        self.assertNotIn("/dev/console", s)
        self.assertNotIn("/proc/sys/kernel/random/boot_id", s)
        self.assertNotIn("printf 'routes", s)
        self.assertNotIn("printf 'mounts", s)
        self.assertNotIn("/dev/mmcblk2", s)

    def test_ssh_template_and_status_are_restricted(self):
        conf = (V / "runtime/sshd_config.base").read_text().splitlines()
        for line in (
                "PasswordAuthentication no", "KbdInteractiveAuthentication no",
                "AuthenticationMethods publickey", "PermitRootLogin no",
                "DisableForwarding yes", "PermitTunnel no", "PermitTTY no",
                "PermitUserEnvironment no", "ForceCommand /bin/aria-sd-status"):
            self.assertIn(line, conf)
        status = (V / "runtime/aria-sd-status").read_text()
        self.assertIn('case "${SSH_ORIGINAL_COMMAND-}" in status) ;; *) exit 64;; esac', status)
        self.assertIn('id -u', status)
        self.assertIn('ARIA_SD_PROOF_PASS', status)
        self.assertIn('/bin/aria-sd-proof', status)
        self.assertIn('ARIA_SD_STATUS_COMPLETE', status)
        self.assertNotIn("activate)", status)
        self.assertNotIn("return)", status)

    def test_units_hold_proof_before_ssh(self):
        svc = (V / "units/aria-sd-sshd.service").read_text()
        self.assertIn("Requires=aria-sd-proof.service", svc)
        self.assertIn("After=aria-sd-proof.service", svc)
        self.assertIn("Restart=no", svc)
        target = (V / "units/aria-sd.target").read_text()
        self.assertIn("Requires=aria-sd-proof.service aria-sd-sshd.service", target)
        self.assertNotIn("WantedBy=", target)

    def test_no_physical_deployment_data(self):
        for rel in EXPECTED:
            with self.subTest(file=rel):
                s = (V / rel).read_text()
                self.assertNotRegex(s, r"/(?:home|mnt|run/media)/[^\s]")
                self.assertNotRegex(s, r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
                self.assertNotRegex(s, r"(?i)\b(?:ssh-ed25519|ssh-rsa)\s+[A-Za-z0-9+/=]{32,}")
                self.assertNotRegex(s, r"(?i)(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b")
                self.assertNotRegex(s, r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b")
                self.assertNotRegex(s, r"\b(?:10|127|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")


class Contract(unittest.TestCase):
    def setUp(self):
        self.early = EarlyFacts(VIRTUAL_BOARD, KERNEL_RELEASE, "waiting",
                                True, True, 0, False, False, False, False)
        self.media = MediaFacts("registered", True, True, True, True, True,
                                True, True, True, True)
        self.size = 512 * 1024 * 1024
        self.digest = hashlib.sha256(b"synthetic numeric model, not an image").hexdigest()
        self.image = ImageFacts(IMAGE_NAME, True, False, self.size, self.digest)
        self.root = RootFacts(0, True, True, True, 0, 0,
                              True, True, True, True)
        self.ready = ReadyFacts(True, True, True, True, 1000, 0,
                                True, True, 5, False, False, False, False)

    def result(self, **updates):
        facts = {name: getattr(self, name) for name in
                 ("early", "media", "image", "root", "ready")}
        facts.update(updates)
        return evaluate(**facts, expected_size=self.size,
                        expected_digest=self.digest)

    def test_valid_synthetic_contract(self):
        self.assertTrue(early_ok(self.early))
        self.assertTrue(media_ok(self.media))
        self.assertTrue(image_ok(self.image, expected_size=self.size,
                                 expected_digest=self.digest))
        self.assertTrue(root_ok(self.root))
        self.assertTrue(ready_ok(self.ready))
        self.assertEqual(self.result(), "READY")

    def test_early_requires_all_guards(self):
        for name, value in dict(
                board="unknown", kernel_release="wrong", gate_state="registered",
                primary_armed=False, secondary_armed=False,
                visible_block_count=1, persistent_mount=True, active_swap=True,
                default_route=True, ipv6_routes=True).items():
            with self.subTest(field=name):
                self.assertEqual(self.result(early=replace(self.early, **{name: value})),
                                 "HOLD_EARLY")

    def test_media_requires_all_guards(self):
        for name, value in dict(
                gate_state="waiting", sd_card_type=False, expected_partition=False,
                block_read_only=False, all_blocks_read_only=False,
                identity_verified=False, ext4=False, clean=False,
                mount_read_only=False, no_journal_replay=False).items():
            with self.subTest(field=name):
                self.assertEqual(self.result(media=replace(self.media, **{name: value})),
                                 "HOLD_MEDIA")

    def test_image_exact_identity_and_bytes(self):
        for name, value in dict(
                name="wrong/rootfs.ext4", regular_file=False, symlink_in_path=True,
                size=self.size - 1, digest="0"*64).items():
            with self.subTest(field=name):
                self.assertEqual(self.result(image=replace(self.image, **{name: value})),
                                 "HOLD_IMAGE")

    def test_image_invalid_parameters(self):
        for size, digest in ((0, self.digest), (True, self.digest), (-1, self.digest),
                             (self.size, "A"*64), (self.size, "0"*63),
                             (self.size, None)):
            with self.subTest(size=size, digest=digest):
                self.assertFalse(image_ok(self.image, expected_size=size,
                                          expected_digest=digest))

    def test_root_sole_readonly_whole_loop(self):
        for name, value in dict(
                loop_number=1, loop_read_only=False, exact_backing=False,
                source_read_only=False, offset=512, size_limit=512,
                inner_ext4=False, inner_clean=False, inner_read_only=False,
                no_journal_replay=False).items():
            with self.subTest(field=name):
                self.assertEqual(self.result(root=replace(self.root, **{name: value})),
                                 "HOLD_ROOT")

    def test_final_requires_real_observation_flags(self):
        for name, value in dict(
                same_boot_session=False, pid1_systemd=False, target_active=False,
                restricted_ssh_active=False, status_uid=0, failed_units=1,
                run_tmpfs=False, watchdogs_armed=False, panic_seconds=0,
                persistent_writable_mount=True, active_swap=True,
                default_route=True, ipv6_routes=True).items():
            with self.subTest(field=name):
                self.assertEqual(self.result(ready=replace(self.ready, **{name: value})),
                                 "HOLD_READY")

    def test_strict_types(self):
        self.assertFalse(early_ok(replace(self.early, visible_block_count=False)))
        self.assertFalse(media_ok(replace(self.media, block_read_only=1)))
        self.assertFalse(root_ok(replace(self.root, loop_number=False)))
        self.assertFalse(ready_ok(replace(self.ready, failed_units=False)))

    def test_first_failure_not_masked(self):
        self.assertEqual(self.result(early=replace(self.early, primary_armed=False),
                                     root=replace(self.root, loop_read_only=False)),
                         "HOLD_EARLY")
        self.assertEqual(self.result(media=replace(self.media, clean=False),
                                     ready=replace(self.ready, failed_units=1)),
                         "HOLD_MEDIA")


if __name__ == "__main__":
    unittest.main()
