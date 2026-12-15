# SAPP resume-r5 — DDR memory-map check + booting as in r4

[Русская версия](resume-r5-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r5\README-RU.md.

**Not verified on the camera.** NOR is not written.

## What resume-r4 showed (camera, 17.11/18.11)

LED: 1–6, a single flash + 7 (seen as "8"), then **went out** and nothing more for over a minute. `BOOTLOG.BIN`: mark 8. The LED goes out only after the copy comparison, immediately before the jump — **control has been handed to the firmware for the first time**. The screen did not appear.

## Hypothesis

The firmware now starts on the bootloader DDR setup (its own, 0x10020394, we skip it — on this path the DDR PLL is not locked). Only the part of memory where the firmware was copied (0xCC400000–0xCCAFFFFF) has been verified. If the bootloader on the service path brought up not all of the DDR (for example, one channel out of two, or a smaller volume), the firmware will fall at the first access to the rest of the memory (its stacks and heap are 0xC29xxxxx and above).

## What r5 does

Before handing over control — a DDR check: 32 points `0x80000100 + i·0x04000000` (0x80000100 … 0xFC000100), into each one a unique pair (address ^ 0x5A5AA5A5 and its inversion), then all points are read. It catches both dead memory and address "mirrors".

- Before writing each point, mark `0x20 + i` is written to the log — if an access hangs the bus, it is visible at which point.
- The result is mark `0x40`: masks of good/bad points, the first bad address and the value read there (the decoder prints the `ddr_scan` section).

Then everything as in r4 (marks 7 and 8, LED 6, a single flash, 7, goes out, the jump). The check result remains in marks 7 and 8.

## How to run

1. **Connect the camera to the computer with a USB cable** (if there is a cable) — after the LED goes out, I will check whether the camera appeared as a USB device (meaning the firmware OS works, even if the screen is dark).
2. Playback + Menu + OK while inserting the battery.
3. The memory check runs without blinking, after group 5 (a few seconds). Then 6, a single flash, 7, the LED goes out.
4. Wait a minute, write down what happened; without removing the battery, tell me — I will check USB; then the card into the computer.

| What is seen | It means |
|---|---|
| lit after 5 and nothing further | a hang in the memory check — the point number is in the log |
| 6, a single flash, 7, goes out | as r4; the memory check result is in the log |

If the screen appeared — **flash nothing**, report first.

## Tests

20 Unicorn tests: marks 2…6, 0x20…0x3F, 0x40, 7, 8; with "dead" points 17 and 30 — correct masks and the first bad address, the start continues; the rest as in r4. The filelog-r3 diagnostic build is pinned by hash.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`ddr_scan`, `resume_asm`), `test_sapp_filelog.py`, `read_sapp_filelog.py`. The r4 sources — `../resume-r4/src/`.
