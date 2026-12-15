# SAPP resume-r7 — DDR setup by the firmware, with cache and phase indication

[Русская версия](resume-r7-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r7\README-RU.md.

**Not verified on the camera.** NOR is not written.

## What resume-r6 showed (camera, 18.11)

The LED was lit for more than 5 minutes. `BOOTLOG.BIN`: mark 8, no mark 9. 0xa838 performs 34 waits for the readiness of the DDR controllers through 0xbea8, each up to 0x2625A00 (40 million) iterations, and all this without cache from ROM. If half of the DDR is not brought up on the service path (as r5 showed), the waits run to their limit — that is many minutes. Mark 9 is written only after 0xa838.

## What was changed in r7

1. **The instruction cache is enabled before 0xa838** (the MMU is off) — the waits run tens of times faster.
2. **The second core shows the phase on the LED** (it is released from the bootloader wait loop through its mailbox 0x04008FF0/0x04008FF8; the phase is the word 0x7F103F00):

| LED | Phase |
|---|---|
| **blinks slowly** (~1 s) | 0xa838 is running |
| **blinks fast** | the DDR setup by the firmware is running (0x10020394 in parts) |
| **went out** | the DDR is set up: memory check, copy, jump into the firmware |
| simply lit | the second core did not start — look at the log |
| one group repeats | an error (8 — the copy did not match) |

Nothing needs to be counted — just say what the LED does at the end (and roughly how long each phase lasted, if noticeable).

The log as in r6: 2, 0x12, 3, 7, 8, 9, A, B–E, 0x20–0x40 (a check of the entire DDR after the setup).

**Wait up to 10–15 minutes** or until the LED goes out. Then the card into the computer.

If the screen appeared — **flash nothing**, report first.

## Tests

20 Unicorn tests: the instruction cache is already enabled at 0xa838; phases 1 → 2 → 3 → 4; the second core's mailbox (monitor address | 1, 0xBABEBABE); the second core blinks in phases 1 and 2 and enters the firmware (MMU, TTBR0 = 0xCC430000) in phase 4; the rest as in r6. The filelog-r3 diagnostic build is pinned by hash. The second core's operation on the camera had not been verified before.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`resume_asm`, `led_monitor`), `test_sapp_filelog.py`. The r6 sources — `../resume-r6/src/`.
