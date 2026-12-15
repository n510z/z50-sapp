# SAPP resume-r4 — booting the corrected copy without DDR re-initialization

[Русская версия](resume-r4-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\resume-r4\README-RU.md.

**Not verified on the camera.** NOR is not written.

## What resume-r3 showed (camera, 17.11)

LED: 1–6, then two single flashes, then lit. `BOOTLOG.BIN`: mark **B** — the lightweight deinitialization (8) and 0x100235d0(0,1) passed, the stop is in **0x10023cc4(1)**.

0x10023cc4 first of all switches off the DDR PLL 0x20024000 and waits for the lock bit `[0x20024300]` bit 0. On the service path this PLL is not locked by the firmware sequence (SAPPPLL/v11 probes, notes in `build_sapppll*.py`; in all our logs this bit is 0). Each wait is up to 40 million iterations of code from uncached NOR, and the DDR without a PLL is dead afterwards anyway.

## What r4 does

The DDR is not touched at all: the bootloader setup is workable (the 7 MiB copy was verified byte for byte on the camera).

1. Log 7, group **6**.
2. Lightweight deinitialization (TLBIALL, stopping the counter, switching off the GIC) → log 8, **one flash**.
3. 0x854, the card power is removed → group **7**.
4. A new 7 MiB copy, comparison with NOR, patches → **the LED goes out** → both cores into the corrected firmware (MMU with table 0xCC430000, entry 0x10020000). The firmware will execute its prologue itself; its call of 0x10020394 is cut out in the copy.

Without 0xa838, without 0x10020394, without the WN prologue.

## LED

| What is seen | It means |
|---|---|
| 1, 2, 3, 4, 5, 6, 1, 7, then **goes out** | the jump into the firmware has been performed — wait 30–60 s for the screen |
| lit after 6 (without a single flash) | a hang in the deinitialization |
| lit after the single flash | a hang in 0x854/switching off the card |
| lit after 7 | a hang during copying |
| group 8 repeats | the copy did not match NOR |

If the LED went out but the screen did not appear — the firmware itself is what hangs further; that is the next stage of diagnostics.

If the screen appeared — **flash nothing**, report first.

## Tests

19 Unicorn tests: the order (counter → GIC → log 8 → 0x854 → card power → copy → jump); no DDR/PLL functions of the firmware and no 0xa838 are called; marks 2…8 with correct checksums; MMU/TTBR0/descriptors, the second core; code 8 when the copy is corrupted; the filelog-r3 diagnostic build is pinned by hash. The bootloader functions are **simulated**.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py) (`resume_asm`), `test_sapp_filelog.py`. The r3 sources — `../resume-r3/src/`.
