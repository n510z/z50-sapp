# SAPP resume-r1 — booting the corrected copy of the firmware

[Русская версия](resume-r1-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r1\README-RU.md.

**Not verified on the camera.** NOR is not written: the fix lives only in RAM until power-off.

## Rationale

filelog-r3 on the camera (17.11) reached mark 6: the card driver comes up again, PIO writing works, the WN bytes matched, the 7 MiB NOR→DDR copy is correct, the patches are applied. Only the start was missing.

## How resume-r1 differs from recovery-r1 (which did not start on the camera)

recovery-r1 jumped into the copy directly from the bootloader. The bootloader's standard path to the firmware (0xa1ec → 0xa238) does more:

1. deinitialization 0xa17c (card, timer, GIC);
2. stack 0x04008E00 and **0xa838 — the handover of both DDR controllers (0x2002E000/0x2004E000, 0x2002x800/0x2004x800)**;
3. the jump of both cores through 0x12a5c;
4. the firmware first of all calls **0x10020394 — its own initialization of PLL, clocks and DDR** (from NOR, stack 0x04008F00).

recovery-r1 had neither 0xa838 nor 0x10020394 (the call is removed in the copy so that the firmware would not reconfigure the DDR from which it itself executes). So the firmware started on the bootloader clocks — the probable cause of the hang.

resume-r1 repeats the standard path: the same steps 1–2, then it itself calls 0x10020394 from NOR (as in a normal power-on; on the camera this was already done by SAPPSTEP), **copies again** the 7 MiB into the just reconfigured DDR, compares the copy with NOR, applies the patches, turns the LED off (as the bootloader does) and sends both cores through 0x12a5c to the entry that enables the MMU with the corrected table and jumps to 0x10020000.

## How to read the LED

| What is seen | It means |
|---|---|
| 1, 2, 3, 4, 5 | as in r3: card, FS, second stage, log found (log entries 2…7 follow) |
| 6 | the log is closed (mark 7), the bootloader deinitialization begins |
| 7 | 0x10020394 returned: clocks/DDR configured by the firmware |
| **the LED went out** | the copy is verified, control handed to the firmware |
| a group N repeats | an error: 1–7 as in r3, **8** — the re-copy did not match NOR (the firmware does not start), **9** — the bootloader deinitialization returned an error |
| lit after group 6 | a hang in 0xa17c/0xa838/0x10020394 |
| lit after group 7 | a hang during the re-copy |

If the LED went out: wait 30–60 s for the screen/response to buttons. If the screen appeared — **flash nothing**, report first. The repair lasts until power-off; for a permanent repair a verified way of updating NOR is needed, that is a separate step.

`BOOTLOG.BIN` after the start should contain mark 7 (if the start reached group 6).

## Card preparation

```powershell
powershell -NoProfile -File .\prepare-card.ps1 -CardRoot E:\
```

Starting: **Playback + Menu + OK while inserting the battery**.

## Tests

17 Unicorn tests (`tests.json`), including: the order of the handover steps (0xa17c → 0xa838 with stack 0x04008E00 → 0x10020394 with stack 0x04008F00 and masked IRQ/FIQ → 0x12a5c); after 0x10020394 the model **zeroes the DDR** — the test proves that the start runs from the new copy; the copy = WN with 25 patches, the 18 hooks = WM; the MMU is enabled, TTBR0 = 0xCC430000, the entry descriptors and 0x101AAAC6 are correct; the second core goes from the bootloader wait loop to 0x10020000; with a corrupted re-copy — code 8, no jump; with a deinitialization error — code 9. The diagnostic build filelog-r3 is pinned by a hash test (byte for byte the one that passed on the camera).

ROM functions, 0x10020394 and the controllers are **simulated**. Operation on the camera is not proven.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`resume_asm`), `test_sapp_filelog.py`. The previous sources are in `../filelog-r3/src/`.
