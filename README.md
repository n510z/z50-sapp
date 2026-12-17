# z50-sapp — SAPP BRICK RESCUE for Nikon Z50

[Русская версия](README.ru.md)

<!-- quick-start -->
**RU**  SAPP запускает программу с SD-карты до основной прошивки. В этом проекте можно изучить формат SAPP на учебном примере, не подключая камеру.

**EN**  SAPP starts an SD card program before the main firmware. Explore its format with a small example that runs entirely on your PC.

## Проверка на ПК · Check on your PC

| Русский | English |
|---|---|
| Python 3.12, Keystone и Unicorn. [Пример](example.py) складывает 17 и 25 на эмулируемом ARM. | Use Python 3.12, Keystone and Unicorn. The [example](example.py) adds 17 and 25 on an emulated ARM processor. |
| Ожидайте `SAPP-PASS`, 28 байт и `R0 = 42`. **Не переносите пример на камеру.** В конце программы бесконечный цикл. | Expect `SAPP-PASS`, 28 bytes and `R0 = 42`. **Keep this example off the camera.** The program ends in an infinite loop. |

**Code → Download ZIP** · Распакуйте проект и откройте PowerShell в папке с [reproduce.py](reproduce.py). / Extract the project and open PowerShell in the folder containing [reproduce.py](reproduce.py).

```powershell
py -3.12 -m pip install keystone-engine==0.9.2 unicorn==2.1.4
py -3.12 -B reproduce.py
```

