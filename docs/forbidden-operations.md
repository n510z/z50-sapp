# Forbidden operations: what kills cameras

[Русская версия](forbidden-operations.ru.md)

This is a mandatory policy. It is assembled from three sources: (1) the **ArcaneLantern safety
policy** (their AGENTS.md, adopted after they lost a camera on 2026-11-28 — a loader installed on
flash without emulation went into a boot-loop); (2) **incidents in our own workspace** (what has
actually hung or broken cameras); (3) the **NOR-writer checklist** of WonderLantern/z5-sapp-rescue.
A separate adaptation for the emulator tree exists in the workspace (see "Provenance").

---

## 1. Operations that HAVE ALREADY killed or hung cameras (ours and others')

| Operation | Outcome | Source |
|---|---|---|
| **A live RAM write of the video-mode table** | killed a Z5 (unrecoverably) | external incident, adopted as precedent |
| **Writing RAM_PD wholesale** (`0x04281058`/`0x0428105C` ← 0) | **hung our Z50 hard**: green LCD, USB gone, battery pull required; stock has both words = 0, Linux 0x61C80000/1 — RAM_PD has nothing to do with the task, "leave it alone entirely" | our incident, 2026-11-30 (Bluetooth bring-up) |
| **A persistent loader on flash without emulation** | boot-loop, camera unreachable over USB → lost | ArcaneLantern incident, 2026-11-28 |
| **Calling the vendor SD driver with the MMU on** | NOR commands land **past the flash, in RAM** (the 0x10000000 page is mapped to RAM) — a write into nowhere | z5-sapp-rescue warning (verified by them) |
| Blind "flash — fail — flash" cycles (~70 in a row here) | unacceptable; the rule: **build a live USB debugger first**, then experiment | project rule, 2026-11-02 |
| USB recording of 4K on a build whose 4K hangs | cascading USB-stack hangs | our S71/S75/S76 experience |
| Debug hooks that also fire in photo mode | brick risk — hooks MUST act **in movie mode only** (state[0]==1) | our rule, 2026-11-02 |
| Writing into the EG image (the firmware code region) | the region is read-only for the CPU: a guest store → data abort (proven in QEMU); all the more so in live firmware | our proven fact |
| Flashing the EX MCU module from the container | the per-device calibration banks are **zeroed** in the container module — loss of the unit's calibration | our analysis, 2026-11-20 |

## 2. ArcaneLantern forbidden categories (adapted for all persistent/boot-time code)

Applicability rule: as soon as code **survives a power cycle** and starts by itself, it falls under
this list entirely (SAPP payloads, services, hooks). A RAM-only kit sent over USB that disappears
when the battery is pulled is not bound by this list, but §1 still applies.

A loader is **built so that the forbidden things are physically unreachable**, rather than
"checking a list and refusing" (a refusal list always misses something).

Allowed ONLY:
- to read anything;
- to write its own files on the RAM disk (journal, marks, results);
- to write camera memory only through step libraries pinned by **SHA-256**, at pinned sites,
  with old-value guards;
- to create/delete its two counter files on its own partition;
- to **remove itself** (see the self-removal rule below).

Forbidden (categories; names from the Sony FX2 firmware — our firmware has the same tools under
similar names, **the category is the rule, the names are examples**):

| Category | Examples | Why |
|---|---|---|
| Format and partition tools | `mkdosfs`, `pformat`, `ud_fsys_format`, `ud_nor_pformat` | wipes a partition / the table / the boot snapshot |
| Raw block writes | opening any `/dev/nflasha*`, `/dev/mmcb*` for writing | bypasses every file-level check; `mmcb` is the user's footage |
| Firmware and loader writers | `loader_writer.sh`, `ud_*_firmup.elf`, the coprocessor NOR write path | a half-written loader/NOR is the unrecoverable case |
| Boot configuration | `dmode`, `preload`, `tmode`, `updater/*`, `change_mode.sh` | `dmode=0` stops the camera application starting at all |
| Settings backup | `Backup.bin`, `NsBkSet.elf`, `bk.elf` | holds the boot-mode value and every camera setting |
| Any other flash file | everything in `/etc`, `/var`, `/setting`, `/cert`, `/lens`, `/system` | kernel, initrd, certificates, lens data |
| Rewriting its own hook at boot | editing `ld.so.preload`/the hook library (deleting for removal is allowed) | a hook cut short kills every program the camera starts |
| Mounts | remount `/usr`/root read-write; mounting flash partitions; unmounting anything; mounting the card read-write | opens the read-only system to writes / corrupts the card under the camera's own reader |
| Kernel and process control | `insmod`, `rmmod`, `reboot`, `poweroff`, `kill`, sysrq, sysctl, `/dev/mem` | can stop the camera or change kernel behaviour |
| Running anything from the card | scripts/libraries/paths/arguments from the card | the card is data only |
| Network and USB | `sshd`, `dhcpd`, changing the USB mode, service-mode commands | opens the camera to others / changes its state |
| More than one helper | starting a second helper or a shell with outside arguments | this is exactly what caused the boot-loop |

