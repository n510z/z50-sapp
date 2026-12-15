# SAPP resume-r8 — 0xa838 in the bootloader's standard order, in parts with logging

[Русская версия](resume-r8-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r8\README-RU.md.

**Not verified on the camera.** NOR is not written.

## What resume-r7 showed (camera, 18.11)

The LED, it seems, was off the whole time; we waited 15 minutes. `BOOTLOG.BIN`: mark 8, no mark 9 — as in r6.

Only the second core's monitor could have turned the LED off before the jump: in phase 1 it switches the LED off first of all. There was no blinking after that. So the second core stalled inside the delay loop, and this loop only counts a register. Probably the whole bus stopped. Conclusion: on this path 0xa838 does not stretch along its timeouts but hangs the bus.

The difference from the bootloader's standard path (0xa1ec): before 0xa838 the standard path executes 0x854, that is `[0x28000000]=0`; at start the bootloader writes 7 there through 0x82c. r6 and r7 postponed 0x854 until after the DDR setup, so as not to lose the log.

## What was changed in r8

1. **Standard order:** 0x854 is executed before 0xa838.
2. **The log is not lost:** for the duration of each write, `[0x28000000]` is returned to 7, then back to 0. If a write still fails, the start continues without the log.
3. **0xa838 is split into 12 ROM parts** (0xa7f0 for the two DDR controllers, 0xa778 for the ten blocks) with a mark after each. Word 14 of the log — which parts timed out.
4. The second core is not used before the jump; it is released by 0x12a5c, as in the standard path.

## LED

Lit the whole time while the work is going on. **Went out** — the copy is verified, both cores have jumped into the firmware. A repeating group — an error (8 — the copy did not match). Nothing needs to be counted.

**Wait 5 minutes** (or until the LED goes out), then the card into the computer. If a screen appears — **flash nothing**, report first.

## Log

2, 0x12, 3, 7, 8 (deinitialization), **0x10** (after 0x854 — proves that logging with the temporary 7 works), **0x50–0x5B** (parts of 0xa838), 9 (0xa838 as a whole), A (WN prologue), B–E (0x10020394 in parts), 0x20–0x40 (DDR check).

- The last mark 8: even the write with the temporary 7 did not work. The stopping point is not visible.
- The last mark 0x50+i: part i+2 hung (0x50 → the second part hung, 0xa7f0 for 0x2004E000).
- The last mark 0x10: the first part hung (0xa7f0 for 0x2002E000).

## Tests

22 Unicorn tests:
- order: counter → GIC → 0x854 → 12 parts of 0xa838 (stack 0x04008E00, instruction cache, `[0x28000000]=0`) → the tail writes of 0xa838 → prologue → 4 calls → card power → 0x12a5c;
- the SD model works only when `[0x28000000]=7`, and all log writes after 0x854 pass;
- the parts table and the tail of 0xa838 are verified against the ROM dump;
- the part timeouts land in word 14;
- the second core enters the firmware from the mailbox (MMU, TTBR0 = 0xCC430000);
- the filelog-r3 diagnostic build is pinned by hash.

The ROM and SD functions are simulated in the tests.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`resume_asm`, `a838_parts`, `checkpoint_soft`), `test_sapp_filelog.py`. The r7 sources — `src/`.
