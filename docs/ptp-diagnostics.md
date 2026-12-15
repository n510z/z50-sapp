# PTP diagnostics on a live Z50

[Русская версия](ptp-diagnostics.ru.md)

Purpose: **before a brick**, while MAIN is alive, the camera's USB is MTP/PTP, and through it you
can safely (read-only) diagnose memory and build state — understand what exactly is broken before
the camera fails completely. On a brick (MAIN never starts) PTP is **unavailable** — then only
the SAPP path ([rescue-guide.md](rescue-guide.md)) remains.

## The channel and basic facts (verified on camera, 2026-11-02)

- USB: PID 0x0444, version string `V2.60`, Windows transport — WPD/MTP, no driver install.
- **The camera must be powered on**: powered off, it answers only the MTP-only DeviceInfo
  (vendor-ext 0xFFFFFFFF) and StartLiveView returns 0x200F. Powered on — 73 operations:
  90C0–90CF, 9201–920F, 9400–9464 (plus 9520–9533 on the Z50).
- Live view: 0x9201 StartLiveView / 0x9203 GetLiveViewImage — a 640×360 JPEG frame (384-byte
  header); 0x920A/0x920B — start/stop movie recording (for recording auto-tests).
- An unknown opcode → a clean 0x2005/0x2006/0x201D refusal (does not hang the camera) — safe to
  probe with.

## The 0x94FD / 0x94FE / 0x94FF service channel (present in stock Z50)

Opened up by summershrimp/NikonUnlock (Z6/Z7, MIT) and confirmed in the stock Z50 by our scripts
(`find_service_ops.py`, `dump_ptp_optable.py` — emulator tree):

- three vendor opcodes: **0x94FD** (no data phase), **0x94FE** (write), **0x94FF** (read);
  the first PTP parameter is the sub-command code;
- the sub-command table holds 161 records; known ones: F001 enter service / F002 exit / F006
  region / F02D read / F02E write / F030 commit;
- an unknown sub-command (e.g. FD01) is rejected cleanly (0x2006/0x201D).

⚠️ **WARNING**: on Z6/Z7 **F001/F02E change NVRAM**. For memory diagnostics use only our own
read-only sub-commands (below) and never F02E.

## Our read-only sub-commands (S69/S70R builds; verified on camera 2026-11-02)

On diagnostic firmware builds (not stock!) we added movie-gated sub-commands:

| Sub-command | Opcode | What it does |
|---|---|---|
| FEE1 | 0x94FD | build identity + gate state (answer in response params) |
| FEE2 | 0x94FD | RAM word reads (4 words per response params) — **no data phase, the most reliable channel** |
| FEE0 | 0x94FF | bulk RAM read ≤ 0x8000 bytes at a time (data phase) |

Camera measurements: live reads in preview **and during video recording**, quick 0.2 s / full
4–5 s, no hangs. Operational lesson: **FEE0 (data phase) hung the PTP stack once (S76) — if PTP
starts timing out (HRESULT 0x80070079), switch to FEE2 (no data phase) or power-cycle**; the
writing variant FEE3 (RAM override, S73+) is not a diagnostic, has nothing to do with rescue,
and is forbidden outside its exact contract
([forbidden-operations.md](forbidden-operations.md)).

Important: **PTP survives video failures** (S71: the resizer stalled, PTP stayed alive) — you can
watch registers and RAM at the very moment of the failure. The reading discipline follows STAGE10
(see "Provenance"): DeviceInfo/GetDevicePropValue/FEE1
and limited FEE2 reads only, a 25 s cap per process, no retries on timeout, raw data goes to the
report, conclusions only from cross-checked regions.

## Vendor opcode 0x90D0 — the candidate from papepopa/d7200fw

- In **papepopa/d7200fw** (D7200), opcode **0x90D0** = **read-only RAM peek 0x10000000–0x27FFFFFF
  from a live STOCK camera over USB** — no firmware patches needed.
- For us that would be the ideal "before / instead of" diagnostic. **Open question**: does 0x90D0
  exist in EG1630 (Z50 C2.60)? — unverified; it is not visible in the EG supported-opcode lists;
  a direct probe is harmless (a 0x2005 refusal breaks nothing).
- Do not confuse it with the service channel: 0x90D0 (if present) works on stock, our FEE* work
  only on our own builds.

## Host side

- Windows: WPD/MTP vendor commands (category GUID `{4D54505x-…}`), no driver install.
  References: Ekrynox/Nikon-Ekrynox-SDK (MIT, all 3 phases), laoziocean-code/z-cloud-ai
  (verified on Z30, EXPEED 6, PID 0x0452).
- Our step-1 tools (canonical location — the emulator tree `tools/z50_usb/`): `z50_ptp.py`
  (WPD transport), `z50_probe.py` (DeviceInfo/events/liveview/service-list), [`INSTRUCTION-RU.md`](https://github.com/n510z/z50-qemu-emulator/blob/main/workspace-2026-12-16/tools/z50_usb/INSTRUCTION-RU.md) —
  verified on the PC (device enumeration, DeviceInfo parser); camera-side verification happened
  later as part of the recording tests.
- comtypes (Windows) is required — the first attempt without it simply finds no camera.

## What NOT to do over PTP

- Write nothing (F02E/FEE3/D1F0 hacks) during a rescue session — reads only.
  (The one verified "harmless" setting is D1F0 ApplicationMode for USB recording; a power cycle
  resets it — but that is testing, not rescue.)
- Do not call the service sub-commands F001/F030 (NVRAM).
- Do not keep a session while it times out: after the first HRESULT 0x80070079 — stop, power-cycle,
  save the session log.

## Provenance

workspace: [`zf-research/STAGE10-LIVE-USB-RU.md`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/zf-research/STAGE10-LIVE-USB-RU.md) (the STAGE10 live-PTP reading
discipline).