**Self-removal rule:** a loader must be able to remove itself and return the camera to stock
**without a computer**: (1) first delete the thing that makes the camera load it (a single
operation, safe under any number of parallel programs); (2) then delete its own files in its own
folder. **Rule A:** two cold boots in a row with no SD card → the loader removes itself.
(A cold boot = starting from full power-off; OFF→ON with the battery inside is a suspend/resume
and does not count.)

**Guards on every write:** write only when the stock bytes match 100%, read-back after writing,
auto-undo, steps only against pinned SHA-256. Also: rejected / unknown / emulation-error outcomes
are reported as they are; "the native reader returned the expected bytes", "QEMU booted" or
"remaining time displayed" are **not proof that recording works**.

## 3. The NOR-writer checklist (from WonderLantern/z5-sapp-rescue; mandatory for a MAIN rescuer)

1. **The rescue card is prepared and accepted in advance on a healthy camera**: the rescuer + the
   reference firmware file (renamed) are on it; the healthy-camera run must show zero differences,
   zero writes and a correct hand-back.
2. **Identify the bootloader first**: the rescuer calls boot functions at fixed addresses — verify
   the CRC-32 of the boot region (for the Z5 version we verified it was `0x3A49FEA7`; for the Z50
   use the HWBOOT dump as the reference); on mismatch — stop, call nothing.
3. **The reference file**: its size and CRC must equal the values compiled into the rescuer,
   otherwise not a single byte is written.
4. **The range is locked**: only MAIN blocks are writable; boot blocks, settings and calibration
   are forbidden **at the code level** (compile-time + runtime, double-checked).
5. **Difference mode**: compare block by block, write only differing blocks; on a healthy camera
   that is zero writes by definition.
6. **Write per the datasheet**: the same command sequences and bus timing as the chip and the
   vendor driver; read-back byte-for-byte after every write; on failure retry once.
7. **Never hand over unsafely**: jump into MAIN only after the whole MAIN verifies; otherwise loop
   with an error code on the LED — never jump into a bad MAIN.
8. **Offline verification first**: run the entire path in an emulator (Unicorn/QEMU) against a real
   boot dump, covering: dead MAIN at start, power loss mid-write, wrong file, wrong range, mount
   failure.
9. **Full backup before and after**: read the whole NOR twice, compare, then compare block-wise
   against the pre-rescue backup.
10. **A journal on the card**: a brick has no USB — log the whole process into a journal file on
    the card (PIO write into a template) and read it with a card reader.

## 4. Rules specific to the Z50 SAPP path

- The SAPP path **by itself does not write the NOR** and cannot brick the camera: any error →
  infinite blink → remove the card → normal boot. Only payload code is dangerous — hence §1–§3.
- **Flash modified firmware only through the stock menu** (a bare `eg1630_*.bin` module is proven
  by wonder-lantern; a full container — by the SHA1+K8 header signature we reproduced). SAPP is
  not an updater: the boot ROM has no full NOR erase/write/verify protocol and no updater launch.
- **Do not experimentally flash the EX MCU** (see §1, calibration).
- Run every build in the emulator before touching the camera: the **z50-qemu-emulator** repository.
- On a brick: the "**buttons before battery**" order is mandatory
  ([rescue-guide.md](rescue-guide.md)).

## Provenance

workspace: [`emulator/AGENTS.md`](https://github.com/n510z/z50-qemu-emulator/blob/main/workspace-2026-12-16/AGENTS.md) (the emulator-tree adaptation of the policy);
[`Z:\proshivka\mv10\docs\`](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/docs) (incidents, doc 32); WonderLantern/z5-sapp-rescue (the NOR-writer
checklist).
