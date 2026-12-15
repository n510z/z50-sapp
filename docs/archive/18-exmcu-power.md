# 18. EX MCU ex1630 (Z50 power controller): full reverse and emulation

[Русская версия](18-exmcu-power.ru.md)

> Archival document. Original: [`Z:\proshivka\mv10\docs\18-EXMCU-POWER-RU.md`](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/docs/18-EXMCU-POWER-RU.md), 2026-11-17.

Date: 2026-11-17. Classes: **[STATIC]** statics (addresses are the evidence), **[UNI]** Unicorn execution.
Object: `<workspace>\emulator\firmware\extracted\ex1630_021000.bi` (524290 B = 512 KB of flash +
2 B CRC tail). Full reports: `../tmp/research-2026-11-16/AGENT-{EXMCU-REVERSE,CDSCFLAG-BUTTONS,
EXEMU-UNICORN}.txt`; emulator and dumps: `../tmp/exemu/`.

Reason for the work: the camera does not power on (one flash when the battery is inserted); the hypothesis is that the controller does not release the power of the main chip.

## 1. Hardware [STATIC]

- **STM32F407 class** (Cortex-M4F, FPU enabled in SystemInit): flash 0x08000000 (512K), SRAM 0x20000000
  (256K), F4-layout peripherals (GPIOA..H, RCC, OTG_FS **present in the region table, no code**,
  SDIO — in the table only). Internal region table with the "INDI" magic @0x080412C0; version
  "02.10.00" @flash+0x37F0.
- Vectors: SP=0x20000C08, Reset=0x080002B5; the table is copied to RAM 0x20000000, VTOR to the same place.
- A/B boot: the version at flash+0x37F0 is compared with the marker at flash+0x7FFF0; match → RAM application
  (copy of flash+0x1000 → 0x2003C000, entry 0x2003D090); no → scatter loading (table 0x080038CC,
  LZ decompression flash+0x41E8C → 0x2000D000).
- RTOS: TOPPERS/ASP class (memorypool/cyclichandler/…); modules by name in RAM: PowMgCyc, SwMngCyc,
  BatCm, McuMgCyc/McuMgCy2, SbMng, WatchDog (IRQ94 → NMI), RtcMgCyc, ShterAlm, LnPrtAl, SwichCy1/8/A.

## 2. Line to the main SoC [STATIC]

**USART2 on PD5 (TX)/PD6 (RX), AF7, 50 MHz** (initialization 0x08002CDC, driver 0x08002DC0).
Frames of **256 B**: `[0]=канал (байт сессии)`, `[1]=0x02`, `[2:4]=len16 ≤ 0x3C0`, payload from +8
(pages of 0xF0, counters `[0xFC]/[0xFD]`, for a single-page one = 1/1). Request engine
0x0800120C, command table 0x08041184: **{1,4,6,8,0xA,0xC,0x10,0x12}** — all status/query ones
(1 = version, answers "02.10.00 Z 50…"). **No command starts the power supply**
(all send sites checked). Trial frame for command 1: byte +8 = 0x01, the rest 0, FC=01 FD=01.

Secondary service ports: USART1 (0x40011000) and USART6 (0x40011400) — presumably
Nikon service equipment. OTP 0x1FFF0000-0x1FFF7A0F with a policy handler (0x080306C8) —
identification/authentication. Self-flashing is present (FLASHIF, banked stream flash+0x18F8).

## 3. The PowMgCyc power machine [STATIC]

State **0x2000F878**; dispatcher of the queue values (handler table 0x08040E58,
16 values). Key ones:

| value | address | action |
|---|---|---|
| 4 | 0x0802D015 | registers the power callback 0x0802D445 → [0x20013834], enables the router |
| 8 | 0x0802CC81 | reads the persistent record of type 9, waits for the **button** (dialog 0x080378FC: 3 samples, 1000 ms, 4 attempts); pressed → post **0x10** |
| **0x10** | **0x0802CE00** | **POWER-ON** (§5) |
| 0x40 | 0x0802CFE5 | countdown → power-off |
| 0x80 | 0x0802CCF1 | hard power-off (CDSC 0x04050001 + lines) |
| 1 | 0x0802CF55 | retry counter @0x2000F879; **>4 → mode 0xA** + full power-off |
| 0x400 | 0x0802D03D | power request resolver: class 0/3 and status byte ≠1 → post **0x10**; class 1 → power-off |

**When the battery is inserted, no one posts 0x10 automatically** — the controller waits for a wake-up (button,
RTC alarm, or a SoC command). Timeouts only switch off.

## 4. Button power-on path [STATIC]

