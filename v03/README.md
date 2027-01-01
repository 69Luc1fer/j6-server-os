# v0.3 — read-only microSD-backed root

The third historical milestone (24 December 2026) moved the temporary guest
root from RAM to a read-only file on an existing microSD filesystem. It was
a **temporary, single file-backed root experiment**; the stock operating system
provided the initial handoff and independent fallback. It was not an
autonomous cold boot, A/B slot scheme, persistent writable server installation
or partition migration. This release candidate contains selected source
for inspection, not an installer or an image.

## What the historical experiment established

1. The existing RAM control phase started two independent bounded native
   return timers before enabling the storage gate.
2. The storage gate admitted the expected read-only SD partition. An outer
   ext4 mount without journal loading and an exact regular file size/digest
   check preceded a read-only loop-backed inner ext4 root.
3. The existing runtime state moved into the disk-backed guest; systemd became
   PID 1, with runtime state in tmpfs and status-only authenticated SSH. No
   production services or credentials were used inside the experimental guest.
4. The device returned automatically to its prior operating system. Normal
   service health was checked after return, and the original tested root file
   digest was unchanged. No firmware flash or partition-table edit was part of
   this successful v0.3 run. One separately approved regular root file was
   staged on the existing microSD filesystem before this test; this is not a
   claim of zero writes. The normal operating system's own ordinary shutdown
   and boot writes are not ruled out.

### Historical laboratory tests

All five integrated QEMU scenarios passed on the final historical kernel.
Each disposable 1 GiB SD image had identical full-image digest before and after.

| Scenario | Outcome | Historical elapsed time |
| --- | --- | ---: |
| Actual outer ext4 / read-only loop / systemd root transition and restricted status; primary timer return | PASS | 90.87 s |
| Missing root file; hold and authenticated return | PASS | 3.91 s |
| Incorrect expected root digest; hold before loop attachment | PASS | 30.19 s |
| Primary timer process killed; secondary timer returned after root transition | PASS | 101.06 s |
| Synthetic PID1 failure; panic timeout returned | PASS | 35.61 s |

The historical root image was a sparse 512 MiB ext4 file. Offline filesystem
audit passed, direct readback checked file types, ownership/modes and
contents, and the target/service templates passed systemd verification.
The final physical experiment reused the separately verified artifacts.
The raw image, audit records and other binaries are intentionally omitted.

### Historical physical validation

| Measurement | Observed result |
| --- | ---: |
| Temporary USB transport and early isolated gate/status availability | 12.8 s / 13.9 s |
| Disk-backed root confirmed | 42.8 s |
| Authenticated samples, including disk-root proof | 53 / 45 |
| Available guest RAM (no production service load) | 1.778–1.786 GiB |
| Failed systemd units | 0 |
| Automatic stock return and both status health checks | 235.7 s |
| Existing stock service health after return | 5/5 active |
| Full tested root file digest after return | Unchanged |

These are historical run-relative measurements, not public source-candidate
test results or guarantees for another phone. The five stock services were
verified after the return, not run as a production workload in the disk
guest. A prior 4 GB card silently failed to retain attempted writes despite
apparently successful status, and a 32 GB card reported write protection.
The corresponding migration attempt was stopped; its proposed layout was
not installed. Use independent verified media and backups for any future
research. No destructive media test, partitioning or physical handoff path
is provided here.

## Selected source in this release candidate

- `kernel/`: exact historical GPL-2.0-only source diffs and provenance notes;
  no kernel, DTB, build inputs or build scripts.
- `runtime/`: the two AArch64 return supervisors and loop attachment helper
  are **QEMU-only source adaptations** of retained historical code. Each
  rejects the physical profile; the adapted loop helper additionally checks
  the exact virtual profile, kernel release and registered gate before device
  access. The proof helper is narrowed to the virtual profile and avoids
  emitting instance-specific boot IDs or raw route/mount listings. The
  status and SSH templates and four unit templates are reference material,
  without keys or a boot/init/pack/install/launch/controller procedure.
  These helpers are not host tools and must not be executed on the host or
  installed into a live system. They do not constitute complete isolation
  or a hardware write blocker.
- `contract.py`: new pure in-memory model of the expected synthetic early,
  media, image, root and status conditions. It consumes provided facts, does
  not gather evidence, execute any commands, open files, configure loops
  or authorize real operations. Its tests illustrate fail-closed contract
  shape; they are not kernel or hardware verification.

This is a selected historical snapshot with reviewed source adaptations, not
the original physical image, exact complete test harness or full rebuild.
Do not use the earlier v0.1 QEMU packaging example to build v0.3. No original
physical identity, transport identifiers, key material, raw logs, private
artifact pins, writable-image recipes, physical control tools or production
settings are included. The new adapters have only source checks; no fresh
boot or physical run is claimed.

## Offline review

From the repository root:

```sh
python3 -B -m unittest discover -s tests -p 'test_v03_source.py'
```

These tests inspect source scope and exercise the pure synthetic model.
They never touch a loop or block device, start SSH, mount storage, run QEMU,
reboot the host or open the actual historical root file. The earlier v0.1
and v0.2 checks remain separately available. See
[Build and validation](../docs/BUILD.md) and [licensing](../NOTICE.md).

The historical return mechanisms depended on a functioning kernel, and
read-only storage protection cannot guarantee the behavior of internal
media controllers. Persistent writable data, independent cold boot, slot
selection, production services on disk, arbitrary fault recovery and a
clean reproduced build remain outside the v0.3 claim.
