# USB recovery from Linux (DWC3 gadget)

[Русская версия](usb-recovery-linux.ru.md)

When our Linux is already running on the camera (loaded through SAPP — see
[rescue-guide.md](rescue-guide.md)), the USB gadget sometimes stops enumerating: on the failed
r72 run DWC3 published `ttyGS0` with **GEVNTADR and GEVNTSIZ both zero** — the event DMA
controller was left without a buffer, and the host sees no device. There is an automatic reviver
for exactly this case.

## The file

- The canonical copy lives in this repository: [usb_recovery_linux.go](../usb_recovery_linux.go).
  Thematically the file is part of the rescue tooling, so it is published and maintained here.
- The [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) repository does not keep its own copy — it builds
  its Linux image with this file and links here. Make changes in this repository.

## What it does

1. Checks the host is a Z50 (`isZ50()`), refuses otherwise.
2. Waits until `/dev/ttyGS0` appears and the UDC state is meaningful.
3. Maps the DWC3 register page (0x2aa0c000, read-only) through `/dev/mem`.
4. Once a second (up to r102; since the linux-r103-ui kit — once every 3 s: each read of the
   state wakes the DWC3) reads `/sys/class/udc/2aa00000.usb/state`. If enumeration is "stuck" (states
   `not attached` … `addressed`) while GEVNTADR (+0x400) and GEVNTSIZ (+0x408, low 16 bits) are
   **both zero** — that is the empty event buffer:
   - the first 2 attempts and the first 8 seconds are observation and logging only;
   - then `soft_connect`: `disconnect` → 350 ms pause → `connect`; the bound driver re-arms its
     own DMA buffer and enumeration proceeds.
5. Prints structured log lines (`stage=usb.state`, `stage=usb.event-buffer-empty`,
   `stage=usb.reconnect`, `stage=usb.reconnect-returned`) — compatible with the r48 journal
   format.

Run it **outside PID 1 and outside the power-switch worker** (note from the source header).
The loop is endless — this is a watchdog, not a one-shot utility.

## Context: why this belongs to "rescue"

- Our on-camera Linux brings up a **USB CDC ACM console with peek/poke** — the only channel for
  diagnostics and RAM edits **on a live camera without any flashing** (Linux r48+: both cores
  SMP).
- The story demonstrates the general principle "USB died — revive it with a soft-connect, not by
  pulling power": after the PTP stack hang (S75/S76) no soft path was left, only a battery pull.
  Keep the USB watchdog in the Linux kit from day one.
- The pre-init UDC state is normal: under SAPP, without the stock clocks, the DWC3 bus master
  (BMU, GEVNTADR, DEPCMDPAR, GDBGBMU) is dead — that is "the normal pre-init state", proven by
  runs r35–r39 (`tools/build_sapp_linux.py` header).

## Related: PTP/USB on stock firmware

The stock camera answers MTP/PTP over USB — a separate diagnostic channel (before a brick and
while MAIN is alive): [ptp-diagnostics.md](ptp-diagnostics.md). On a brick (MAIN never starts)
PTP is **unavailable** — only the SAPP card path works.

## Provenance

workspace: [`linux2/src/usb_recovery_linux.go`](https://github.com/n510z/z50-linux/blob/main/research-2026-12/linux2-r103/src/usb_recovery_linux.go) (the linux-r103-ui kit version: polled every 3 s, 2026-12-06; the repository copy updated 2026-12-07)
workspace: [`линукс/usb_recovery_linux.go`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/usb_recovery_linux.go) (working copy used in the Linux builds,
research series of November–December 2026).