Chain: 117 contacts (banks 0x200139FA/0x20013B78, SwMngCyc, validator 0x0803237C
{key, subcode, duration ≤0x3E8 ms}) → router 0x080228CC → event bits. Wake-up
keys (table 0x08040F88): **{0x0B, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14}**;
thresholds: subcode ≥8 for 0x0B/0x0E/0x12, **≥4 for 0x14** — 0x14 is almost certainly the ON/OFF lever
(the lowest threshold). Keys 0x0B/0x0E/0x12 — presumably the Playback/Movie buttons
(there is no direct correspondence with the table of the Z8-generation reports — a different code space there).
Wake (bit1, value 2) → 0x0802D445 → post 0x400 → in the "cold" state a post of 0x10.

## 5. POWER-ON: precondition and sequence [STATIC+UNI]

The handler of 0x10 → 0x0802E0DC:
1. **Precondition 0x0802E3E8**: I2C dialog with the power chip (PMIC) + line test
   (0x0802DF8C/0x0802DFD8, pulse reading of IDR). **Failure → return 1 → no power applied,
   mode 9**, the lines are latched off (0x0802E1D0(0)).
2. Up to 4 attempts: pre-pin, delay 2000, **main-enable = 1**, check, reset-release, line test.

**Executed in Unicorn** (doc trace `../tmp/exemu/invoke-poweron_0802e0dc_r0.log`):

```
C4 → LOW (hold/reset net)
C9 → HIGH (pre-power)         [also rises already when the battery is inserted]
pause ~0x7D0 ticks
C1 → HIGH   ← MAIN POWER ENABLER OF THE SoC (high confidence)
re-initialization of the ports, then:
F0/F1/F3/F4 → HIGH (0x001B, power/hold latches)
B7 → HIGH;  D11+D15 → HIGH (0x8800)
```

Staged rails (array 0x20014D68, the order is proven): **D11, E1, D8, A6, B8, B9, C5**.
Power-OFF (0x0802E1D0): arg=0 → F0/F1/F3/F4 **SET** (the SoC power is held off);
arg=1 → reset. When the battery is inserted, C9 and the F bank rise immediately (`boot-gpio.log`, 69 events).

Pin tables: 114 GPIO descriptors @0x2000DD20 (idx = port×16+pin; CSV in `../tmp/exemu/`),
pool 0x2000DDC0-0x2000E430 + I2C expander pins (0x2000E440, port 0x40005400), the power F bank
@0x20014D48 = {F0,F1,F3,F4,F5,F6,F7,F8}.

## 6. CDSCFLAG and MAKEMODEINDI [STATIC]

- **CDSCFLAG** (module, 0x08021130): receives "system down" notifications (0x04050001 —
  switch off 4 subobjects; they send the power-off 0x0802CC24 and the hard off) and "system up"
  (0x04050002 — semaphore; it sends the power-on handler after success). **This is not a switch**: it
  is notified after the fact. The codes 0x04050001/02 are internal inter-module ones, they do not arrive via USART2.
- **MAKEMODEINDI** (0x080255E4): reads the persistent banks 0x08004000/0x08008000/0x0800C000
  (MAKE/MODE/INDI; erased in our dump) and sends the SoC a message of type 0x13. It does not affect the boot.

## 7. Verdicts on the hypotheses

| Hypothesis | Verdict |
|---|---|
| "The EX MCU holds the card signal / the boot path" | **refuted**: there is no card/USB/SDIO code; 0x2B000010 bit8 — the mechanical CD of the slot |
| "A UART command can switch the SoC on" | **refuted**: all 8 commands are status ones |
| "The buttons can switch it on" | **confirmed by code**: the ON lever (key 0x14) → WAKE → POWER-ON |
| "Why it does not power on" | main candidate: **precondition failure** (PMIC dialog/line test — battery authentication) → mode 9, C1 does not rise; with retries >4 → mode 0xA |

## 8. Emulator (reproducibility)

`../tmp/exemu/run_ex1630.py` — Unicorn MCLASS/Cortex-M4, working around four Unicorn defects
(MSR drop → NOP patches+shadows; CONTROL bank; manual exception injection with IPSR; vendor
frequency block 0x42470000). Boot up to the RTOS idle is proven (module names in RAM, 4 context
switches). Dumps: `ram-dump.bin`, `pin-descriptors.csv`, `power-tables.txt`, `boot-gpio.log`,
`invoke-*.log`. The kernel time is frozen (the tick source was not found) — the handlers were called
directly from a clean idle.

## Provenance

- `<workspace>` — the research working space [`Z:\proshivka`](https://github.com/n510z/z50-open-gate/blob/main/collection/README.md) (not included in the repository).
