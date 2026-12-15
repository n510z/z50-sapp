# What SAPP is: the service card-boot path of the Z50 bootloader

[Русская версия](what-is-sapp.ru.md)

Analysis date: 17 Nov 2026 (disassembly of the boot NOR dump `HWBOOT-4`, 0x10000000–0x1003FFFF).
This page is the brick-rescue digest; the working source documents are listed at the end
("Provenance").
Labels: **[STATIC]** — proven by disassembly, **[CAM]** — verified on the camera, **[HYP]** — hypothesis.

## The essence

The Nikon Z50 boot ROM (**DSC BootLoader Ver.0.02**) can, on every power-up and **before the main
firmware**, find a file named `SAPP*.BIN` in the card root, load it into RAM and execute it
**instead of** the firmware. This is the only software recovery path that does not require a
hardware NOR programmer.

The file is identified by its name and its last 16 bytes — **no signature, no encryption, no CRC**.
So any code of yours (a rescuer, a Linux loader, a probe) can be built and put on the card without
any cryptography. This applies to the service SAPP file only: the full firmware container is signed,
and that signature has been defeated as well — the analysis:
[fw-signing-service.md](fw-signing-service.md).

## How the boot ROM reaches the card [STATIC]

- Reset: vector table at the start of the boot region; reset word @0x20 → **0x12650** (ARM) → main
  **0xa8c8** → **SD-boot function 0xa244**.
- The early button **gate 1** (at `0x100126B4`, core 0): reads port 7, bit 9 — the word
  **`0x0428201C`**. Bit **set** → full init → SD boot → SAPP; bit clear → fast path: word @0x10020000
  (≠0 and ≠−1) → jump `0x12a5c` straight into the EG firmware.
- The late **gate 2** (inside SD boot, function **0x18c8**): **card detect (CD)** — bit 8 of the word
  `0x2B000010` (SoC GPIO controller). Bit clear → card path; set → "Card not exist.." → normal EG
  boot. The pin source is the **mechanical CD switch of the slot** (derived from the EX MCU
  reverse engineering).
- The buttons are wired **only to the EX MCU** (STM32F407-class, 117 contacts, SwMngCyc loop); the
  SoC receives key frames over frame-link channel 2 only in a running OS. Model: the key combination
  changes an EX MCU output line → the port-7-bit-9 pin → gate 1 opens the service path [residual
  hypothesis; no direct pin control found in the EX MCU code].
- A full string dump of the boot region: **no other card file names exist** — only `SAPP*.BIN`;
  searches for `FIRM/UPDATE/NIKON/.FI` return nothing [STATIC].

## File search [STATIC: function 0x9d28]

The first directory entry where both:

- `strncmp(SFN, "SAPP", 4) == 0` — the comparison is **case-sensitive**;
- `strcmp(SFN + strlen(SFN) − 4, ".BIN") == 0`.

FAT 8.3 SFN, uppercase: **`SAPP.BIN`** qualifies (base name 4–8 characters). The open path is
`"A:" + "\" + (LFN if present, else SFN)` — **create the file without an LFN** (short name only).
The size comes from the directory entry; **size ≤ 16 bytes → "File Size invalid.." → infinite
blink** (the minimum working file is 17 bytes).

## The service record — the last 16 bytes of the file [STATIC: parser 0xa0e4]

| Offset | Size | Value |
|---|---|---|
| +0 | 4 | ASCII **"SAPP"** (53 41 50 50) |
| +4 | 4 | **load address and entry point**, word32 **LE** |
| +8 | 1 | **must be 0x03** |
| +9 | 1 | **0x00 or 0x03** |
| +0xA | 6 | not checked |

There is **no CRC / signature / encryption**. Example record for a load address of 0x81000000:

```
53 41 50 50 | 00 00 10 81 | 03 | 00 | 00 00 00 00 00 00
```

Address check for payload size `S` (0xa140–0xa174): valid if
`A ≥ 0x00100040 and A+S−1 > 0xFF000000`, **or** `A ≥ 0x40000000 and A+S−1 ≤ 0xFFFF0040`.
Rule of thumb: **0x40000000 ≤ A, end ≤ 0xFFFF0040**.

## Loading and the jump [STATIC]

- `seek(filesize−0x10)` → read the 16-byte record → parse; prints "Program Load to 0x<address>".
- `seek(0)` → **the whole file (S = size−16) is read straight to address A**; short read →
  " - failed.." → blink.
