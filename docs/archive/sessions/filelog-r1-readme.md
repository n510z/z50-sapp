# SAPP file diagnostics — filelog-r1

[Русская версия](filelog-r1-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\filelog-r1\README-RU.md.

Kit for the first hardware test. **Writing on a real camera is not yet confirmed.** This is diagnostics; it deliberately does not start the screen or the firmware.

## What to copy

From the `diagnostic` folder, copy exactly three files to the root of the same FAT32 card:

1. `SAPP.BIN` — a small bootloader.
2. `DIAGSTG.BIN` — the diagnostic program.
3. `BOOTLOG.BIN` — a 512-byte blank file; it is exactly this file that the camera modifies.

Only one `SAPP*.BIN` must remain in the root. Replace the old SAPP; remove SAPPBLNK/SAPPFIX/SAPPSTP and the other variants from the root. Do not mix SAPP.BIN and DIAGSTG.BIN from different builds. Do not create BOOTLOG.BIN yourself: it contains a verifiable marker inside.

A script can be used: `powershell -NoProfile -File .\prepare-card.ps1 -CardRoot E:\` (specify the real card letter). It saves the previous three files into a subfolder, checks FAT32 and the hashes, and does not format the card.

Eject the card from Windows safely. Start it with the already working combination **Playback + Menu + OK while inserting the battery**. After about a minute, switch the camera off and return the card to the computer. Copy the modified `BOOTLOG.BIN` to a separate folder and hand it over for analysis. **Until the result has been saved, do not run prepare-card again:** it installs a clean blank file.

The LED encodes nothing here. Even when the diagnostics complete successfully, the screen will stay off.

## How to read the result

```powershell
& '%USERPROFILE%/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' '<workspace>/mv10/apps/fwpatch/read_sapp_filelog.py' 'E:/BOOTLOG.BIN'
```

| Mark | What has been saved / what runs next |
|---|---|
| 0 | The original blank file is unmodified. There is no proof that the custom writing worked. |
| 2 | Log writing has started. Next, the CPU/PLL registers are dumped. |
| 18 (0x12) | CPU/PLL registers read. Next, the original WN bytes are checked. |
| 3 | Original bytes matched. Next, 7 MiB of NOR is copied to DDR. |
| 4 | Copying returned. Next, the entire copy is compared against NOR. |
| 5 | All 7 MiB matched. Next, RAM patches are applied. |
| 6 | RAM patches applied; the diagnostic boot is complete. |
| 238 (0xEE) | Mismatch of the original firmware or of the DDR copy; the file contains the registers of the error location. |

The last mark narrows down the stopping point but is not always unambiguous: the next log write or its verification could have failed. The file size/modification time is not an indicator; look at the contents. If the file remained original, the causes include an early failure of the boot, of the card re-initialization, of reading the second stage, of the sector search, or of PIO writing. This must not be presented as precise diagnostics of the main firmware.

## How the writing works

In the DSC BootLoader dump, the function at 0xD3DE is a stub `ldr r0,...; bx lr` returning 0x80002010. The file wrapper 0x9CD8 therefore cannot save a log. This fact is confirmed by executing the two original instructions in a test.

The kit uses the bootloader only for reading: it re-enables the timer/card and reads the second stage with 128-byte requests. It then intercepts the file system read callback and determines the sector of the **pre-created BOOTLOG.BIN**. Writing requires a match of the 128-bit marker, a successful read of one sector with the CMD17 command, and a consistent SDHC/SDSC address. Writing to an unknown sector is not performed.

The custom PIO writing through controller 0x2A100000 bypasses DMA and the file stub. One data sector of an existing file is modified; FAT, directory, file size and NOR are not rewritten. After each write, a PIO read and comparison of all 512 bytes is performed. There are bounded wait loops, controller error checks, and a write checksum.

This is an experimental SD writing driver: the hardware correspondence still requires verification. For this trial, use a test card that holds no sole copy of important shots.

## Tests and limitations

The tests execute real SAPP and second-stage instructions in Unicorn; ROM file reading and SDHCI behavior in them are **simulated**. They do not prove that the SD/timer restart or PIO will work on the camera. Full QEMU is still unavailable here due to missing DLLs.

Sources: [`mv10/apps/fwpatch/build_sapp_filelog.py`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sapp_filelog.py), `sapp_pio_log.py`, `test_sapp_filelog.py`, `read_sapp_filelog.py`. Test results — `tests.json`, hashes — `diagnostic/manifest.json`.

The definitions of standard registers and commands were verified against the primary Linux sources: [sdhci.h](https://github.com/torvalds/linux/blob/master/drivers/mmc/host/sdhci.h), [mmc.h](https://github.com/torvalds/linux/blob/master/include/linux/mmc/mmc.h). The controller address and the function addresses are taken from our own HWBOOT-4.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
