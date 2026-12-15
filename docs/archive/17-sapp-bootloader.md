# 17. SAPP — service loading from the card into the DSC BootLoader (Z50)

[Русская версия](17-sapp-bootloader.ru.md)

> Archival document. Original: [`Z:\proshivka\mv10\docs\17-SAPP-BOOTLOADER-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/17-SAPP-BOOTLOADER-RU.md), 2026-11-17.

> Update 17.11: the button entry Playback + Menu + OK has been confirmed by the user. The old statuses below are historical. Defects of specific builds and the current experimental test stand: [audit 20](20-sapp-audit.md). The old QEMU report does not confirm the current SAPPFIX.

Date: 2026-11-17. Classes: **[STATIC]** disassembly of the dump (addresses are the evidence), **[CAM]** camera, **[UNI]** Unicorn. Source: `../evidence/camera/HWBOOT-4-2026-11-14.BIN` (NOR readout 0x10000000–0x1003FFFF, 256 KB, taken by HWPROBE-3/4 on 14.11, doc 08 §8.4). Full assistant report: `../tmp/research-2026-11-16/` (this file is the canonical digest); working notes: `../tmp/boot-reverse-notes.md`.

Purpose: at every power-on the Nikon Z50 boot, **before the main firmware**, is able to load an arbitrary program from the card and execute it instead of the firmware. This is the only software recovery path that does not require reflashing the NOR.

## 1. How the boot reaches the card [STATIC]

- Reset: the vector table is at offset 0 of the dump; reset = the word @0x20 → **0x12650** (ARM). Controlled walk: 0x12650 → main 0xa8c8 (body 0xb27c) → **the SD-boot function 0xa244**.
- Strings are referenced only by ARM ADR (`add rd,pc,#imm`) with 8-bit-rotated immediates — a blind linear sweep does not find them (references in 0x9c40–0xa6ac).
- Card gate: the function **0x18c8** reads a GPIO pin via 0x86c (device base getter, descriptor in SRAM 0x7F002288) → 0x99c (pin read by number, bank table) → bit 8 of the word `0x2B000010` (SoC GPIO controller). Bit clear → the card path; set → "Card not exist.." → the standard EG boot. Origin of the pin: per the EX MCU reverse (doc 18) — **the mechanical card-detect (CD) switch of the slot**, not the controller.
- Mounting "A:" (root) → opendir → enumeration of the directory entries (FILINFO: SFN @+0, LFN @+0x0e, attrib @+0x20e, fsize @+0x214).

## 2. File search [STATIC — function 0x9d28, called from 0xa320-0xa32c]

The first directory entry for which simultaneously:
- `strncmp(SFN, "SAPP", 4) == 0` (the comparison is **case-sensitive**);
- `strcmp(SFN + strlen(SFN) − 4, ".BIN") == 0`.

FAT 8.3 SFN, uppercase: **`SAPP.BIN`** qualifies (base of 4–8 characters). Open path: `"A:" + "\" + (LFN if present, otherwise SFN)` — it is better to create the file without an LFN.
Size from the directory entry; **size ≤ 16 bytes → "File Size invalid.." → blinking** (file ≥ 17 B).

## 3. Service record — 16 bytes at the end of the file [STATIC — parser 0xa0e4]

| offset | size | value |
|---|---|---|
| +0 | 4 | ASCII **"SAPP"** (53 41 50 50) |
| +4 | 4 | **load and entry address**, word32 **LE** |
| +8 | 1 | **must be 0x03** |
| +9 | 1 | **0x00 or 0x03** |
| +0xA | 6 | not checked |

There is **no** CRC/checksum. Check of address A for payload size S (disassembly 0xa140–0xa174): valid if `A ≥ 0x00100040 и A+S−1 > 0xFF000000`, or `A ≥ 0x40000000 и A+S−1 ≤ 0xFFFF0040`. Practical rule: **0x40000000 ≤ A, end ≤ 0xFFFF0040**.

## 4. Load and jump [STATIC]

- seek(filesize−0x10) → reading the 16-byte record → parsing; printing "Program Load to 0x<address>" (the value is the address from the record).
- seek(0) → **reading the whole file (S = size−16) directly to address A**; `br != S` → " - failed.." → blinking.
- Deinitialization 0xa17c: D-cache cleanup, **switching off MMU + I/D caches + BP** (SCTLR `bic #1,#4,#0x1000`, 0x12a18), TLBIALL, unmounting, deinitialization of the card.
- Jump **0x12a5c**: `[0x04008FF0] = адрес` ; 0x12bc0: `[0x04008FF8] = 0xBABEBABE` + SEV; then **`bx r4`** — the entry = the load address itself, ARM if bit0=0, Thumb if 1.
- CPU state at entry: SVC, A/I/F masked, **MMU/caches off** (flat physical map), TLB flushed, VBAR=0x14000, GIC enabled, sp≈0x7F011248, lr=0xa5bc (the return falls back into the boot). **Both cores enter the payload**: core-1 parks on the mailbox [0x04008FF8]==BABEBABE and jumps to [0x04008FF0].
- Verified RAM for placement: DRAM 0x80000000–0xFFFFFFFF (writing proven by HWPROBE-2); do not occupy the boot SRAM 0x7F000000–0x7F030000.

## 5. Error behavior [STATIC]

Any error (file function, size ≤16, open/read, record write, short read, deinit, EG word 0/−1) → message printed → **infinite LED blinking** (loop 0xa6b4, GPIO via 0x15f4 with delay 0x740(0x6e)). Remove the card → "File not exist.." → the standard EG. Safe.

## 6. Ready-made files

| File | What | Status |
|---|---|---|
| `../apps/out/sapp/SAPPPROBE.BIN` (33 B) | probe: the record is valid, address 0 → it must give infinite blinking if the boot reached the file | **silent on the camera** → boot/detection do not reach it (see doc 19) |
| `../apps/out/sapp/SAPPFIX.BIN` | repair of the RAM copy of the WN firmware (another AI): 22 patches, QEMU run ok | not verified (the camera does not start) |
| `../apps/fwpatch/build_sapp.py` | SAPPFIX builder + specification in the header | ready |

Example record for address 0x81000000:
`53 41 50 50 | 00 00 10 81 | 03 | 00 | 00 00 00 00 00 00`.

## 7. Open questions

- Why replacing only the IMP0 tables gives no bands (see doc 14) — unrelated to SAPP, noted separately.
- The exact polarity of the CD pin is not confirmed by a schematic (the "slot mechanics" conclusion comes from the negative result on the EX MCU, doc 18 §D).
