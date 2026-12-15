# 19. Z50 brick: diagnosis and recovery ladder

[Русская версия](19-brick-recovery.ru.md)

> Archival document. Original: [`Z:\proshivka\mv10\docs\19-BRICK-RECOVERY-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/19-BRICK-RECOVERY-RU.md), 2026-11-17.

> Correction of 17.11 after checking the binaries: the statements below about the "complete" SAPPSTP6 and the impossibility of the button entry are outdated. In STP6 a wrong branch, a wrong patch address, and an uninitialized TTBR0 of the second core were found. See [audit 20](20-sapp-audit.md). These defects are verified against the code; the exact cause of the last hardware stop is not yet measured.

Date: 2026-11-17. Summary of the incident and all checked paths. Companion docs:
[17-SAPP-BOOTLOADER](17-sapp-bootloader.md), [18-EXMCU-POWER](18-exmcu-power.md).

## 1. Incident timeline

| Date | Event |
|---|---|
| 17.11 (night) | Another AI built EG1630WN ("S155-LOG"): hooks on ldrex/strex in the pool 0xd0388000. The user flashed it |
| 17.11 | The camera stopped powering on: **one flash of the indicator when the battery is inserted, then silence**; zero reactions to USB, card (including with firmware), any buttons/combinations |
| 17.11 | Build SAPPFIX.BIN (RAM repair of WN, QEMU ok) — the launch did not happen: the boot did not reach the card |
| 17.11 | Probe SAPPPROBE.BIN (must give infinite blinking) — **silent** ⇒ boot/detection do not reach the file |
| 17.11 | EX MCU reverse + Unicorn emulation → the power machine fully disassembled |

## 2. Established picture (by the evidence)

```
Battery inserted → EX MCU: flash, start, C9/F bank raised → waits for wake-up
ON lever → (code confirmed) WAKE → POWER-ON handler
   → PRECONDITION: I2C dialog with the PMIC + power line test
   → failure? → the SoC is NOT powered (mode 9; retries >4 → mode 0xA)
SoC: no power → DSC BootLoader not executed → the card is not scanned → SAPP unreachable
```

The single flash = the controller is alive and raised the pre-power. Brick signature (per doc 18 §5):
**the power-on precondition fails — most likely the battery authentication (chip of the original
battery) or the dialog with the PMIC**. Alternative: the button path/router does not carry the WAKE
through (rarer).

What is NOT the cause (refuted): the SAPP mechanism of the boot, the SAPP file signature, the EG part
of the NOR (it does not participate in the early start), "secret buttons" (the boot does not read
them), EX USB commands.

## 3. Recovery ladder (in decreasing cost/risk order)

1. **Original Nikon battery, fully charged in an external charger**; before the attempt remove
   the battery for 10 minutes (resets the failure counter). Insert → ON lever → **hold for 1–3 sec**.
   A non-original/deeply discharged battery is the No. 1 cause of failure with exactly this signature
   (battery authentication check; the precondition §2 of doc 18).
2. Try powering on **with a USB charger connected** (battery inside) — power for the PMIC dialog.
3. If a multimeter is available and the bottom cover is removed — **the voltage on the
   controller's C1 pin** relative to GND (with the battery inserted and while holding ON):
   - **does not rise (~0 V)** → the power-on is rejected at the precondition → battery/PMIC → if a second
     original battery did not help — service with the diagnosis "the controller does not pass the
     dialog with the PMIC";
   - **rises (~3.3 V), the camera is silent** → the controller did its part, the early SoC start is dead
     (NOR/chip power) → service along the NOR line.
   Test points: C1 (the main enable), C9 (pre-power, rises already when the battery is inserted),
   F0/F1/F3/F4 (the latches). For the full sequence — doc 18 §5.
4. A 3.3 V USB-UART adapter on PD5/PD6 (diagnostics): command 1 → EX version; selectors 8/0xA/0xC →
   the mode word: **9 = PMIC failure, 0xA = retries exhausted, 0xB = button not confirmed**. Frame
   format — doc 18 §2. There are no healing commands (verified).
5. **Nikon service** — reflashing/repair via the service interfaces (the controller's USART1/6 or
   the SoC ports). Wording: "it stopped powering on after a firmware update". The checked
   home paths need not be attached, the diagnosis from item 3 is already precise.

## 3-b. Public "echoes" of forced modes (search of 17.11, English/Japanese/Chinese)

SAPP is publicly **documented nowhere** (checked; NikonHacker/nikon-firmware-tools are silent;
the community converges on "dead Z = service"). But user reports give two undocumented combinations,
worth trying (cheap, within the button path §2):

- **MENU + Playback (▶) + ISO — hold for ~10 sec while powering on** (report from BCG Forums, Z9):
  the user claims — forced loading of the firmware from the card (file in the root, slot 1).
- **Delete (🗑) + ISO — until "For" appears on the top LCD** ("format mode" Z8/Z9, setup guides) —
  proves the existence of hidden force modes at Nikon.

Run with a card (FAT32, a stock Nikon file or SAPPPROBE.BIN — blinking will indicate that the boot
reached the card).

## 3-c. Service reflashing: how it is done without replacing the board (search of 17.11)

Confirmation of the user's words: even Simeon Pilgrim (NikonHacker) for his brick got from the
service "replacement of the main board, ~50% of the price" (simeonpilgrim.com/blog/2013/05/23/bricked-my-camera) —
Nikon policy: board swap, not reflash. DPReview (Z5ii): "firmware in between old and new —
typical fix is replacing the entire board".

**How independent shops do it (including Chinese ones, Bilibili videos):**
a programmer (CH341A/TL866) + a clip or desoldering the SPI-NOR on the board → dump → flashing with
a donor image → back. Unofficially: "find the SPI flash (Winbond/Macronix), rewrite it with a
CH341A clip". The exact part number of the Z50 flash is not publicly known (no chip-level teardown;
used boards $130–220 on eBay/AliExpress). Official service manuals with disassembly: Nikon Self
Service Repair (ssr.downloadcenter.nikonimglib.com; exists for Z50II, look at Z50 too).

**Our advantage — the donor image already exists**: the full stock C2.60 (EG area), S144-EG and
the dump of the boot area (HWBOOT-3/4). To flash: the EG area 0x10020000+ (if the boot area is
intact — cross-check with the HWBOOT dump), with a working image EG1630WE/stock. The NOR layout
scheme — doc 08 §8.4.
DIY path: disassembly (iFixit/service manual) → find the SPI NOR near the EXPEED → dump (save it!) →
write the image → reassemble. Or hand it to an independent technician with the targeted task
"rewrite the flash area with this file" — that is cheap, unlike "replacing the motherboard".

## 3-d. SAPP analogs at other manufacturers (search of 17.11) — how theirs is activated

| Brand | Mechanism | Activation |
|---|---|---|
| **Fujifilm** | FWUP*.dat loader from the card (root) | **hold DISP/BACK while powering on** — publicly documented |
| **Canon** | the bootrom re-reads the update card | automatic: card in the camera → pull the battery out and back |
| **Sony A7IV+** | auto-recovery from the card | automatic |
| **GoPro** | reflash from the card root | buttons while powering on |
| **Nikon Z50** | SAPP*.BIN (our reverse, doc 17) | **only the card-detect GPIO** — the boot does not read buttons |

Practical conclusion: "a held button while powering on" is the industry standard (Fuji). On the Z50
the boot does not scan buttons, BUT the physical driver of the card GPIO pin is not confirmed by a
schematic (the EX MCU is rejected, "slot mechanics" — conclusion by elimination). Probes modeled on
the neighbors: (1) Fuji-style — each button one at a time, held while powering on, 10–30 sec, a probe
card inside (blinking = the boot reached it); (2) Canon-style — a card with the stock official
Nikon file in the camera, pull the battery out and back 2–3 times in a row.

## 4. After the revival (memo)

- First of all — a card with `SAPPPROBE.BIN`: the indicator blinks infinitely ⇒ the boot's card path is alive.
- Then SAPP.BIN (format — doc 17 §3–4) allows loading any images into RAM **without reflashing
  the NOR**; `SAPPFIX.BIN` repairs the WN in RAM, after which flash EG1630WM/stock via the standard menu.
- Flash only images built by the verified builders with a CRC remainder of 0; no S155-like
  ldrex amateurism before a review.

## 5. Artifacts

| What | Where |
|---|---|
| Dumps of the NOR boot area (256 KB × 2) | `../evidence/camera/HWBOOT-{3,4}-2026-11-14.BIN` |
| SAPP specification (complete) | doc 17; `../tmp/boot-reverse-notes.md` |
| Probe / SAPPFIX / builders | `../apps/out/sapp/`, `../apps/fwpatch/build_sapp.py` |
| EX MCU: reverse reports | `../tmp/research-2026-11-16/AGENT-{EXMCU-REVERSE,CDSCFLAG-BUTTONS,EXEMU-UNICORN}.txt` |
| EX MCU: emulator, RAM dumps, pin tables, GPIO logs | `../tmp/exemu/` (run_ex1630.py, ram-dump.bin, pin-descriptors.csv, power-tables.txt, *.log) |
| EX MCU firmware | `<workspace>\emulator\firmware\extracted\ex1630_021000.bi` |

## 6. Refinement (17.11, later): is there a path without opening up — no

Checked against the code, without assumptions:

1. **The WN hang is deterministic.** The log155 hooks sit in `power_sm`, `power_transition`,
   `mcu_family1_receive` and others (`apps/fwpatch/build_log155.py`, id 1–18) — they are called at
   every power-on, before USB and the card. The very first call does `__atomic_fetch_add` at
   0xD0388000. Per HWPROBE-4 this area is mapped by the section `CD900000-FFFFFFFF ATTR=14422` =
   Normal, non-cacheable, shareable: the exclusives there go to a global monitor which DRAM does
   not have, STREX always fails → an endless loop. The mode dial, lens, card, buttons, USB do not
   bypass this path.
2. **The bootloader's path to the card is selected only by a pin.** Reset code 0x126B4: bit 9 of
   0x0428201C clear → an immediate jump to 0x10020000 (if what is there is not 0/FFFFFFFF). No magic
   words, warm-reset flags, or EX MCU registers. 0x0428201C is the data register of **port 7 of the
   GPIO of the SoC itself** (descriptor tables: in the bootloader GPIO 0x79, in the main firmware
   GPIO 0x76, input only). Where this pin is routed on the board is not visible from the firmwares;
   it is conditionally not controlled by the EX MCU code (doc 18).
3. **The EX MCU gives no bypass:** all 8 USART2 commands are status ones, the buttons only wake the
   power (doc 18 §2, §4), there is no USB code in it.

**Revision of the §2 diagnosis:** the camera worked with the same battery before the WN firmware and
stopped powering on immediately after it, and the WN contains a construction that is known to hang.
So the cause is the WN hanging at the early start, not the battery/PMIC. Steps 1–2 of the §3 ladder
are free, but the chance is small.

**What actually remains:**
- Nikon service: reflashing the main NOR by service means. Wording: "after
  the firmware update it does not power on, the indicator blinks once when the battery is inserted";
- opening up without soldering (at your own risk): find on the board the contact of the SoC's
  port 7 bit 9 pin and apply a high level to it while applying power → the bootloader will go to
  the card, where `SAPPPROBE.BIN`/`SAPPFIX.BIN` lie. Without a board schematic the contact cannot
  be determined; a mistake can damage the board.

---

## 7. Breakthrough of 17.11 (evening): button combination + SAPPSTP ladder + diagnosis of SAPPSTP4/5

The buttons **Playback + Menu + OK when the battery is inserted** open the card path of the DSC
BootLoader (doc 17). The ladder was verified on the camera: `SAPPBLNK` (104 B) blinks;
`SAPPSTEP`/`SAPPSTP2/3` — the DDR test, DDR-init 0x10020394 (SP=0x04008F00) and the 7 MB copy
NOR→0xCC400000 work (blinks 1–5); files >512 B do not load (the loader's DMA does not complete) →
budget <511 B.

**Why SAPPSTP4/5 did not bring up the EG (found 17.11):** the static page table of the EG
(file offset 0x10000, VA 0x10030000) contains the section 0x7F1 (our stub in SRAM) as a
**faulting descriptor** (value 0x07F10000, bits[1:0]=00). Enabling the MMU → prefetch abort on the
NEXT instruction after `mcr c1`. The EG never started; "constant blinking" = the SoC power cycle
on the EX MCU side (USART2 session timeout → voltage relay → repeat). Also, in STP4 three patches
from the verified set of build_sapp.py were missing.

## 8. SAPPSTP6.BIN — the complete set (17.11, build ae336625…)

`../apps/out/sapp/SAPPSTP6.BIN` (492 B, sha256 9155a0e48c0ec052…) + builder `../tmp/build_stp6.py`.

Path: the SAPPSTEP prefix (verified) → the 7 MB copy → 7 patches from the pool → sections 0x100–0x106 →
FLAG release of core 1 → MMU → jump 0x10020000. Patches of the RAM copy:

| # | copy address | value | meaning |
|---|---|---|---|
| 1 | 0xCC42BCD4 | NOP | the EG does not switch off our MMU redirect |
| 2 | 0xCC42BDC0 | NOP | the EG does not restart the DDR-init from the DDR copy (hung on the camera) |
| 3 | 0xCC42BFC0 | 0xCC430000 | the TTBR0 literal → the table in the copy |
| 4 | 0xCC5AAAA4 | 0x46144770 | the NOR re-read helper → `bx lr` |
| 5 | 0xCC5AAAAC | 0xB5104909 | the "map-back" → receiver 0xCC400000 |
| 6 | PT[0xD03] | 0xD0314426 | the B bit: the LDREX/STREX of the S155 hooks work |
| 7 | PT[0x7F1] | 0x7F10C426 | the identity SRAM of the stub — **the main fix of STP4** |

The sections are written with the original firmware attributes (0xC426). Core 1 waits for the FLAG
0x5A50AA55 at 0x7F1007F0, then passes the common mmu_on and jumps into the EG (the EG entry itself
spreads the cores: core1 → 0x1002BF90). Expectation on the camera: 3 blinks of the prefix → the EG
loads → the screen/USB live. After that — flash EG1630WM.BIN (clean, QEMU-verified) via the standard
menu to repair the NOR.

## 9. For reference: the EX MCU protocol (fully captured 17.11)

- **SoC-side transport**: synchronous serial channels 0/1 of the block 0x2c0a0000/0x2c0a0100
  (+0x00 TX word 16 bit, +0x04 RX, +0x14 status, +0x28 ack, +0x3c mode, +0x64 start);
  the native driver 0x100690xx–0x100697xx (the initialization sequence captured from the trace
  lv-step45: +0x0C=0x2b, +0x10=0xf00, +0x08=2, +0x34=0x990, +0x4C=0x808, +0x64=1).
  The statuses of the EX line are also visible in GPIO 0x04282014 (bit 9 tx_ready, 10 rx_avail, 15 tx_ack).
- **Frame** (256 B, LE words): [0]=channel (1=system), [1]=seq, [2:4]=len, payload from +8
  ([8]=cmd), [0xFC]/[0xFD]=1, [0xFF]=0xFF−sum([0..254]).
- **Boot handshake SoC→EX** (from the trace): cmd 1 (version, 0x18), cmd 8 (selector), cmd 0xA,
  cmd 0xC; the EX answers with id 2 (02.10.00 / "Z 50").
- **EX CDSC flag** ([0x2000F8C6]): cmd 6 (a status block of 0x6A B) with [0x5C]≠0 → event 4 →
  0x8000 → 0x0802D658 writes the flag+submode and notifies PowMg(0x800); at [5]≠0 the flag=2.
  The power-on itself also sets the flag=1 (verified by emulating the ex1630 in Unicorn, exemu2/ex_feed.py).
- Full reverse of the EX side: `../tmp/research-2026-11-16/AGENT-{EXMCU-REVERSE,CDSCFLAG-BUTTONS}.txt`.

## Provenance

- `<workspace>` — the research working space [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
