# tools/ — SAPP build kit and journal readers

[Русская версия](README.ru.md)

Published copies of the scripts that build the SAPP rescue kit (SAPP.BIN + LNXSTG.BIN + boot
journals) and read the journals back from the card after a run. The copies here are byte-exact
snapshots of the working versions; this repository is the canonical place for them.

| File | Purpose | Dependencies |
|---|---|---|
| [`build_sapp_linux.py`](build_sapp_linux.py) | builds the SAPP kit (SAPP.BIN + LNXSTG.BIN + journals) and the second stage; the r1…r48 revision history is in the header | Python modules are in [fwpatch](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/apps/fwpatch). Add that directory to `PYTHONPATH` and install `keystone-engine`. |
| [`z50_service.py`](z50_service.py) | the kernel early-mark service (0xA0002000) + the KERNLOG record decoder; the 0x0F…0xE3 mark table | Python modules are in [fwpatch](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/apps/fwpatch). Add that directory to `PYTHONPATH` and install `keystone-engine`. |
| [`read_z50_card.py`](read_z50_card.py) | card journal reader: `python read_z50_card.py E:\` prints the BOOTLOG/KERNLOG report and writes `Z50REPORT.TXT` and `KERNLOG.TXT` | Python standard library + `klog_v2` + `z50_service` (from this folder) |
| [`klog_v2.py`](klog_v2.py) | KERNLOG.BIN v2 decoder (header sector, console ring, trailer) | Python standard library |
| [`sapp1-layout.json`](sapp1-layout.json) | kit memory layout: zImage 0xa2000000, kernel 0xa0008000, dtb 0xa8000000, initramfs 0xa8100000; LCD reserve 0xdfc00000+4 MiB | — |

Related file in this repository (outside `tools/`):
[`../usb_recovery_linux.go`](../usb_recovery_linux.go) — DWC3 gadget watchdog (soft reconnect on
an empty event buffer), part of the on-camera Linux Go module; see
[../docs/usb-recovery-linux.md](../docs/usb-recovery-linux.md).

What is **not** copied here and why:

- `test_sapp_linux.py` (the Unicorn bench, 21 KB) and the `test_rNN_*.py` series — clock/domain
  debugging iterations, tied to the workspace tree; see the `build_sapp_linux.py` header.
- `session-2026-11-2*/` — kernel-patch scripts for specific revisions (r40–r48), meaningful only
  in the Linux build context (the [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) repository).
- Any `.BIN` — binaries are never stored in this repository by policy; the kit is produced by the
  script.

Quick start (set the import path above; the builder needs the workspace tree):

```bash
python read_z50_card.py E:\        # read the journals from a card after a run
```

## Provenance

workspace: [`линукс/sapp/build_sapp_linux.py`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/sapp/build_sapp_linux.py), z50_service.py, read_z50_card.py,
klog_v2.py, sapp1-layout.json; [`Z:\proshivka\линукс\usb_recovery_linux.go`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/usb_recovery_linux.go) (research series of
November–December 2026, revisions r1…r48).
