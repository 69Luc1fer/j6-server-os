"""Pure synthetic v0.3 review model, not runtime or an attestation parser.

No filesystem, subprocess, networking, kernel or device I/O.
Facts are supplied by a caller; these predicates cannot prove they are true.
The model deliberately separates conditions at the historical early gate,
outer media, image, inner root and ready stages. It models the QEMU profile
only. It does not implement a boot procedure or a hardware write blocker.
"""
from dataclasses import dataclass

KERNEL_RELEASE = "6.15.0-aria-v03-sd-root"
VIRTUAL_BOARD = "linux,dummy-virt"
IMAGE_NAME = "aria-v03/rootfs.ext4"


def _exact_int(value, expected):
    return type(value) is int and value == expected


def _hex_digest(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


@dataclass(frozen=True)
class EarlyFacts:
    board: str
    kernel_release: str
    gate_state: str
    primary_armed: bool
    secondary_armed: bool
    visible_block_count: int
    persistent_mount: bool
    active_swap: bool
    default_route: bool
    ipv6_routes: bool


@dataclass(frozen=True)
class MediaFacts:
    gate_state: str
    sd_card_type: bool
    expected_partition: bool
    block_read_only: bool
    all_blocks_read_only: bool
    identity_verified: bool
    ext4: bool
    clean: bool
    mount_read_only: bool
    no_journal_replay: bool


@dataclass(frozen=True)
class ImageFacts:
    name: str
    regular_file: bool
    symlink_in_path: bool
    size: int
    digest: str


@dataclass(frozen=True)
class RootFacts:
    loop_number: int
    loop_read_only: bool
    exact_backing: bool
    source_read_only: bool
    offset: int
    size_limit: int
    inner_ext4: bool
    inner_clean: bool
    inner_read_only: bool
    no_journal_replay: bool


@dataclass(frozen=True)
class ReadyFacts:
    same_boot_session: bool
    pid1_systemd: bool
    target_active: bool
    restricted_ssh_active: bool
    status_uid: int
    failed_units: int
    run_tmpfs: bool
    watchdogs_armed: bool
    panic_seconds: int
    persistent_writable_mount: bool
    active_swap: bool
    default_route: bool
    ipv6_routes: bool


def early_ok(f: EarlyFacts) -> bool:
    return all((
        f.board == VIRTUAL_BOARD, f.kernel_release == KERNEL_RELEASE,
        f.gate_state == "waiting", f.primary_armed is True,
        f.secondary_armed is True, _exact_int(f.visible_block_count, 0),
        f.persistent_mount is False, f.active_swap is False,
        f.default_route is False, f.ipv6_routes is False,
    ))


def media_ok(f: MediaFacts) -> bool:
    return f.gate_state == "registered" and all(value is True for value in (
        f.sd_card_type, f.expected_partition, f.block_read_only,
        f.all_blocks_read_only, f.identity_verified, f.ext4, f.clean,
        f.mount_read_only, f.no_journal_replay,
    ))


def image_ok(f: ImageFacts, *, expected_size: int, expected_digest: str) -> bool:
    return all((
        f.name == IMAGE_NAME, f.regular_file is True,
        f.symlink_in_path is False,
        type(expected_size) is int and expected_size > 0,
        _exact_int(f.size, expected_size), _hex_digest(expected_digest),
        _hex_digest(f.digest), f.digest == expected_digest,
    ))


def root_ok(f: RootFacts) -> bool:
    return all((
        _exact_int(f.loop_number, 0), f.loop_read_only is True,
        f.exact_backing is True, f.source_read_only is True,
        _exact_int(f.offset, 0), _exact_int(f.size_limit, 0),
        f.inner_ext4 is True, f.inner_clean is True,
        f.inner_read_only is True, f.no_journal_replay is True,
    ))


def ready_ok(f: ReadyFacts) -> bool:
    return all((
        f.same_boot_session is True, f.pid1_systemd is True,
        f.target_active is True, f.restricted_ssh_active is True,
        _exact_int(f.status_uid, 1000), _exact_int(f.failed_units, 0),
        f.run_tmpfs is True, f.watchdogs_armed is True,
        _exact_int(f.panic_seconds, 5),
        f.persistent_writable_mount is False, f.active_swap is False,
        f.default_route is False, f.ipv6_routes is False,
    ))


def evaluate(early: EarlyFacts, media: MediaFacts, image: ImageFacts,
             root: RootFacts, ready: ReadyFacts, *, expected_size: int,
             expected_digest: str) -> str:
    """Return the first HOLD stage or synthetic READY.

    This is in-memory evaluation of provided observations, not an execution
    controller, a production authorization mechanism or a substitute for proof.
    """
    if not early_ok(early):
        return "HOLD_EARLY"
    if not media_ok(media):
        return "HOLD_MEDIA"
    if not image_ok(image, expected_size=expected_size,
                    expected_digest=expected_digest):
        return "HOLD_IMAGE"
    if not root_ok(root):
        return "HOLD_ROOT"
    if not ready_ok(ready):
        return "HOLD_READY"
    return "READY"