**RU**  Для рабочего стола нужен [готовый комплект Linux](https://github.com/n510z/z50-linux/releases/download/retro3-33b2/Z50-Linux-33B2-RETRO3-desktop.zip). Спасение Z5 не подтверждает такой же результат на Z50.

**EN**  For the desktop, use the [Linux kit](https://github.com/n510z/z50-linux/releases/download/retro3-33b2/Z50-Linux-33B2-RETRO3-desktop.zip). Recovery results on the Z5 have not been confirmed on the Z50.

**RU** · [Что такое SAPP](docs/what-is-sapp.ru.md) · [Восстановление](docs/rescue-guide.ru.md) · [Ограничения](docs/forbidden-operations.ru.md)

**EN** · [About SAPP](docs/what-is-sapp.md) · [Recovery](docs/rescue-guide.md) · [Restrictions](docs/forbidden-operations.md)

[Опыты по теме / Related tests (reports in Russian)](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-linux-plan/README.md) · [Все 12 серий / All 12 series](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/README.md)

<!-- /quick-start -->

> **[Support the project](https://donatr.ee/zondst/)** · Development took nearly two months. Your support helps me continue researching the Nikon Z50, test new features on the camera and release updates.

Documentation and tools for **rescuing a bricked Nikon Z50** through the `SAPP*.BIN`
service-firmware card-boot path of the factory bootloader (loading unsigned service firmware from
a memory card) and through USB recovery from Linux.

To boot Linux on a working camera, see the [SD boot guide](https://github.com/n510z/z50-linux/blob/main/GUIDE.md) and [video at 00:22](https://youtu.be/uACvmyoeXV8?t=22).

> Camera: Nikon Z50 (EXPEED 6 = Socionext Milbeaut M-10V, 2×Cortex-A7), stock firmware EG C2.60.
> Card boot was demonstrated on a Z50. The reported recovery of a bricked body used a **Z5**. Recovery of a bricked Z50 using this procedure remains [HYP]. The exercise below was tested in Unicorn [UNI].

---

# ⚠️ CRITICAL RULE — READ BEFORE DOING ANYTHING

## ON A BRICKED CAMERA, PRESS THE THREE BUTTONS **BEFORE** INSERTING THE BATTERY

1. Power switch — **OFF**.
2. Insert the rescue memory card.
3. **FIRST hold the three buttons** (Playback ▶ + MENU + OK) and keep holding.
4. **THEN insert the battery**, still holding the buttons for a few seconds.
5. When the card-slot LED starts blinking — release.

**Why:** the EX microcontroller (power co-processor) checks the buttons **only once, inside the
power-up procedure**, and releases the main CPU reset in that same procedure. When MAIN is dead,
the main CPU is often **already powered and spinning in the bootloader loop from the moment the
battery is inserted** (or from the failed power-off handshake) — so flipping the switch to ON
**does not re-run the power-up procedure**, nobody reads the buttons, and the "classic" hold-buttons-
and-switch-on approach stays silent on a brick. Proven on a Z5 by
[WonderLantern/z5-sapp-rescue](https://github.com/WonderLantern/z5-sapp-rescue) (2026-12-02,
real brick rescued without disassembly). On a healthy camera "buttons → ON" works, which is exactly
why the flaw only shows on a brick — do not dismiss the procedure because "it worked on a healthy
camera". Details: [docs/rescue-guide.md](docs/rescue-guide.md).

---

## Build a custom SAPP application on a PC

The bootloader runs **SAPP** before the main firmware. There are no Nikon services, menus or Linux at this stage. To run an app from the camera menu, use [NKA](https://github.com/n510z/z50-apps-menu/blob/main/README.md). The [Linux port](https://github.com/n510z/z50-linux/blob/main/README.md) covers a separate kernel and second-stage build.

This PC exercise adds 17 and 25 in register R0 and then loops. It produces no screen output. **Keep the file on the PC.** The command only runs the instructions in Unicorn. On a camera the loop would block normal startup.

The code is included in [example.py](example.py). To keep the output, run it in a folder without an existing SAPPTEST.BIN.

```powershell
py -3.12 -m pip install keystone-engine==0.9.2 unicorn==2.1.4
```

```python
from pathlib import Path
from struct import pack, unpack
from hashlib import sha256
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0

entry = 0x7F100000
asm = '''
    mov r0, #17
    add r0, r0, #25
stop:
    b stop
'''
code = bytes(Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(asm, entry)[0])
footer = pack('<4sIBB6x', b'SAPP', entry, 3, 0)
out = Path('SAPPTEST.BIN')
with out.open('xb') as f:
    f.write(code + footer)
image = out.read_bytes()
assert unpack('<4sIBB6x', image[-16:]) == (b'SAPP', entry, 3, 0)
assert image[:-16] == code and 0 < len(code) <= 4096
cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
cpu.mem_map(entry, 4096)
cpu.mem_write(entry, image[:-16])
cpu.emu_start(entry, entry + len(code), count=100)
value = cpu.reg_read(UC_ARM_REG_R0)
assert value == 42
print(out, len(image), value, sha256(image).hexdigest())
```

```powershell
py -3.12 example.py
```

```text
SAPPTEST.BIN 28 42 8942bda7bf891a4f5a436990023da615013dc735cd56f07e679999a785793262
```

Verified on a PC [UNI]. The output contains 12 bytes of ARM code and a [16-byte trailer](docs/what-is-sapp.md). The entry address and layout follow the [original example builder](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sappblnk.py). For a custom test, change 17 to 20 in `mov` and 42 to 45 in `assert`. Edit `asm` and the expected `value`, then rebuild in a new directory. The example refuses to overwrite a file. The digest will change. Testing one virtual CPU does not cover dual-core startup, peripherals or the bootloader reading the card.

## What is here

| Section | Contents |
|---|---|
| [docs/what-is-sapp.md](docs/what-is-sapp.md) | What SAPP is: how DSC BootLoader Ver.0.02 finds `SAPP*.BIN`, the file format (16-byte service record), why there is **no signature / encryption / CRC**, the two button gates, CPU state at entry |
| [docs/fw-signing-service.md](docs/fw-signing-service.md) | The signature of the Z50 firmware container is defeated: the full container format (XOR/CRC16, the SHA-1 signature with a key from the boot ROM), the DSC BootLoader strings, the two button gates, the EX MCU (STM32F407-class) and the risks of updating it, the table of all flashing methods |
| [docs/rescue-guide.md](docs/rescue-guide.md) | Step-by-step rescue: what to put on the SD card, the button/battery order, LED codes, reading BOOTLOG.BIN / KERNLOG.BIN |
| [docs/forbidden-operations.md](docs/forbidden-operations.md) | **What NOT to do**: the forbidden-operations list (ArcaneLantern policy, adapted), operations that already killed or hung cameras, the NOR-writer checklist |
| [docs/usb-recovery-linux.md](docs/usb-recovery-linux.md) | USB recovery from Linux: the automatic DWC3 gadget reviver ([`usb_recovery_linux.go`](usb_recovery_linux.go)), the CDC ACM console with peek/poke |
| [docs/ptp-diagnostics.md](docs/ptp-diagnostics.md) | PTP diagnostics on a live camera: the 0x94FD/94FE/94FF service channel, read-only FEE0/FEE1/FEE2, vendor opcode 0x90D0 (papepopa/d7200fw) as a candidate |
| [docs/faq.md](docs/faq.md) | FAQ and troubleshooting: camera does not power on at all (diagnosis ladder), SAPP silent, loader errors, common questions |
| [docs/credits-and-history.md](docs/credits-and-history.md) | Sources and history: WonderLantern/z5-sapp-rescue (method), ArcaneLantern (safety policy), the resume-r1…r13 series and Linux r48 on our camera |
| [docs/archive/](docs/archive/README.md) | archive of the original research reports: verbatim Russian originals and full English translations (addresses, experiment logs, probes) |
| [usb_recovery_linux.go](usb_recovery_linux.go) | The Linux-side USB recovery driver (DWC3 watchdog); the canonical copy lives in this repository, z50-linux links here |
| [tools/](tools) | The SAPP kit builder and journal readers ([`tools/sapp1-layout.json`](tools/sapp1-layout.json) and the scripts; dependencies — [tools/README.md](tools/README.md)) |

## Status and legend

**Status:** the SAPP card path is hardware-proven on the Z50 (the resume-r1…r13 series,
17–18 Nov 2026; resume-r12 handed control to a repaired firmware copy for the first time and the
camera booted); the Playback + MENU + OK combination was confirmed on a healthy camera on
17 Nov 2026, the gate model was reverse-engineered statically. The "buttons BEFORE battery" rule
**has not been exercised on an actually bricked
Z50** — we never had a brick with an intact MAIN NOR block; a z5-sapp-rescue-style NOR-writing
rescuer **does not exist here yet**: PIO NOR reads are proven, the NOR write protocol has not been
captured.

| Tag | Meaning |
|---|---|
| `[CAM]` | confirmed on the physical camera (logs, files, photos) |
| `[STATIC]` | derived from image bytes / disassembly / decompiled C — not executed |
| `[HYP]` | hypothesis, unverified |
| `[UNI]` | executed in Unicorn or on a host stand with stub services |

## Related repositories

- [z50-open-gate](https://github.com/n510z/z50-open-gate/blob/main/README.md) — Open Gate 3840×2560 and video LUTs for the Z50
- [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.md) — Linux on the camera; builds its image with [`usb_recovery_linux.go`](usb_recovery_linux.go) from this repository
- [z50-qemu-emulator](https://github.com/n510z/z50-qemu-emulator/blob/main/README.md) — run builds in the emulator **before** touching the camera (mandatory step)
- [z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.md) — EXPEED 6 container format, XOR masks, unsigned module acceptance (11ly322/nextz5-fw)
- [z50-ghidra](https://github.com/n510z/z50-firmware-re/blob/main/z50-ghidra/README.md) — Ghidra projects, dependencies and search methodology
- [z50-apps-menu](https://github.com/n510z/z50-apps-menu/blob/main/README.md) — the camera menu engine and running applications from the SD card
- [z50-h264-codec](https://github.com/n510z/z50-h264-codec/blob/main/README.md) — H.264 video codec: encoder and decoder protocols
- [z50-cpu-perf](https://github.com/n510z/z50-cpu-perf/blob/main/README.md) — CPU and performance research
- [nikon-research-landscape](https://github.com/n510z/z50-open-gate/blob/main/collection/nikon-research-landscape/README.md) — the external research landscape and local mirrors of external repositories
- [z50-firmware-reconstruction](https://github.com/n510z/z50-firmware-reconstruction/blob/main/README.md) — a readable C reconstruction of the EG module by verified contracts, the symbol map with evidence classes, the EG-RECON image with self-tests

## Credits

External projects we learned from: WonderLantern (z5-sapp-rescue, z30-sapp), ArcaneLantern
(AGENTS.md safety policy), papepopa (d7200fw, PTP 0x90D0), 11ly322 (nextz5-fw),
summershrimp (NikonUnlock). Full list: [docs/credits-and-history.md](docs/credits-and-history.md).

## License and rights

This repository is published under a free license, **GNU GPL v3.0 or later**
(`GPL-3.0-or-later`); the license text is the [LICENSE](LICENSE) file in the
repository root. The license covers the own materials: the documents and scripts
of this repository, written as part of the Nikon Z50 research. The files in the
repository carry no license headers — they are covered by the repository license.

Nikon firmware files and third-party binaries never enter this repository
(see `.gitignore`).

Anyone reusing the materials must name this repository and the original
repositories and projects listed in the Credits section.

## Provenance

workspace: [`линукс/sapp`](https://github.com/n510z/z50-open-gate/tree/main/collection/workspace-archive/linux-r1-r102/sapp) (the tools/ scripts, the resume-r1…r13 series and Linux r48,
November–December 2026); Z:\proshivka\линукс\usb_recovery_linux.go.
