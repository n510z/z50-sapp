# SAPP recovery-r1 test stand — 17.11.2026

[Русская версия](recovery-r1-readme.ru.md)

> Archival document. Original: Z:\proshivka\mv10\apps\out\sapp\recovery-r1\README-RU.md.

**This is a ready, verifiable test stand and an experimental RAM loader, not a confirmed camera recovery.**
This build has not yet been run on a real Z50. There is no automatic NOR writing in it.

## What is stored here

- `SAPP.BIN`: 508 bytes, loading at 0x7F100000; it restores 18 original WM patches in the RAM copy of WN, sets up the RAM mapping, and hands control to the firmware.
- `control/SAPP.BIN`: the former SAPPBLNK, 104 bytes, a control boot from the card; it only blinks.
- `manifest.json`: the size and SHA256 of exactly this new build.
- `cpu-tests.json`: results of executing the loader in Unicorn, not the result of a camera run.
- `prepare-card.ps1`: preparation of an existing FAT32 card with hash verification and a backup copy of the previous SAPP.BIN. Does not format the card.
- `recovery-card.img`: a FAT32 image for the emulator; there is no need to write it over a physical card.

## How to verify on the camera

1. In the root of the FAT32 card there must be **exactly one** file `SAPP*.BIN`. Do not copy the entire directory of old builds: the loader picks the first suitable file by directory order, not the newest one.
2. First prepare the control: `powershell -NoProfile -File .\prepare-card.ps1 -CardRoot E:\ -Mode control` (replace E with the real card letter). You can first add `-WhatIf`.
3. Eject the card from Windows safely, insert it into the camera; hold Playback + Menu + OK while inserting the battery, as with the already successful SAPPBLNK start. The control must blink. Record a video of the sequence.
4. Prepare a new attempt with the same script with `-Mode recovery`, eject the card again and repeat the start. This build **does not output a blink code**: the result is the appearance of the screen/USB or no start. A constantly lit LED by itself does not show the stopping point.
5. Record the result for exactly the hash from `manifest.json`. If there is no start, further checks of clocking/DDR/DMA are needed, not another NOR flash.

The repair acts only in RAM for the current run. The original WN in flash remains as it was.
If the camera boots, this does not yet mean a permanent recovery. For that, a verified update package and the stock updater are needed. The EG1630WM/EG1630WN files in `out/usbw` are described by the build tools as a decoded EG module; this test stand does not confirm that they can simply be placed in the root instead of the full Nikon update package.

## Reproducibility

From `<workspace>` in PowerShell:

```powershell
$env:PYTHONPATH='<workspace>/mv10/tmp/sapp-audit-deps'
$sappPython='%USERPROFILE%/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
& $sappPython mv10/apps/fwpatch/build_sapp_recovery.py
& $sappPython mv10/apps/fwpatch/test_sapp_recovery.py
```

The dependencies are installed separately in `mv10/tmp/sapp-audit-deps`: keystone-engine 0.9.2, capstone 5.0.9, unicorn 2.1.4.

The test executes the real ARM/Thumb instructions of both paths on a Cortex-A7 model, compares RAM, all 18 hooks, the page tables, TTBR0 of both cores, the wait for the second core, and the write ranges up to the handover of control. It does not model power, PLL, DDR controllers, SD DMA, or the screen.

A full run of the available QEMU was attempted, but the executable exits even on `--version` with code `0xC0000135` (DLLs are missing). Therefore the result of a full run through the DSC BootLoader was **not obtained**. The old `SAPPFIX.qemu-boot.json` belongs to a different artifact and has `patch_only: true`.

The new build preserves the clocks/DDR state after the bootloader. This is a deliberately left hardware-unverified patch site: previous notes contradict each other on whether the repeated DDR-init returns. The build does not substitute PLL-ready with an unconditional success.

## Provenance

- `<workspace>` — the research workspace [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
