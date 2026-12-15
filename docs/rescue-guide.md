# Step-by-step Z50 rescue through SAPP

[Русская версия](rescue-guide.ru.md)

The procedure for rescuing a bricked Z50 via service card boot. Builds on
[what-is-sapp.md](what-is-sapp.md). **Read the critical rule first.**

---

# ⚠️ THE MAIN RULE: BUTTONS — BEFORE THE BATTERY

## ON A BRICK, PRESS THE 3 BUTTONS **BEFORE** INSERTING THE BATTERY

**The order (learn it verbatim):**

1. Power switch — **OFF**.
2. Insert the **rescue card** into the slot.
3. **Hold down the three buttons: Playback ▶ + MENU + OK.**
4. **Insert the battery while still holding the buttons.**
5. Keep holding for a few more seconds; when the **card-slot LED blinks** — release.

**Why:** the EX MCU checks the buttons **only inside the power-up procedure** and releases the
main CPU reset in that same procedure. On a brick, MAIN is often **already powered and stuck in
the bootloader loop** from the moment the battery went in — so flipping ON **does not re-run**
the procedure, the buttons are never read, and the "hold buttons and switch on" approach stays
silent. Proven on the Z5 (WonderLantern/z5-sapp-rescue, 2026-12-02); for the Z50 it agrees with
our EX MCU model (buttons live only on the EX MCU, scanned during the power procedure; the
Playback+MENU+OK combination was confirmed on a healthy camera on 17 Nov 2026). **This buttons-before-
battery order has not yet been exercised on an actually bricked Z50** — we never had such a brick;
the rule is adopted preemptively and is mandatory.

The combination belongs to the EX MCU "wake keys" set {0x0B,0x0D,0x0E,0x0F,0x10,0x11,0x12,0x13,
0x14} (Playback = 0x11?); it drives the EX MCU line → the port-7-bit-9 pin (`0x0428201C`) → the
early boot gate at `0x100126B4` opens the service SD-boot path.

Signs the gate worked: the card-slot LED blinks/stays differently from a normal boot (the payload
drives the LED itself), and `BOOTLOG.BIN` on the card appears or changes.

---

## What to put on the SD card (the rescue kit)

Card: **FAT32**, all files **in the root**, 8.3 short names **without LFN** (create via the build
script, not Windows Explorer). The builder is listed for each item.

### Basic kit "path check" (always safe)

| File | What it is | Minimum |
|---|---|---|
| `SAPP.BIN` | bootloader bootstrap stub (<512 B): card re-init, mount, reads the second stage | required |
| `LNXSTG.BIN` | second stage: loads kernel/DTB/initramfs (Linux kit) or your code | per task |
| `BOOTLOG.BIN` | single-sector PIO journal of the loader (template file, seed) | required |
| `ZIMAGE`, `Z50.DTB`, `INITRD.GZ` | Linux kernel, device tree, initramfs (Linux kit) | optional |
| `KERNLOG.BIN` | kernel journal (512 sectors, template file) | optional |

Built by `tools/build_sapp_linux.py` (dependencies and canonical location —
[../tools/README.md](../tools/README.md)); memory layout — `tools/sapp1-layout.json`
(zImage 0xa2000000, kernel 0xa0008000, dtb 0xa8000000, initramfs 0xa8100000).

A minimal probe (just to check the boot ROM reached the file): any `SAPP*.BIN` file ≥17 bytes
with a valid record; the `SAPPPROBE.BIN` probe (33 B, address 0) is designed to blink forever.
**A silent probe = the boot ROM did not reach the card** — the SAPP path is not broken, the
gate/power is (see the FAQ).

### "MAIN rescuer" kit (modelled on z5-sapp-rescue; NOT implemented here yet)

| File | What it is |
|---|---|
| `SAPP.BIN` | your NOR rescuer (reads the card, compares against NOR, writes only differing blocks) |
| reference firmware file | the **renamed** stock image (so the menu updater does not pick it up), e.g. `RECOVER.BIN` |

Requirements for such a rescuer — the 10-point checklist from z5-sapp-rescue, see
[forbidden-operations.md](forbidden-operations.md) §"NOR-writer checklist". Without the checklist
**do not put such a file on the card**.

## The rescue procedure, step by step

1. **Diagnosis** (before any cards): does the camera show any sign of life? See [faq.md](faq.md):
   - zero reactions, a single LED flash on battery insertion → this is **not a MAIN brick**, SAPP
     is unreachable, follow the "does not power on at all" ladder;
   - it powers on but hangs / black screen / firmware error → MAIN brick, the SAPP path is your
     option.
2. **Build the kit** on a healthy PC; verify the SHA-256 of every file.
3. **Accept the kit on a healthy camera** (if you have one): the same `SAPP.BIN` must run and hand
   the camera back to a normal boot. A "validated" card is one you can trust.
4. **Buttons BEFORE the battery** (see the rule above). Hold until the slot LED blinks.
5. **Read the journal**: eject the card, put it in a PC, run
   `python tools/read_z50_card.py E:\` (card drive letter) — it decodes BOOTLOG.BIN and writes
   KERNLOG.TXT. Code 0 = SAPP never wrote (gate did not trigger / wrong button order);
   0x20 = loader running; 0x21 = DDR window alive; 0x80–0x8D = reading files; 0x90–0x93 =
   handover.
6. **Iterate**: changes are made only by rewriting files on the card; **the NOR is not touched**;
   power between attempts follows the "buttons before battery" rule.

## LED codes (our Linux SAPP kit)

Single-pulse groups: **1** = running; **2** = card init; **3** = mounted; **4** = `LNXSTG.BIN`
read; **5** = `BOOTLOG.BIN` located; **flicker** = reading files; **steady on** = jump done (the
kernel writes its own marks next). **A repeating group N = loader error N**: 1 card init,
2 mount, 3 LNXSTG, 4 BOOTLOG open/read, 5 sector unseen, 6 PIO read ≠ file, 7 PIO write, 9 file
open, 10 read error/short, 11 file too long, 12 CRC32, 13 DDR window check.
(The full 0x0F…0xE3 mark table is in the header of `tools/read_z50_card.py`.)

## Safety practice during a rescue

- Battery: **genuine Nikon, fully charged in an external charger** (battery-authentication failure
  is the #1 cause of the "single flash" symptom — that is not a MAIN brick).
- Every attempt is a cold start. Between attempts remove the battery for ~10 s (full EX MCU reset).
- Nothing but the card files changes: the SAPP path **does not write the NOR** (a payload would
  only do that if you wrote it that way — then apply the NOR-writer checklist).
- The card stays the only medium: journals are written by PIO into pre-created template files
  (`BOOTLOG.BIN` 1 sector, `KERNLOG.BIN` 512 sectors) and read by any card reader.
- Run every new build in the emulator (the **z50-qemu-emulator** repository) before touching the
  camera.
