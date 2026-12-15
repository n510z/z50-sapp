# Sources, history and open questions

[Русская версия](credits-and-history.ru.md)

## External projects — where the method and the policy come from (with credits)

| Project | What we took | Author status |
|---|---|---|
| **WonderLantern/z5-sapp-rescue** | **The rescue method**: SAPP*.BIN is loaded by the bootloader without any signature; **the critical "3 buttons BEFORE battery" rule** (proven on a real Z5 C1.50 brick, 2026-12-02); the 10-point NOR-writer checklist; the warning about MMU-on calls to the SD driver (writes land past the flash, 0x10000000 → RAM) | Code withdrawn by the authors (clean-room cleanup, 2026-12-02); docs + SAPP_DATA_IO remain; our rules are built on their documentation |
| **WonderLantern/z30-sapp** | a bare-metal SAPP.BIN for the **Z30 — our EXPEED 6 chip class**: a recovery environment with LCD bring-up from the NOR bootloader, a menu, NOR backup, a USB probe; "screen = log" on hangs; Unicorn tests of the whole image | Code withdrawn; the methodology and test bench remain the reference for our SAPP applications |
| **ArcaneLantern** (org) | **The AGENTS.md safety policy**: the full forbidden-category list for boot-time/persistent code, the self-removal rule (2 cold boots with no card), guards (100% stock-byte match, read-back, auto-undo, pinned SHA-256); the trigger was a lost camera on 2026-11-28 | An active org (Sony BIONZ XR); their 5-step patch anatomy transfers 1:1 to the Z50 |
| **papepopa/d7200fw** | vendor PTP opcode **0x90D0** = read-only RAM peek 0x10000000–0x27FFFFFF from a live stock camera | A candidate for our diagnostic tooling; presence in EG1630 (Z50) unverified |
| **11ly322/nextz5-fw** (Z5) | **unsigned module acceptance** by the container: a bare module passes on a single CRC16, the container digest is bypassed; XOR masks T1/T2/T3 universal for the Z50 | Details and our rebuild pipeline live in the **z50-firmware-re** repository |
| **summershrimp/NikonUnlock** (Z6/Z7, MIT) | discovery of the **PTP service channel** 0x94FD/94FE/94FF; confirmed in stock Z50 by our scripts | The canonical source of the F001/F02D/F02E model |
| **Ekrynox/Nikon-Ekrynox-SDK**, **laoziocean-code/z-cloud-ai** | host-side WPD/MTP vendor commands (3 phases); verified on a Z30 (EXPEED 6) | MIT / reference |

The Z50 container format and its signature (SHA1 + a key derived from the seed @0x10000088 in the
boot dump) were reproduced here (2026-11-20) — it lets us assemble **full signed containers** for
the stock menu, but **does not lift** any item of
[forbidden-operations.md](forbidden-operations.md).

## Our history (the Z50 SAPP timeline)

| Date | Event |
|---|---|
| 14 Nov 2026 | boot NOR dump (HWPROBE-3/4, `HWBOOT-4`, 0x10000000–0x1003FFFF) |
| 17 Nov 2026 | DSC BootLoader reverse engineering: the `SAPP*.BIN` format, addresses, gates (doc 17); Playback+MENU+OK confirmed on a healthy camera |
| 17 Nov 2026 | the WN incident ("S155-LOG"): the camera showed "one flash, silence" → analysis showed the EX MCU power-on precondition failed (battery/PMIC), NOT MAIN corruption; SAPP is unreachable in that state (doc 19) |
| 17–18 Nov 2026 | the recovery-r1 → filelog-r1..r3 → **resume-r1…r13** series: debugging via BOOTLOG marks; **resume-r12 — the camera booted** (screen, menu, USB, V2.60); the defect analysis of older builds is the audit (doc 20) |
| 21–29 Nov 2026 | Linux r1…r48 through the SAPP loader ([`build_sapp_linux.py`](../tools/build_sapp_linux.py)): SMP on both cores, USB CDC ACM peek/poke console, the kernel early-mark journal ([`z50_service.py`](../tools/z50_service.py), [`read_z50_card.py`](../tools/read_z50_card.py)) |
| 02–04 Dec 2026 | z5-sapp-rescue published; the "buttons BEFORE battery" rule and the ArcaneLantern policy adopted; this repository created |

## Open questions and gaps (honest)

1. **There is no NOR writer.** PIO NOR reads are proven (filelog-r3: 7 MiB NOR→DDR byte-exact);
   the **NOR write protocol has not been captured** (starting point — code near 0x12A40000).
   That is the main gap between "SAPP works" and "MAIN rescue like z5-sapp-rescue".
2. **"Buttons before battery" has not been exercised on a bricked Z50** — we never had a brick
   with an intact MAIN block. The rule is adopted from the Z5 precedent and agrees with our
   static EX MCU model.
3. **Opcode 0x90D0 in EG1630 is unverified** (it exists on the D7200).
4. The exact polarity/mechanics of the "buttons → port 7 bit 9" line are not confirmed by a
   schematic (the model comes from negative results and the static gate check).
5. The consolidated safety document in the workspace was never written (the corresponding folder
   stayed empty); this repository covers the topic on its own.
6. EX MCU: the real family-0x11 handler (and the full behaviour of the button line) is not
   located — there is a disassembly and a partial boot-trace map (the EX Ghidra export).

## Provenance

workspace: [`mv10/docs`](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/docs) (docs 17/19/20/22/32); workspace: [`линукс/sapp`](https://github.com/n510z/z50-open-gate/tree/main/collection/workspace-archive/linux-r1-r102/sapp);
workspace: [`isledovania/2026-12-03-NIKON-SEARCH-ITOGI-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-03-NIKON-SEARCH-ITOGI-RU.md) (§1.3, §2);
workspace: Z:\proshivka\zf-research\STAGE10-LIVE-USB-RU.md.
