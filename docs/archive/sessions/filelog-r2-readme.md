# SAPP file diagnostics — filelog-r2

[Русская версия](filelog-r2-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\filelog-r2\README-RU.md.

A corrected version of filelog-r1. **Not verified on the camera.** It does not start the screen or the firmware.

## What happened with r1 (camera, 17.11, evening)

`BOOTLOG.BIN` came back from the camera byte-for-byte equal to the blank file (SLG1 marker + signature, mark 0), and the LED was lit constantly. The cause was found in the bootloader dump:

- before jumping into SAPP, the bootloader calls deinitialization 0xa17c → 0x5bc → 0x454. It disables interrupts, **switches off the GIC** (distributor and CPU interface) and all IRQ lines, stops the tick timer, and deasserts the GPIO 0xA9 line;
- r1 restarted only the timer (0x6cc) and `cpsie i`. The GIC remained switched off;
- the card driver (0x9bd8 → 0xc0b4, SD IRQ 0xE6 is registered at 0x1c9c) waits for flags that its interrupt sets, and counts timeouts via timer ticks (0x740 waits on the counter 0x7F00227C, which is incremented by the IRQ 0x1D handler at address 0x714). Without the GIC neither of the two arrives → an endless wait inside card initialization, the matter never reaches log writing, and the LED stays as it was — lit.

## What was changed in r2

1. Before card initialization, the bootloader's own startup is repeated (0xa26c–0xa2a4, 0xa2ec): `0x588(0)` — GIC + `cpsie i`; `0x600(0x1D, 0x714)` — the tick handler; `0x6cc` — the timer; GPIO 0xA9 = 1; `0x82c`; then `0x9bd8`; the slot `[[0x7F000000]] = 0` and mounting `0x9c04(0)`.
2. The LED shows where it stopped (as in SAPPSTEP: it goes dark in short pulses, with a pause between groups).
3. Any error is now a fast infinite blinking (rather than a quiet stop with the LED lit).

## How to read the LED

| What is seen | It means |
|---|---|
| 1 | the code from the card has started |
| 2 | the card has been re-initialized |
| 3 | the file system has been mounted |
| 4 | DIAGSTG.BIN has been read, the checksum matched |
| 5 | BOOTLOG.BIN has been found, writing begins |
| **slow** infinite blinking after 5 | the diagnostics ran to the end, mark 6 in BOOTLOG.BIN |
| **fast** infinite blinking | an error at the step after the last group |
| the LED is simply lit after group N | a hang at step N+1 |

Example: "1, 2, then it blinks fast" = the FS did not mount. "1, then lit" = card initialization hung again. Please report how many groups there were and how it ended (fast/slow/lit).

## What to copy

From the `diagnostic` folder, exactly three files to the root of the FAT32 card: `SAPP.BIN`, `DIAGSTG.BIN`, `BOOTLOG.BIN`. There must be no other `SAPP*.BIN` in the root. Or the script:

```powershell
powershell -NoProfile -File .\prepare-card.ps1 -CardRoot E:\
```

Starting — as before: **Playback + Menu + OK while inserting the battery**. Wait about a minute (or until slow/fast blinking), remove the battery, put the card into the computer, save `BOOTLOG.BIN` into a separate folder before the next preparation.

## Log analysis

```powershell
& '%USERPROFILE%/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' '<workspace>/mv10/apps/fwpatch/read_sapp_filelog.py' 'E:/BOOTLOG.BIN'
```

The marks in the file are the same as in r1: 2 → 0x12 → 3 → 4 → 5 → 6, 0xEE = mismatch.

## Tests

11 Unicorn tests (`tests.json`): real SAPP and second-stage instructions; ROM functions and SDHCI are **simulated**, the LED loops are shortened (only these constants differ). Verified: the re-initialization order matches the bootloader, the LED codes for success and for each failure, no writing is performed with a foreign marker/command, file ≤ 511 bytes. The very fact that the card will come up after deinitialization can only be proven by the camera.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py), `test_sapp_filelog.py`, `sapp_pio_log.py`. The r1 sources are preserved in `../filelog-r1/src/`.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
