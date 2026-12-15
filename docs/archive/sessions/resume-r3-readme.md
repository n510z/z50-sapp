# SAPP resume-r3 — booting the corrected copy, attempt 3

[Русская версия](resume-r3-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r3\README-RU.md.

**Not verified on the camera.** NOR is not written.

## What r1 and r2 showed (camera, 17.11)

Both: groups 1–6, then the LED is lit. In `BOOTLOG.BIN` mark 7; in r2 mark 8 was never written.
- 0xa838 cannot hang: its polling of 0xbea8 is bounded by a counter.
- So the common stopping point is 0x10020394 **after 0xa838**.
- Mark 8 in r2 most likely was not written because of 0x854 (`[0x28000000] = 0`; the bootloader writes 7 there at start) — the card controller had switched off.

Already proven on the camera earlier (SAPPSTEP, SAPPSTP3, doc 19 §7): 0x10020394 with stack 0x04008F00 right after exiting the bootloader, **without 0xa838**, returns, the DDR after it is healthy, and the 7 MiB copying works.

## What r3 does

1. Log 7, group 6.
2. Lightweight deinitialization: TLBIALL, stopping the counter 0x6ec, switching off the GIC 0x5bc → log **8**, one flash.
3. **Without 0xa838 and without the WN prologue.** The firmware will execute the prologue itself after the jump: only its call of 0x10020394 is cut out in the copy.
4. 0x10020394 in parts, as it is structured (0x10020394–0x100203c4); after each part, a log entry and one flash:

| Mark | Call |
|---|---|
| B | 0x100235d0(0, 1) |
| C | 0x10023cc4(1) — DDR channel 1 |
| D | 0x100235d0(0, 2) |
| E | 0x10023cc4(2) — DDR channel 2 |

5. Group 7 → 0x854 → the card power is removed → a new 7 MiB copy, comparison, patches → the LED goes out → the jump.

## LED

1, 2, 3, 4, 5, then **6**, then up to **five single flashes** (with a ~2 s pause between them), then **7**, then **the LED goes out** = the jump into the firmware.

| What is seen at the end | It means |
|---|---|
| the LED went out | the jump into the firmware has been performed — wait 30–60 s for the screen |
| lit after 6 and k single flashes | a hang at step k+1 (1 = deinit, 2–5 = parts of 0x10020394); more precisely — by the mark in the log |
| lit after 7 | a hang during the re-copy |
| group 8 repeats | the copy did not match NOR |

Please report how many single flashes there were after 6 (if it is hard to tell — it does not matter, the log will show it) and what happened at the end. Then the card — into the computer.

If the screen appeared — **flash nothing**, report first.

## Tests

19 Unicorn tests: the order of steps (counter → GIC → four calls with the right arguments, stack 0x04008F00 and masked IRQ/FIQ → 0x854 → card power → jump), 0xa838/0x10020394/WN prologue are not called, marks 2…8, B…E with correct checksums, log "whenever possible" (with a card failure the start continues), a start from the new copy after the model zeroes the DDR, MMU/TTBR0/descriptors/second core, code 8. The bytes of 0x10020394 are pinned by a test. The bootloader and firmware functions are **simulated**.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`resume_asm`), `test_sapp_filelog.py`. The r2 sources — `../resume-r2/src/`.
