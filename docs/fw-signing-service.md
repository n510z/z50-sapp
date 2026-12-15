# 32. Z50 firmware flashing / recovery: the container signature is DEFEATED, hidden boot paths, buttons, the EX MCU

[Русская версия](fw-signing-service.ru.md)

> Archival document. Original: [`Z:\proshivka\mv10\docs\32-SAPP-FW-SIGNING-SERVICE-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/32-SAPP-FW-SIGNING-SERVICE-RU.md), 2026-11-20.

Date: 2026-11-20. Answers the question "SAPP: why could the camera not be reflashed right away, are
there hidden button paths, which chip is in charge". Research: the summaries of docs 17–22 +
disassembly of HWBOOT-4 (capstone) + analysis of the `Z_50_0260.decrypted` container + other makers'
cameras. Verification scripts:
`tmp/research-fwupd-2026-11-20/{z50_container_check,strings_scan,adr_scan,gate_disasm2}.py`.
Labels: [STATIC] — static analysis: proven in this 2026-11-20 run from firmware bytes /
disassembly, no code executed; [CAM] — confirmed on the camera; [HYP] and [HYP: …] — hypothesis
(the parenthesis gives the grounds).

## 0. Summary

1. **The signature of the Z50 container header is defeated [STATIC]**: `header[0:0x14] = SHA1(file[0x20:] ‖ K8)`,
   `K8 = seed ⊕ keystream(a=0x13, b=0xDA)`, seed = 8 bytes at **0x10000088 in our HWBOOT-4 dump**
   (`cd2a61f0381b7e90`). We can now rebuild and sign FULL Z50 containers — including multi-module
   ones (EG + EX MCU + _TPT01). This removes the main barrier of "modify the firmware and flash it without pain".
2. **There are NO other card paths in the DSC BootLoader** [STATIC]: a full string dump of the boot
   region shows only `SAPP*.BIN`; no `FIRM/UPDATE/NIKON/.FI` at all. New artefacts of the image head:
   version `0.02` @0x10000080, signature seed @0x10000088, a **`LAPP`** record @0x10000090 (a marker for
   some earlier boot stage — a topic to verify).
3. **The button model is pinned down**: two DIFFERENT gates — the early one (port 7 bit 9, 0x0428201C,
   address 0x100126B4; polarity: bit SET → service path; clear → fast EG start) and the late one
   (card CD-detect, 0x2B000010 bit 8); the CDSC flag lives inside the EX MCU and has nothing to do with
   the boot ROM (the false lead is dismissed). The buttons are physically wired to the EX MCU → model:
   the combination changes an EX MCU line → the port-7-bit-9 pin [HYP: residual].
4. **The EX MCU** is STM32F407-class (its own 512 KiB flash, its image = the container module
   `ex1630_021000.bi`), it is updated by the normal path, BUT in the container module the per-device
   calibration banks are **zeroed out** [STATIC] — do not flash without reversing the updater first
   (the calibration of the specific unit can be lost).
5. Practical conclusion: **modified firmware must be flashed through the normal menu** (the bare
   eg1630 module — proven by wonder-lantern; the full container — we can now sign it), SAPP remains
   the rescue and experimental path.

## 1. The Z50 container — format and signature (fully reverse-engineered [STATIC])

Verified against the `Z_50_0260.decrypted` container (0x1E7DBB0 bytes):

| Field | Value |
|---|---|
| header[0x00:0x14] | SHA-1 digest of the body with a key (see below) |
| header[0x14:0x20] | 12 unknown bytes (preserve from stock) |
| body[0x00:0x20] | 32 spaces |
| body+0x20 | count=3, dirsize=0x90, directory 3×32 B {name[16], off BE32, len BE32, 8 zeros} |
| modules | `ex1630_021000.bi` (0x80002), `_tpt01_0091.bin` (0xAAB4), `eg1630_026000.bi` (0x1DF303A) — all CRC16 check out (residue 0) |
| tail | BE16 packet CRC16 + 14 zeros — checks out |

- Encryption: XOR `T1[i&0xFF]^T2[(i>>8)&0xFF]^T3[(i>>16)&0xFF]` from file+0x20, period 16 MiB; the tables —
  `sources/11ly322_z5-fw-research/keys/z5_xor_tables.json` (**one set for Z5/Z6/Z7II/Z50/Z6II/Z8**).
- CRC: CRC-16/CCITT-FALSE (poly 0x1021, init 0), BE, condition `crc16(data‖CRC)==0`.
- **Signature**: `header[0:0x14] == SHA1( file[0x20:] ‖ K8 )`;
  `K8 = seed ⊕ keystream(a=0x13,b=0xDA) = 3707123c00ac377e`; seed = 8 B @**0x10000088** of the HWBOOT
  dump (doc 08 — NOR class at 0x10000000); `keystream: k[i] = b + a*((i+1)*0x260 + i*(i+1)/2) mod 256`
  (formula `11ly322_z5-fw-research/docs/digest.md:64`). A brute force over 65536 (a,b) pairs against the
  stock header gives exactly one match; the self-test of the formula on the Z5 values passes. Difference
  from the Z5: on the Z50 the SHA-1 covers the WHOLE body from file[0x20] (the 32 spaces included).
- EG module: reset `202f00ea`, `Ver.02.60.00` @module+0x20, a ~12.7 KiB zero "hole" in the tail (space
  for code — the Z5/wonder-lantern trick: their patch lengthens the file by 22,632 bytes, 75 differing
  bytes, CRC recomputed — checked, it checks out).

## 2. Why the update fails after resume-r12 and what the stock updater needs

r12 brought the camera up from a RAM copy of WN with 22 patches; the update to WM failed twice
(doc 20:22): (1) map-back **0x101AAAC0** in the copy was reworked (patch No. 5 of doc 19 §8 — the NOR
re-read is redirected to the DDR copy);
(2) "flash memory of the update program is unavailable" — the staging area **0x12A40000** (FUN_10535482
checks the boot mode at 0x2B200000 before writing there, doc 08 §8.4).
For the updater to work: do not patch map-back/re-read, keep the NOR register routing and staging —
that is exactly **resume-r13** (assembled, not verified on the camera). But now this is needed only for
RAM experiments: permanent flashing goes through the menu path (§3, No. 1–2).

## 3. Table of Z50 flashing methods

| No | Method | What is needed | Status |
|---|---|---|---|
| 1 | **Menu + full container** `Z_50_*.bin` | a signed container | format/XOR/CRC + **signature [STATIC]** — a builder and a round-trip test remain to be written |
| 2 | **Menu + bare module** `eg1630_*.bin` (payload‖BE16 CRC16, residue 0, card root) | the file in the root | **proven on the camera** (wonder-lantern: SETUP → Firmware version; re-flashing 2.60→2.60 goes through; the file name is not strict) |
| 3 | SAPP + RAM (resume series) | Playback+Menu+OK + SAPP.BIN <511 B | up to "the camera powered on" (r12); the updater from RAM — waits for r13 |
| 4 | SAPP + direct NOR writing | our own NOR-writer | PIO reads are proven; the write protocol has not been captured (starting point — the code near 0x12A40000) |
| 5 | Hardware SPI programmer | disassembly, a donor image | the flash part number is unknown (doc 19:80-83); service manual — ssr.downloadcenter.nikonimglib.com |

## 4. DSC BootLoader strings — everything, including the undescribed [STATIC]

Method: a linear sweep + capstone confirmation of ADR references (0x9C40–0xA6AC). The main point:
**except for `SAPP*.BIN` there are no card file names**; searches for `FIRM/UPDATE/NIKON/.FI/A:\`
strings return zero. New findings in the image head (0x10000080–0x1000009F): `0.02` (the boot version,
printed in the banner `<Ver.0.02>`), the **signature seed** @0x10000088, a **`LAPP 03 03 …`** record
@0x10000090 (an 8-byte record in the SAPP style; the SAPP validator does not accept it; no references
from code → a marker for an earlier loading stage — to verify). The other new strings are diagnostic:
`Assert!!`, `Deinit failed..`, `,Card Initialize failed..`, `File Search failed..`,
`File Open failed..`, `File Information Read failed..`, `File Information invalid..`, ` : `, ` bytes.`,
` - done.`, the hex table `0123456789ABCDEF`; the banner `*** DSC BootLoader <Ver.`/`[Device:`/`][Model:`
(the Device/Model strings are substituted from outside the boot region). From the EG part of the dump:
`Ver.02.60.00`, `<< SYSTEM RESTART/REBOOT/SHUTDOWN >>`.

## 5. Button gates and the method for finding combinations

### 5.1 Disassembly [STATIC]

- **Gate 1 (early, reset code 0x100126B4, core 0)**: reads port `0x0428201C` (port 7), bit 9:
  **set → full init → SD boot → SAPP; clear → the fast path**: reads the word @0x10020000,
  if ≠0/−1 → jump `0x12a5c` straight into EG (an infinite loop on empty NOR). The polarity contradicts
  doc 19:138.
- **Gate 2 (late, 0x10018C8 in the SD boot)**: device getter 0x86C → pin 0x99C → bank table →
  **bit 8 of the word 0x2B000010 = card detect (CD)**; result byte @0xE5C75000.
- **CDSC [0x2000F8C6] — a false lead**: it is the EX MCU's own SRAM (0x20000000), a participant of
  cmd 6 and the power machine of a running camera; the boot ROM never sees it. The contradictions of
  doc 19:100/138-143 vs §9 are resolved: three different mechanisms.

### 5.2 The consistent button model [HYP: residual, strong]

The buttons are wired ONLY to the EX MCU (117 pins, SwMngCyc; the SoC receives key frames of channel 2
only in a running OS). When the battery is inserted the EX MCU scans the buttons before the SoC is
powered; a combination from the set of wake-up keys {0x0B,0x0D,0x0E,0x0F,0x10,0x11,0x12,0x13,0x14}
(Playback=0x11?, Menu, OK — doc 18:59-62) changes an EX MCU output line → the port-7-bit-9 pin →
gate 1 opens the service path. No direct control of the pin was found in the EX MCU code
("conditionally not driven") — options: an alternate function of the output, an influence on the
pre-power/reset timing, an unidentified handler.

### 5.3 The method for finding OTHER combinations (listen-only, safe)

1. A SAPP payload sniffer (<511 B): on entry it reads 0x0428201C (bit 9) and 0x2B000010 (bit 8) → a
   "button/combination → gate" table; it writes BOOTLOG.BIN (PIO writes are proven, filelog-r3). The
   channel-2 key frames — through the 0x10245FD6 decoder (the reference samples are captured,
   doc 21:150-153).
2. Runs modelled on the neighbours: Fuji-style (one button at a time, a SAPPPROBE probe card, a blink
   means we got through); a Z9 report: MENU+Playback+ISO for ~10 s — forced card boot; "Delete+ISO" on
   the Z8/Z9 — formatting only, NOT a service mode; the sansmirror arrow combinations — old diagnostic
   screens.
3. Tracing the EX MCU output in the ex-mcu emulator (tmp/exemu) for the reaction to the
   Playback+Menu+OK trio — closes §5.2.

## 6. The EX MCU: chip, firmware, updatability, risks

- Chip: **STM32F407-class** (Cortex-M4F, 512 KiB flash @0x08000000, 256 KiB SRAM @0x20000000) — doc 18;
  the Z30 EX module ex2090 has a byte-for-byte identical vector signature (SP=0x20000C08,
  reset=0x080002B5).
- Firmware: `ex1630_021000.bi` = **a full image of its internal flash** (524,290 B = 512 KiB + 2 B BE
  CRC16, residue 0), version 02.10.00, an A/B marker @0x7FFF0; it is updated by the normal path as a
  separate container module (for the Z5 — also as a bare `EX1650??.BIN` from the card).
- **Risks [STATIC]**: in the container module the per-device calibration banks **MAKE/MODE/INDI
  @0x08004000/0x08008000/0x0800C000 are zeroed out**; it is unknown whether the updater erases them
  when writing — the calibration of the specific unit can be lost. Plus the OTP at 0x1FFF0000+ (the
  authentication policy) and the fact that a bricked EX MCU = the camera does not power on at all.
  **Do not flash the EX1630 until the updater is reverse-engineered for these pages.**

## 7. Other makers' cameras — a summary of the tricks

| Camera | Mechanism / activation |
|---|---|
| Fuji | FWUP*.dat from the card; hold DISP/BACK while switching on (official) |
| Canon | a bootflag from a FIR update → autoexec.bin autoloading; reseat the battery |
| Sony | PMCA (USB), Forced Version Upgrade from SD on cinema cameras; A7IV+ auto-recovery |
| **Sigma fp** | **the factory fpSup shell: 77 commands** (memory/registers/sensor), AutoRun.txt from the card |
| Samsung NX | DEV/CS modes: nx_dev.adj/nx_cs.adj files + a button sequence |
| GoPro | reflash from the card (SD.DAT), the GPL Stubby loader, no signature check |
| Pentax/Ricoh | fwdc240b.bin without encryption; a DEV menu with 425 commands kept in the release |

References — in §9. Conclusion: our SAPP is an architectural analogue of the Fuji path ("the boot ROM
reads the card"), but it is unlocked by a gate pin through the EX MCU, not by the boot ROM reading the
buttons itself.

## 8. Plan (by priority)

1. **Flash WN→WM through the menu with the bare module** (the path is proven): a clean module +
   CRC16-residue 0 → root → SETUP → Firmware version. Before that — a resume-r13 run (the S155 journal
   will confirm a live WN).
2. **A Z50 container builder** (§1): a byte-exact round-trip of the stock file first → then modified
   ones; it opens multi-module packages (EG+EX MCU — with the §6 caveat).
3. The key/gate sniffer (§5.3) — a "buttons → gate" table, closing the §5.2 model.
4. Verification of the `'LAPP'/'0.02'` image head (who reads it; what the `03 03` is).
5. Reverse engineering of NOR writing (for SAPP method No. 4): start at FUN_10535482/0x12A40000,
   registers 0x2B000000/0x28000000.
6. EX MCU: only reverse engineering of the updater (the calibration banks) — do not flash.
7. The Z50 service manual from ssr.downloadcenter.nikonimglib.com (SPI-NOR part number, test points).

## 9. Provenance

The paths in this section live inside the research workspace; they are not part of this repository.

workspace: Z:\proshivka\emulator\firmware\extracted\Z_50_0260.decrypted (local only) (the container verified in §1).
Local: docs 17/18/19/20/21/22; `evidence/camera/HWBOOT-4-2026-11-14.BIN`;
`emulator/firmware/extracted/{Z_50_0260.decrypted, eg1630_026000.bi, ex1630_021000.bi}`;
`sources/11ly322_z5-fw-research/{docs/{format,digest,flashing}.md, keys/z5_xor_tables.json}`;
`sources/wonder-lantern-z50-firmware/`; `sources/Djoulzy_PentaxK1mark2/`; `sources/ottokiksmaler_nx500_nx1_modding/`;
`sources/GoPro-Research/`; the scripts `tmp/research-fwupd-2026-11-20/`.
Web: https://www.fujifilm-x.com/en-us/support/download/procedure-flash ; https://www.magiclantern.fm/forum/index.php?topic=26810.0 ;
https://github.com/ma1co/Sony-PMCA-RE/issues/160 ; https://github.com/ijigen/fpSup ;
https://www.cined.com/sigma-fp-fpsup-mods-add-og4k-open-gate-lossless-cinemadng-gyroflow-data-raw-monitoring ;
https://ssr.downloadcenter.nikonimglib.com/en_US/products/39/Z50II.html (for the Z50 look for the same domain);
https://simeonpilgrim.com/blog/2021/08/07/getting-started-disassembling-nikon-firmware .

The document numbers in the text are the source-tree numbering (folder [`Z:\proshivka\mv10\docs\`](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/docs);
these files are not part of the repository collection):

| In the text | Source file |
|---|---|
| doc 08 | [`08-HWPROBE-AND-LINUX-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/08-HWPROBE-AND-LINUX-RU.md) |
| doc 17 | [`17-SAPP-BOOTLOADER-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/17-SAPP-BOOTLOADER-RU.md) |
| doc 18 | [`18-EXMCU-POWER-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/18-EXMCU-POWER-RU.md) |
| doc 19 | [`19-BRICK-RECOVERY-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/19-BRICK-RECOVERY-RU.md) |
| doc 20 | [`20-SAPP-AUDIT-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/20-SAPP-AUDIT-RU.md) |
| doc 21 | [`21-EMULATOR-BOOT-CHAIN-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/21-EMULATOR-BOOT-CHAIN-RU.md) |
| doc 22 | [`22-LINUX-SAPP-FINDINGS-2026-11-20-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/22-LINUX-SAPP-FINDINGS-2026-11-20-RU.md) |
| doc 32 | [`32-SAPP-FW-SIGNING-SERVICE-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/32-SAPP-FW-SIGNING-SERVICE-RU.md) — this document |
