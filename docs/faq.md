# FAQ and troubleshooting

[Русская версия](faq.ru.md)

## Scenario A: the camera "powers on but does not work" (MAIN brick) → the SAPP path

Signs: ON → hang / black screen / firmware error; USB silent or hanging; a card with ordinary
firmware does not help. This is the case for [rescue-guide.md](rescue-guide.md).

**Do not forget: buttons BEFORE the battery.** On a brick, "hold buttons and flip the switch"
often stays silent — the EX MCU checks the buttons only inside the power-up procedure, while MAIN
is already up and stuck since the battery went in.

## Scenario B: the camera "does not power on at all" (a single LED flash) → this is NOT a MAIN brick

Signature: on battery insertion — **a single flash of the indicator, then silence**; zero
reaction to USB, the card, any buttons. Analysis (workspace docs 19/18): the EX MCU is alive and
raised pre-power, but the **power-on precondition for the SoC failed** — most often **battery
authentication** or the PMIC dialogue. In this state the DSC BootLoader never executes and never
reaches the card — **SAPP is unreachable in principle**.

The ladder (by cost/risk; source — workspace doc 19):

1. **A genuine Nikon battery, charged in an external charger**; before the trial remove the
   battery for 10 minutes (resets the failure counter), insert, switch ON, hold 1–3 s. A
   third-party or deeply discharged battery is the #1 cause of this exact signature.
2. Power on **with a USB charger connected** (battery inside) — powering the PMIC dialogue.
3. A multimeter (bottom plate removed): voltage on controller pin **C1** at battery insertion and
   while holding ON. Does not rise (~0 V) → power-on refused at the precondition
   (battery/PMIC). Rises (~3.3 V), camera silent → the early SoC start is dead (NOR/SoC power) —
   service via the NOR route. Test points: C1 (main enable), C9 (pre-power), F0/F1/F3/F4
   (latches).
4. A 3.3 V USB-UART adapter on EX MCU **PD5/PD6** (diagnostics): command 1 → version; selectors
   8/0xA/0xC → mode word: **9 = PMIC failure, 0xA = retries exhausted, 0xB = button not
   confirmed**. There are no healing commands (verified).
5. **Nikon service** — say "it stopped powering on after a firmware update". Nikon policy is a
   board swap; independent shops reflash the NOR with a programmer (CH341A/TL866 + clip;
   **dump first**), and we already hold a donor stock image.

## The SAPP probe stays silent (no blink, BOOTLOG.BIN unchanged)

The boot ROM **never reached the file**. In order of likelihood:

1. Wrong button order — on a brick only "**buttons → battery**" counts; on a healthy camera
   "buttons → ON" also works, but not on a brick.
2. The card: not FAT32; the file is not in the root; an LFN exists (created by Explorer — rebuild
   with the script); the name is not `SAPP*.BIN` (case does not matter for FAT, but the suffix
   must be `.BIN`); the file is ≤16 bytes.
3. Card detect: the card is not fully inserted / a flaky slot (gate 2 = the mechanical CD switch).
4. Battery/power: see scenario B — if the EX MCU never powers the SoC, the boot ROM never runs.
5. The SAPP.BIN build itself is corrupt — verify SHA-256; check the record is valid (`"SAPP"`,
   address, `03`, `00|03`).

## Loader error codes (a repeating group of N pulses)

1 card init · 2 mount · 3 LNXSTG · 4 BOOTLOG open/read · 5 sector unseen · 6 PIO read ≠ file ·
7 PIO write · 9 file open · 10 short read · 11 file too long · 12 CRC32 · 13 DDR window check.
The BOOTLOG mark table (0…0xE3) is in the header of `tools/read_z50_card.py`. Any error is safe:
remove the card → normal boot.

## Frequent questions

**Can the SAPP path itself brick the camera?**
No. The boot ROM only reads the card and executes your code; every error → blink → remove the
card → stock. Only payload code can do damage — hence
[forbidden-operations.md](forbidden-operations.md).

**Can SAPP update/restore firmware?**
"Update" — no (and it is unnecessary: the stock menu accepts a bare `eg1630_*.bin` module and
signed containers). "Restore MAIN on a brick" — yes, but that needs a **NOR rescuer** modelled on
z5-sapp-rescue; ours is not written yet (NOR reads are proven, the write protocol is not).

**Does this work on other Nikon bodies?**
The SAPP path exists at least on the Z5 (z5-sapp-rescue: MAIN-brick rescue proven) and the Z30 —
the same EXPEED 6 class (the WonderLantern/z30-sapp bare-metal environment, code withdrawn).
Each body has its own addresses, button combination and reference image; nothing transfers
"blindly".

**What about the Z50II?**
This repository is about the first-generation Z50 (EG C2.60). Nothing has been verified for the
Z50II.

**Where are the binaries (SAPP.BIN, firmware)?**
They are not and will not be in this repository: `.gitignore` blocks `*.bin`/`*.BIN`. Builds are
produced by the scripts in [tools/](../tools) in this repository; stock Nikon images are never
published.

**PTP stopped answering during diagnostics — what now?**
HRESULT 0x80070079/0x800704C7 = the camera's USB stack hung. Only a power cycle helps (buttons
before battery on the next start). On builds with FEE0/FEE2 — start with FEE2 (no data phase)
next time.

**Why an emulator if there is a real camera?**
Running every build in QEMU (the **z50-qemu-emulator** repository) is a mandatory policy step:
blind flash/rollback cycles (~70 of them) were declared unacceptable, see
[forbidden-operations.md](forbidden-operations.md).

## Provenance

workspace: [`mv10/docs/19-BRICK-RECOVERY-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/19-BRICK-RECOVERY-RU.md) (the "does not power on" diagnosis
ladder), [`Z:\proshivka\mv10\docs\`](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/docs) (docs 17/18/20), the resume-r1…r13 series (November 2026).