- Deinitialization **0xa17c**: D-cache clean, **MMU + I/D caches + BP off**, TLBIALL, unmount,
  card deinit.
- The jump **0x12a5c**: `[0x04008FF0] = address`; 0x12bc0: `[0x04008FF8] = 0xBABEBABE` + SEV; then
  **`bx`** — **the entry point is the load address itself**; bit 0 of the address selects Thumb (1)
  or ARM (0).

CPU state at entry: SVC mode, A/I/F masked, **MMU and caches off** (flat physical map), TLB
invalidated, VBAR=0x14000, GIC enabled, sp≈0x7F011248, lr=0xa5bc (a plain return falls back into
the boot ROM). **Both cores enter the payload**: core 1 parks on the mailbox
`[0x04008FF8] == 0xBABEBABE` and jumps through `[0x04008FF0]`.

Memory: use **DRAM 0x80000000–0xFFFFFFFF** (writes proven on the camera); do **not** occupy boot
SRAM 0x7F000000–0x7F030000. A subtlety for the Linux loader: with the bootloader's own DDR setup
only the window **0xA0000000–0xDFFFFFFF** (1 GiB) answers; the firmware init opens the full
2 GiB — measured on the camera (resume-r5/r11) [CAM].

## Error behaviour [STATIC] — why the path itself is safe

Any error (filesystem call, size ≤16, open/read, short read, deinit) → message printed →
**infinite LED blink** (loop 0xa6b4). **Remove the card** → "File not exist.." → normal EG boot.
**Nothing is ever erased or written** — the SAPP card path by itself cannot damage the camera;
only the code you load through it can (see [forbidden-operations.md](forbidden-operations.md)).

## What SAPP can and cannot do

- Can: run any code of yours from the card in the earliest CPU state (before the OS, before the MMU).
- Cannot "by itself": flash the NOR (the boot ROM has no real updater; its file-write function 0xD3DE
  is a stub returning 0x80002010 — proven on the camera in audit 20); recover a camera whose boot
  NOR block or EX MCU is dead (hardware programmer only, see the FAQ).
- Our use: the **Linux loader** (r48+ on camera: both cores SMP, USB CDC ACM peek/poke console),
  diagnostic probes, and — prospectively — a **NOR rescuer** modelled on z5-sapp-rescue (the NOR
  write protocol has not been captured yet — the main gap).

## Proof on our camera [CAM]

- 17–18 Nov 2026, resume-r1…r13 series: step-by-step debugging via BOOTLOG marks; **resume-r12
  handed control over for the first time** — the camera booted (screen, menu, USB, V2.60).
  Timeline and failure analysis: see "Provenance" (the SAPP builds audit).
- 21–29 Nov 2026: Linux r1…r48 boots through the SAPP loader (`tools/build_sapp_linux.py` here),
  the kernel early-mark journal KERNLOG.BIN is written from the decompressor's first instruction
  (`tools/z50_service.py`, reader `tools/read_z50_card.py`).

## Similar mechanisms at other manufacturers (context)

| Brand | Mechanism | Activation |
|---|---|---|
| Fujifilm | FWUP*.dat card loader | hold DISP/BACK while switching on (publicly documented) |
| Canon | boot ROM re-reads the update card | automatic: card in camera → reseat battery |
| Sony A7IV+ | automatic card recovery | automatic |
| GoPro | reflash from card root | buttons at power-on |
| **Nikon Z50** | **SAPP*.BIN** (our reverse engineering) | **gate 1: buttons before power-up** (port 7 bit 9) + gate 2: card detect |

SAPP is not publicly documented anywhere for Nikon; the MAIN-rescue method for the Z5 was published
by WonderLantern (z5-sapp-rescue), and a bare-metal SAPP environment for the Z30 (same EXPEED 6
class) by WonderLantern/z30-sapp (the authors withdrew the code; the methodology remains).

## Provenance

workspace: [`mv10/docs/17-SAPP-BOOTLOADER-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/17-SAPP-BOOTLOADER-RU.md), [32-SAPP-FW-SIGNING-SERVICE-RU.md](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/32-SAPP-FW-SIGNING-SERVICE-RU.md)
(bootloader and signature analysis), [20-SAPP-AUDIT-RU.md](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/20-SAPP-AUDIT-RU.md) (the builds audit, the resume-r1…r13
timeline).
