# SAPP file diagnostics — filelog-r3

[Русская версия](filelog-r3-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\filelog-r3\README-RU.md.

**Not verified on the camera.** It does not start the screen or the firmware, and does not write to NOR.

## What r2 showed (camera, 17.11, night)

Approximately "1, 2, 4, 4" was seen (not counted precisely). `BOOTLOG.BIN` was unmodified. Conclusion: the r2 fix worked — after deinitialization the card comes up and mounts again (groups 2–3), the second stage is loaded (group 4). The stop happened at the search for the log sector or at the first PIO write; r2 showed any error the same way, so nothing more precise can be said.

## What was changed in r3

1. **The log sector is confirmed by reading, not by the command register.** r2 verified that the last controller command is CMD17 by reading register 0x2A10000E as a halfword (`ldrh`). The bootloader driver only writes this register as a whole word (0x299c); halfword access to the controller register might not work. Now: the file system reads `BOOTLOG.BIN` → the sector number is remembered (by the 128-bit marker) → a custom PIO read with CMD17 at that address (SDHC), and if it did not match — at the byte address (SDSC). Writing is allowed only where the 512 bytes read **fully matched** the file.
2. After any failed transfer — a software reset of the controller CMD/DAT lines.
3. **An error shows its number**: the same group repeats endlessly (with a long pause). It can be calmly counted several times.

## How to read the LED

First come the progress groups, each one once: **1, 2, 3, 4, 5**. Then one of three things:

| At the end | It means |
|---|---|
| slow even blinking without pauses | everything passed, mark 6 in `BOOTLOG.BIN` |
| **one group of N flashes repeats** | an error with code N (table below) |
| the LED is simply lit | a hang after the last group |

| Code N | Where it stopped |
|---|---|
| 1 | card initialization |
| 2 | mounting |
| 3 | reading/verification of DIAGSTG.BIN |
| 4 | opening/reading BOOTLOG.BIN |
| 5 | the sector read of BOOTLOG.BIN was not noticed (marker not found) |
| 6 | the PIO read of that sector did not match the file (or the controller did not respond) |
| 7 | the PIO write or the verification read after it failed |
| 8 | WN/DDR mismatch (details in BOOTLOG.BIN) |

The main thing is **which group repeats at the end** (or slow blinking, or it is lit). Counting the progress groups is less important.

## How to run

The r3 files are already on the E:\ card (the script saved the previous ones into the `sapp-log-backup-…` folder). For another card:

```powershell
powershell -NoProfile -File .\prepare-card.ps1 -CardRoot E:\
```

Starting: **Playback + Menu + OK while inserting the battery**. Watch until a repeating code or slow blinking (about a minute), remove the battery, put the card into the computer. Do not overwrite `BOOTLOG.BIN` before the analysis.

## Log analysis

```powershell
& '%USERPROFILE%/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' '<workspace>/mv10/apps/fwpatch/read_sapp_filelog.py' 'E:/BOOTLOG.BIN'
```

## Tests

13 Unicorn tests (`tests.json`): real SAPP and second-stage instructions; ROM, controller and card are **simulated** (SDHC and SDSC), the LED loops are shortened. Verified: the re-initialization order, all failure codes 1–3 and 5–7, SDSC addressing with line reset, the prohibition of writing to a sector with foreign data, no writing to NOR, SAPP.BIN size < 512 bytes.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py), `sapp_pio_log.py`, `test_sapp_filelog.py`. The r1/r2 sources are in `../filelog-r1/src/`, `../filelog-r2/src/`.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
