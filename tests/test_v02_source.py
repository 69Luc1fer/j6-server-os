"""Offline release-scope checks; no services, device, network or root access."""
import pathlib
import unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
V = ROOT / "v02"
EXPECTED = {
    "README.md",
    "runtime/return-supervisor.c", "runtime/status", "runtime/attest-v02",
    "runtime/memory-snapshot", "runtime/sshd_config.aria",
    "fixtures/net/tailscale-test.sh", "fixtures/net/dhcp-hook.sh",
    "fixtures/net/common.sh", "fixtures/net/dhcp-test.sh",
    "fixtures/net/veth-tx-off.c",
    "fixtures/bot-ptz/curl-entry", "fixtures/bot-ptz/test.sh",
    "fixtures/bot-ptz/setup.sh", "fixtures/bot-ptz/mock.rs",
    "fixtures/adguard/fixture.rs",
    "units/aria-ram.target", "units/aria-sshd.service",
    "units/aria-ready.service", "units/aria-memory.service",
    "units/aria-memory.timer", "units/aria-v02-attest.service",
    "units/aria-v02-net-probe.service", "units/aria-dhcp-test.service",
    "units/aria-tailscale-test.service", "units/aria-bot-ptz-test.service",
    "units/aria-adguard-test.service",
}

class SourceScope(unittest.TestCase):
    def test_allowlist(self):
        self.assertEqual({p.relative_to(V).as_posix() for p in V.rglob("*")
                          if p.is_file() or p.is_symlink()}, EXPECTED)
    def test_text_only_and_no_executable_modes(self):
        for rel in EXPECTED:
            with self.subTest(file=rel):
                p = V / rel
                self.assertFalse(p.is_symlink())
                self.assertFalse(p.stat().st_mode & 0o111)
                self.assertNotIn("\x00", p.read_text(encoding="utf-8"))
    def test_private_network_fixtures(self):
        for name in ("bot-ptz", "adguard", "tailscale", "dhcp"):
            with self.subTest(unit=name):
                self.assertIn("PrivateNetwork=yes", (V / "units" /
                    f"aria-{name}-test.service").read_text())
    def test_qemu_only_supervisor(self):
        source = (V / "runtime" / "return-supervisor.c").read_text()
        self.assertNotIn("J6_LIMIT", source)
        self.assertNotIn("samsung,j6lte", source)
        self.assertIn("linux,dummy-virt", source)
        self.assertIn("ARIA_RETURN_WRONG_BOARD_OR_KERNEL", source)
    def test_ssh_template_no_password_or_root(self):
        config = (V / "runtime" / "sshd_config.aria").read_text()
        for line in ("PasswordAuthentication no", "PermitRootLogin no",
                     "AuthenticationMethods publickey", "DisableForwarding yes"):
            self.assertIn(line, config.splitlines())

if __name__ == "__main__":
    unittest.main()
