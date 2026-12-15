"""SAPP linux-r3: load zImage + DTB + initramfs from the card and enter Linux on CPU0.

Builds on the camera-proven SAPP pieces in mv10/apps/fwpatch:
  * bootstrap SAPP.BIN (< 512 bytes): loader card re-init, mount, stage-two read in 128-byte
    requests (filelog-r3, resume-r1..r12 on camera); here it reads A:\\LNXSTG.BIN;
  * BOOTLOG.BIN single-sector PIO journal (filelog-r3 on camera);
  * light deinit before the jump: TLBIALL, 0x6ec, 0x5bc(1) (GIC off), 0x854 - the order resume-r8..r12
    ran on camera, with log writes after 0x854 through the temporary [0x28000000]=7 gate.

Unlike resume-rN the loader's own DDR set-up is kept (no 0xa838, no 0x10020394, no window writes):
resume-r4 jumped with it, resume-r5 measured that it serves exactly 0xA0000000-0xDFFFFFFF, so Linux
gets that 1 GiB window (DT memory node) and nothing else. Core 1 stays in the loader's ROM park loop.

Files are read with the ROM FAT API in 128-byte requests (never a full-sector direct transfer), straight
into DDR, then checked with CRC32 against values compiled into this stage. Entry: ARM state, SVC,
A/I/F masked, MMU and D-cache off, r0=0, r1=~0, r2=DTB, pc=zImage (Documentation/arm/booting.rst).

LED (LED-off pulses, as in all SAPP kits): 1 runs | 2 card init | 3 mounted | 4 LNXSTG ok |
5 BOOTLOG located | flicker = reading files (toggles every 64 KiB) | steady on = jump done, the kernel
takes over (its own marks: 1 decompressor, 2 kernel entry, 3 cmdline, 4 setup_arch, 5 IRQ, 6 timer,
7 exec /init, then /init: 8 pulses and LED off). Repeating group N = loader error N:
1 card init, 2 mount, 3 LNXSTG, 4 BOOTLOG open/read, 5 sector unseen, 6 PIO read != file,
7 PIO write, 9 file open, 10 read error/short, 11 file too long, 12 CRC32, 13 DDR window check.

linux-r2 (after linux-r1 on camera, 2026-11-21: loader reached 0x92, the kernel never wrote the card):
when KERNLOG.BIN is usable the loader installs the early boot-mark service (z50_service.py) at
0xA0002000, its mailbox at 0xA0001000, sets VBAR to it, writes the first record itself (id 0x0F) and
BOOTLOG 0x93. The kernel calls the service from the decompressor's first instruction on, so the card
shows how far it got even before Linux has a console; exceptions until the kernel's own vectors are
recorded as well.

linux-r3 (after linux-r2 on camera, 2026-11-21: marks up to 0x32, then nothing; all marks at the same
counter value): ROM 0x6b4 restarts the system counter that 0x6ec stopped (CNTCR at [0x7f000004]),
right after the 0x92 entry; the service cleans its mailbox cache lines after every record.

linux-r27 (after linux-r26 on camera, 2026-11-22: PLL 0x153b0803 and RAM_PD 0x58/5C = 0, the DWC3 RAM
window 0x2AA10000 still reads 0 and drops writes, as an isolated power domain does; stock shows data
there): the loader runs what EG 0x10053884 does at its start and SAPP never did, after the files are
loaded and before the hand-over, with a BOOTLOG checkpoint after every step:
  0xA1 PLL [0x04264000]=0x21, [+0x20]=0x153b0803 (EG 0x1002bda4), report+92 = [0x0426A000]
  0xA2 set aliases 0x04281138-14C (EG values), report+84 = [0x04281044]
  0xA3 power domain 0x04281028: clear bits 1,16,17, bit 2 (power), wait 0x12c0 ticks of 0x04266008
       (1 s limit), bit 3 (isolation); report+64/+68 = word before/after, +72 = tick delta
       (bit 31: limit hit), +76 = [0x04281030]
  0xA4 clock enables 0x04280078-88 = 0x73ffffff, ~0, 0x01ffc1ff, 0x31ffffff, 0x4ee; report+80 = [+0x84]
  0xA5 mailbox 0x04287000 commands 0, 1, 3 (100 ms limit each); report+88 bit n = command n answered
The readbacks sit in report words 16..23 (outside the checksummed header; checkpoint_soft owns +24..+36).
Pin functions 0x04281000-14/24 (EG writes them between 0xA3 and 0xA4) are left as the boot ROM set them.

linux-r30 (after linux-r29c on camera, 2026-11-22: DWC3 RAM and GEVNTADR still dead with the r28 domain
on): mode 'domain67' adds the one domain still off under SAPP and on in stock, 0x04281028 power bit 6 /
isolation bit 7 (EG table 0x11D14298 entry 3; no EG runtime caller turns it on, the boot chain does).
After 0xA3: 0xB4 persisted before the writes, clear bit 6, 1 ms, clear bit 7, 1 ms (EG 0x101D9444 order),
0xA6; report+84/+80 = word before/after, +88 = 0x67000000 marks this mode.

linux-r31 (after linux-r30 on camera, 2026-11-22: 0x04281028 = stock 0x31004110, DWC3 RAM still dead):
mode 'clocks' adds the EG boot clock write 0x04280078-88 (0x73ffffff, ~0, 0x01ffc1ff, 0x31ffffff, 0x4ee)
after 0xA6. EG sets nearly every bit at boot and drivers clear single bits later; the stock USB-mode
dump keeps 0xb1c1f8/0xf0c1c0/0x11f7ffc3/0xee and the TG bits clear, so a set bit most likely means the
clock runs, and under SAPP (all 0) the DWC3 bus master (BMU: GEVNTADR, DEPCMDPAR, GDBGBMU) would have
no clock. 0xB5 persisted before the writes, 1 ms, 0xA4. Report +120..+136 = words before,
+96..+112 = after, +116 = 0xc10c0001 marks this mode. GPIO aliases (r27 A2) and the mailbox stay out.

linux-r32 (after linux-r30/r31 on camera, 2026-11-22: domains and CLKSTOP at stock, DWC3 bus master still
dead): 0x04281038-4C are IP clock-enable/reset-release words with set (+0x100) and clear (+0x200) aliases,
like Sony CXD90045 CLKRST (IPCLKEN1 USB30DRD_ACLK, IPRESET2 PRST_USB30); EG drivers pulse their own bits
(clear, then set) through gpio_power_bits 0x101D9250/0x101D9288, the USB modules never do, and SAPP has
only 0x40 bit 11 and 0x44 bit 21. Mode 'clkrst' sets, through the set aliases, the stock bits that no EG
driver toggles (EG sets them once at boot in 0x10053884): 0x3C 0x0f070000, 0x40 0xcc900100,
0x44 0xa019a000, 0x4C 0x20080a0b, one word per checkpoint (0xC1..0xC4, 0xB6 before), then 20 ms.
Report +144..+164 = words 0x38-4C before, +168..+188 = after, +140 = 0xc1c20032 marks this mode.
The r30 domain 6/7 and r31 CLKSTOP steps are left out (the link stopped seeing SOFs in r30/r31).

linux-r33 (after linux-r32 on camera, 2026-11-22: the four words read back as written, the link saw SOFs,
GEVNTADR and the DWC3 bus master still dead): mode 'clkstock' does r32 and then sets the remaining stock
bits of 0x04281038-4C (the ones EG drivers pulse at run time; several callers load desc from tables, so
the USB bit may be among them), one word per checkpoint: 0x38 0x00860b00 (0xC5), 0x3C 0x52 (0xC6),
0x40 0x11000000 (0xC7), 0x44 0x1004108a (0xC8), 0x48 0x80 (0xC9), 0x4C 0x1003b1b0 (0xCA), 20 ms, 0xA8.
The words end at the stock dump values; bits EG sets at boot and clears later (r27) stay off.
Report as r32, marker +140 = 0xc1c20033.

linux-r34 (after linux-r33 on camera, 2026-11-22: 0x38 written, the 0x3C run-time bits 1/4/6 killed the
card, 7 flashes): mode 'clkmbox' is r32 (card-safe on the camera) plus the end of EG 0x10053884: commands
0, 1, 3 to 0x04287000 ([+0] = cmd << 12, [+0x10] = 0xA1, wait [+4] bit 0, [+4] = 1; EG waits forever,
here 100 ms each). Stock status words +0xC/+0x14/+0x18 read 0x3C, under SAPP 0x3F (r22: not writable).
0xB7 persisted before, 0xA5 after. Report +192 = 0xc1c20034, +196..+224 words +0..+0x1C before,
+228 = answered bits (bit n = command n), +232..+260 words after. Pin words 0x04281000-14 stay out.

linux-r35 (after linux-r34 on camera: mailbox answered 0/1/3, status 0x3F -> 0x34; and USBCLK on stock
EG1630WI, 2026-11-22: before the USB power-up the stock DWC3 reads exactly like SAPP (GEVNTADR 0, window 0,
GDBGBMU 0, glue 0x408, PHY 0), so the dead bus master is the normal pre-init state; stock vs SAPP still
differ in 0x04281030 = 0x09032C00 vs 0x3F001303): power domain 8 of the EG table (0x04281030, power bit 0,
isolation bit 1) is turned off by the USB module (0x1036bad2 -> FUN_1024a8b0) and set up by FUN_1024d00c(0):
domain 8 off (bits 0/1 set), FUN_101d93d2 fields &0xfff800fb | 0x32c00 (only while isolated), domain on
(bit 0 clear, 1 ms, bit 1 clear, FUN_101d9444), FUN_101d9418(9): bits 24-29 = 9 (only with bits 0/1 clear).
From the SAPP word this ends at the stock 0x09032C00. 0xB8 before, 0xA9 after. Report +264 = 0xc1c20035,
+268/+272 0x04281030 before/after, +276/+280 0x0426A000 before/after (stock 0x1F, SAPP 0x0F).

linux-r36 (after linux-r35 on camera: 0x04281030 = stock, still dead; USBCLK 2 on stock EG1630WI took the
first full snapshot with USB up, camera-runs/usbclk3-*): mode 'stockall' = r35 plus every remaining
stock-with-USB-up word of the clock blocks, one step per checkpoint: D1 CLKSTOP 0x7C..0x88 = 0xFFFFFFFF,
0x01FFC1FF, 0x11FFFFC3, 0xEE (stock; r31 wrote the EG boot superset safely); D2 0x04280024 |= 1,
0x04280034 |= 0x50000000; D3 0x04281020 = 0x90000 (EG 0x1002c300; stock reads 0x10101); D4 0x04281034 |=
0x20000000 (FUN_101d95a6 style); D5..DA set aliases of 0x38-0x4C up to the stock words except 0x3C bits
1/4/6 (killed the card in r33); DB RAM_PD 0x04281058 = 0x20000000, 0x5C = 0 (stock; last, r29 hung on a
RAM_PD write in the kernel). 0xB9 before. Report +284 = 0xc1c20036, +288.. 18 words after (see reader).

linux-r37 (after linux-r36 on camera, 2026-11-22: every word reached stock, 0x0426A000 = 0x1F for the first
time, then the decompressor died (prefetch abort at 0, decompression slower): a block woken by r36 likely
wrote DDR. USBCLK 3 on stock: GTXTHRCFG does not hold a write even there, so it never was a symptom):
mode 'stockprobe' = r36 without the RAM_PD step (prime suspect, r29 hung on it too) and with a DWC3 write
probe P1 after the r35 part (0xE1 before) and P2 after the stock words (0xE2 before): GEVNTADR before /
after writing 0xA0001000 (Linux-style) / 0xC95C8C00 (the stock EG value) / 0x1000, then 0; GEVNTSIZ before /
after 0x400 (control, restored); DEPCMDPAR1 after 0xC95C7420 (then 0); GDBGBMU; GCTL. 9 words each:
P1 at +364, P2 at +400, +436 = 0xc1c20037.
linux-r38 (after linux-r37 on camera: hung at 0xE1, the first DWC3 access): the probe opens the bus gate
0x28000000 = 0xF first (EG FUN_103303c2; bit 3 = USB, the loader keeps 7 = card only) and writes 7 back after.
linux-r39 (after linux-r38 on camera: still hung at 0xE1 with the gate open - the loader cannot touch the DWC3
before the kernel's reset cycle, and has no abort guard): mode 'stocknopd' = r36 without the RAM_PD step and
without loader probes; the kernel's own GEVNTADR test (z50-stages.c, ~48 s) reports under nearly stock clocks.
"""
import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
FWPATCH = HERE.parents[1] / 'mv10' / 'apps' / 'fwpatch'
sys.path.insert(0, str(FWPATCH))
import build_sapp_filelog as fl  # noqa: E402
from sapp_pio_log import PIO_ASM  # noqa: E402
import z50_service as svc  # noqa: E402

STAGE_NAME = 'A:\\LNXSTG.BIN'
WINDOW = (0xA0000000, 0xE0000000)          # resume-r5 DDR scan under the loader's own set-up
FILES = (('zImage', 'A:\\ZIMAGE'), ('dtb', 'A:\\Z50.DTB'), ('initramfs', 'A:\\INITRD.GZ'))
STAGE_BASE = {'zImage': 0x80, 'dtb': 0x84, 'initramfs': 0x88}
ERR_OPEN, ERR_READ, ERR_LONG, ERR_CRC, ERR_DDR = 9, 10, 11, 12, 13
# Kernel card log (kernel/src/arch/arm/mach-milbeaut/z50-stages.c): KERNLOG.BIN, KLOG_SECTORS sectors,
# each with a trailer at +480: magic, index, sequence, 0, nonce. The loader proves the file is
# contiguous on the card (every sector's absolute LBA seen by the ROM read = first + index) and
# writes "z50log=<arg0>,<step>,<count>" into the DTB placeholder; otherwise Linux boots without it.
KLOG_NAME = 'A:\\KERNLOG.BIN'
KLOG_SECTORS = 512
KLOG_MAGIC = 0x474f4c4b
KLOG_NONCE = (0x5a3c9e21, 0x0b7d4f66, 0xd2e81a93, 0x6c45b0f7)
PLACEHOLDER = b'z50log=00000000,000,000'
LED_REG = 0x04282020
SEED = (struct.pack('<I', 0x31474c53) + bytes(492) +
        struct.pack('<4I', 0xc7461e9a, 0x40d258b3, 0xb9a17562, 0x8ec034df))
call = fl.call


# Raw ARM Image extracted from the validated r48 gzip member.
DIRECT_IMAGE_SHA256 = 'f54a28c398e8c63ea16b3dd8157a5f10e2e04b16e6bfa4e13bcdfe2d4ddcee73'


def direct_kernel_image(zimage, raw_digest=None):
    if raw_digest is None:
        if hashlib.sha256(zimage).hexdigest() != '523a4b141015d85ae6c8494403b70e5142392a15f0b0e9be2f1963f7ac0432f8':
            raise ValueError('unknown compressed kernel')
        raw_digest = DIRECT_IMAGE_SHA256
    decoder = zlib.decompressobj(31)
    image = decoder.decompress(zimage[zimage.index(bytes.fromhex('1f8b08')):])
    if not decoder.eof or hashlib.sha256(image).hexdigest() != raw_digest:
        raise ValueError('invalid embedded kernel')
    return image


def kernlog_seed():
    sectors = []
    for i in range(KLOG_SECTORS):
        text = b'Z50 KERNLOG v1\nempty: the kernel has not written here yet\n' if i == 0 else b''
        sectors.append(text.ljust(480, b'\0') + struct.pack('<4I', KLOG_MAGIC, i, 0, 0) +
                       struct.pack('<4I', *KLOG_NONCE))
    return b''.join(sectors)


def placeholder_offset(dtb):
    at = dtb.find(PLACEHOLDER)
    if at < 0 or dtb.find(PLACEHOLDER, at + 1) >= 0:
        raise ValueError('DTB bootargs need exactly one z50log placeholder')
    return at


def file_table(images, window=WINDOW, direct_image=False, raw_digest=DIRECT_IMAGE_SHA256):
    """images: name -> (address, bytes). Checks the layout this stage can promise."""
    spans = []
    for name, _ in FILES:
        addr, data = images[name]
        if addr % 8 or not window[0] <= addr < addr + len(data) <= window[1] or not data:
            raise ValueError(f'{name}: outside the loader DDR window')
        for other, lo, hi in spans:
            if addr < hi and lo < addr + len(data):
                raise ValueError(f'{name} overlaps {other}')
        spans.append((name, addr, addr + len(data)))
    for name, lo, hi in spans:
        if lo < svc.SERVICE + 0x1000 and svc.MAILBOX < hi:
            raise ValueError(f'{name} overlaps the boot-mark service')
    z = images['zImage'][1]
    if direct_image:
        if window != FULL_DDR or images['zImage'][0] != 0x80008000 or hashlib.sha256(z).hexdigest() != raw_digest:
            raise ValueError('invalid direct Image or entry address')
    elif z[36:40] != bytes.fromhex('18286f01'):
        raise ValueError('not an ARM zImage')
    d = images['dtb'][1]
    if d[:4] != bytes.fromhex('d00dfeed') or struct.unpack_from('>I', d, 4)[0] != len(d):
        raise ValueError('not a flattened device tree')
    return spans

# linux-r27: what EG 0x10053884 (and 0x1002bda4 for the PLL) does at its start; r7 = report.
EG_POWERUP_ASM = '''
    eg_powerup:
        push {r4-r6,lr}
        movw r4,#0x4000
        movt r4,#0x0426
        movs r0,#0x21
        str r0,[r4]
        ldr r0,=0x153b0803
        str r0,[r4,#0x20]
        dsb sy
        movw r1,#48000
        bl eg_delay
        movw r4,#0xa000
        movt r4,#0x0426
        ldr r0,[r4]
        str r0,[r7,#92]
        movs r1,#0xa1
        bl checkpoint

        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x860b70
        str.w r0,[r4,#0x138]
        ldr r0,=0x1f1f0052
        str.w r0,[r4,#0x13c]
        ldr r0,=0xdd9b6b7f
        str.w r0,[r4,#0x140]
        ldr r0,=0xbb7db08a
        str.w r0,[r4,#0x144]
        ldr r0,=0x30004480
        str.w r0,[r4,#0x148]
        ldr r0,=0x30bbbbbb
        str.w r0,[r4,#0x14c]
        dsb sy
        ldr r0,[r4,#0x44]
        str r0,[r7,#84]
        movs r1,#0xa2
        bl checkpoint

        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,[r4,#0x28]
        str r0,[r7,#64]
        ldr r1,=0xfffcfffd
        ands r0,r1
        str r0,[r4,#0x28]
        ldr r0,[r4,#0x28]
        bic r0,r0,#4
        str r0,[r4,#0x28]
        dsb sy
        movw r5,#0x6000
        movt r5,#0x0426
        ldr r6,[r5,#8]
        mrrc p15,0,r2,r3,c14
    egp_dom_wait:
        ldr r0,[r5,#8]
        subs r0,r0,r6
        movw r1,#0x12c0
        cmp r0,r1
        bhs egp_dom_done
        mrrc p15,0,r1,r3,c14
        subs r1,r1,r2
        ldr r3,=48000000
        cmp r1,r3
        blo egp_dom_wait
        orr r0,r0,#0x80000000
    egp_dom_done:
        str r0,[r7,#72]
        ldr r0,[r4,#0x28]
        bic r0,r0,#8
        str r0,[r4,#0x28]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x28]
        str r0,[r7,#68]
        ldr r0,[r4,#0x30]
        str r0,[r7,#76]
        movs r1,#0xa3
        bl checkpoint

        movw r4,#0x0000
        movt r4,#0x0428
        ldr r0,=0x73ffffff
        str r0,[r4,#0x78]
        mov.w r0,#-1
        str r0,[r4,#0x7c]
        ldr r0,=0x01ffc1ff
        str.w r0,[r4,#0x80]
        ldr r0,=0x31ffffff
        str.w r0,[r4,#0x84]
        movw r0,#0x4ee
        str.w r0,[r4,#0x88]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x84]
        str r0,[r7,#80]
        movs r1,#0xa4
        bl checkpoint

        movw r4,#0x7000
        movt r4,#0x0428
        movs r5,#0
        movs r0,#0
        bl eg_mbox
        movs r0,#1
        bl eg_mbox
        movs r0,#3
        bl eg_mbox
        str r5,[r7,#88]
        movs r1,#0xa5
        bl checkpoint
        pop {r4-r6,pc}

    @ r0 = command, r4 = 0x04287000: the EG 0x1005392e handshake with a 100 ms limit; bit r0 of r5 = answered
    eg_mbox:
        push {r6,lr}
        mov r6,r0
        lsls r1,r0,#12
        str r1,[r4]
        movs r1,#0xa1
        str r1,[r4,#0x10]
        dsb sy
        mrrc p15,0,r2,r3,c14
    egp_mb_wait:
        ldr r0,[r4,#4]
        lsls r0,r0,#31
        bne egp_mb_ok
        mrrc p15,0,r1,r3,c14
        subs r1,r1,r2
        ldr r3,=4800000
        cmp r1,r3
        blo egp_mb_wait
        pop {r6,pc}
    egp_mb_ok:
        movs r0,#1
        str r0,[r4,#4]
        lsls r0,r6
        orrs r5,r0
        pop {r6,pc}

    @ r1 = generic-timer ticks (48 MHz) to wait
    eg_delay:
        mrrc p15,0,r2,r3,c14
    egp_delay_loop:
        mrrc p15,0,r0,r3,c14
        subs r0,r0,r2
        cmp r0,r1
        blo egp_delay_loop
        bx lr
        .align 2
        .ltorg
'''

# linux-r30: power domain bits 6 (power) / 7 (isolation) of 0x04281028, after the r28 domain step.
DOMAIN67_ASM = '''
        movs r1,#0xb4
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,[r4,#0x28]
        str r0,[r7,#84]
        bic r0,r0,#0x40
        str r0,[r4,#0x28]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x28]
        bic r0,r0,#0x80
        str r0,[r4,#0x28]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x28]
        str r0,[r7,#80]
        mov.w r0,#0x67000000
        str r0,[r7,#88]
        movs r1,#0xa6
        bl checkpoint
'''

# linux-r31: EG boot clock enables (EG 0x10053884 A4 values), after the r30 domain step.
CLOCKS_ASM = '''
        movs r1,#0xb5
        bl checkpoint
        movw r4,#0x0000
        movt r4,#0x0428
        ldr r0,[r4,#0x78]
        str r0,[r7,#120]
        ldr r0,[r4,#0x7c]
        str r0,[r7,#124]
        ldr r0,[r4,#0x80]
        str r0,[r7,#128]
        ldr r0,[r4,#0x84]
        str r0,[r7,#132]
        ldr r0,[r4,#0x88]
        str r0,[r7,#136]
        ldr r0,=0x73ffffff
        str r0,[r4,#0x78]
        mov.w r0,#-1
        str r0,[r4,#0x7c]
        ldr r0,=0x01ffc1ff
        str.w r0,[r4,#0x80]
        ldr r0,=0x31ffffff
        str.w r0,[r4,#0x84]
        movw r0,#0x4ee
        str.w r0,[r4,#0x88]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x78]
        str r0,[r7,#96]
        ldr r0,[r4,#0x7c]
        str r0,[r7,#100]
        ldr r0,[r4,#0x80]
        str r0,[r7,#104]
        ldr r0,[r4,#0x84]
        str r0,[r7,#108]
        ldr r0,[r4,#0x88]
        str r0,[r7,#112]
        ldr r0,=0xc10c0001
        str r0,[r7,#116]
        movs r1,#0xa4
        bl checkpoint
'''

# linux-r32: boot-only IP clock/reset enables 0x04281038-4C through the set aliases (EG 0x10053884 A2 subset).
CLKRST_ASM = '''
        movs r1,#0xb6
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,[r4,#0x38]
        str r0,[r7,#144]
        ldr r0,[r4,#0x3c]
        str r0,[r7,#148]
        ldr r0,[r4,#0x40]
        str r0,[r7,#152]
        ldr r0,[r4,#0x44]
        str r0,[r7,#156]
        ldr r0,[r4,#0x48]
        str r0,[r7,#160]
        ldr r0,[r4,#0x4c]
        str r0,[r7,#164]
        ldr r0,=0x0f070000
        str.w r0,[r4,#0x13c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc1
        bl checkpoint
        ldr r0,=0xcc900100
        str.w r0,[r4,#0x140]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc2
        bl checkpoint
        ldr r0,=0xa019a000
        str.w r0,[r4,#0x144]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc3
        bl checkpoint
        ldr r0,=0x20080a0b
        str.w r0,[r4,#0x14c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc4
        bl checkpoint
        ldr r1,=960000
        bl eg_delay
        ldr r0,[r4,#0x38]
        str r0,[r7,#168]
        ldr r0,[r4,#0x3c]
        str r0,[r7,#172]
        ldr r0,[r4,#0x40]
        str r0,[r7,#176]
        ldr r0,[r4,#0x44]
        str r0,[r7,#180]
        ldr r0,[r4,#0x48]
        str r0,[r7,#184]
        ldr r0,[r4,#0x4c]
        str r0,[r7,#188]
        ldr r0,=0xc1c20032
        str r0,[r7,#140]
        movs r1,#0xa7
        bl checkpoint
'''

# linux-r33: 0x04281038-4C up to the stock dump values (r32 boot-only bits first, then the run-time ones).
CLKSTOCK_ASM = '''
        movs r1,#0xb6
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,[r4,#0x38]
        str r0,[r7,#144]
        ldr r0,[r4,#0x3c]
        str r0,[r7,#148]
        ldr r0,[r4,#0x40]
        str r0,[r7,#152]
        ldr r0,[r4,#0x44]
        str r0,[r7,#156]
        ldr r0,[r4,#0x48]
        str r0,[r7,#160]
        ldr r0,[r4,#0x4c]
        str r0,[r7,#164]
        ldr r0,=0x0f070000
        str.w r0,[r4,#0x13c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc1
        bl checkpoint
        ldr r0,=0xcc900100
        str.w r0,[r4,#0x140]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc2
        bl checkpoint
        ldr r0,=0xa019a000
        str.w r0,[r4,#0x144]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc3
        bl checkpoint
        ldr r0,=0x20080a0b
        str.w r0,[r4,#0x14c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc4
        bl checkpoint
        ldr r0,=0x00860b00
        str.w r0,[r4,#0x138]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc5
        bl checkpoint
        ldr r0,=0x00000052
        str.w r0,[r4,#0x13c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc6
        bl checkpoint
        ldr r0,=0x11000000
        str.w r0,[r4,#0x140]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc7
        bl checkpoint
        ldr r0,=0x1004108a
        str.w r0,[r4,#0x144]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc8
        bl checkpoint
        ldr r0,=0x00000080
        str.w r0,[r4,#0x148]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xc9
        bl checkpoint
        ldr r0,=0x1003b1b0
        str.w r0,[r4,#0x14c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xca
        bl checkpoint
        ldr r1,=960000
        bl eg_delay
        ldr r0,[r4,#0x38]
        str r0,[r7,#168]
        ldr r0,[r4,#0x3c]
        str r0,[r7,#172]
        ldr r0,[r4,#0x40]
        str r0,[r7,#176]
        ldr r0,[r4,#0x44]
        str r0,[r7,#180]
        ldr r0,[r4,#0x48]
        str r0,[r7,#184]
        ldr r0,[r4,#0x4c]
        str r0,[r7,#188]
        ldr r0,=0xc1c20033
        str r0,[r7,#140]
        movs r1,#0xa8
        bl checkpoint
'''

# linux-r34: EG 0x10053884 mailbox commands 0, 1, 3 (0x1005392e) with a 100 ms limit each, after r32.
MBOX_ASM = '''
        movs r1,#0xb7
        bl checkpoint
        movw r4,#0x7000
        movt r4,#0x0428
        ldr r0,[r4,#0x0]
        str r0,[r7,#196]
        ldr r0,[r4,#0x4]
        str r0,[r7,#200]
        ldr r0,[r4,#0x8]
        str r0,[r7,#204]
        ldr r0,[r4,#0xc]
        str r0,[r7,#208]
        ldr r0,[r4,#0x10]
        str r0,[r7,#212]
        ldr r0,[r4,#0x14]
        str r0,[r7,#216]
        ldr r0,[r4,#0x18]
        str r0,[r7,#220]
        ldr r0,[r4,#0x1c]
        str r0,[r7,#224]
        movs r5,#0
        movw r1,#0x0
        str r1,[r4]
        movs r1,#0xa1
        str r1,[r4,#0x10]
        dsb sy
        mrrc p15,0,r2,r3,c14
    mbx0_wait:
        ldr r0,[r4,#4]
        lsls r0,r0,#31
        bne mbx0_ok
        mrrc p15,0,r1,r3,c14
        subs r1,r1,r2
        ldr r3,=4800000
        cmp r1,r3
        blo mbx0_wait
        b mbx0_done
    mbx0_ok:
        movs r0,#1
        str r0,[r4,#4]
        orr r5,r5,#1
    mbx0_done:
        movw r1,#0x1000
        str r1,[r4]
        movs r1,#0xa1
        str r1,[r4,#0x10]
        dsb sy
        mrrc p15,0,r2,r3,c14
    mbx1_wait:
        ldr r0,[r4,#4]
        lsls r0,r0,#31
        bne mbx1_ok
        mrrc p15,0,r1,r3,c14
        subs r1,r1,r2
        ldr r3,=4800000
        cmp r1,r3
        blo mbx1_wait
        b mbx1_done
    mbx1_ok:
        movs r0,#1
        str r0,[r4,#4]
        orr r5,r5,#2
    mbx1_done:
        movw r1,#0x3000
        str r1,[r4]
        movs r1,#0xa1
        str r1,[r4,#0x10]
        dsb sy
        mrrc p15,0,r2,r3,c14
    mbx3_wait:
        ldr r0,[r4,#4]
        lsls r0,r0,#31
        bne mbx3_ok
        mrrc p15,0,r1,r3,c14
        subs r1,r1,r2
        ldr r3,=4800000
        cmp r1,r3
        blo mbx3_wait
        b mbx3_done
    mbx3_ok:
        movs r0,#1
        str r0,[r4,#4]
        orr r5,r5,#8
    mbx3_done:
        str r5,[r7,#228]
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x0]
        str r0,[r7,#232]
        ldr r0,[r4,#0x4]
        str r0,[r7,#236]
        ldr r0,[r4,#0x8]
        str r0,[r7,#240]
        ldr r0,[r4,#0xc]
        str r0,[r7,#244]
        ldr r0,[r4,#0x10]
        str r0,[r7,#248]
        ldr r0,[r4,#0x14]
        str r0,[r7,#252]
        ldr r0,[r4,#0x18]
        str r0,[r7,#256]
        ldr r0,[r4,#0x1c]
        str r0,[r7,#260]
        ldr r0,=0xc1c20034
        str r0,[r7,#192]
        movs r1,#0xa5
        bl checkpoint
'''

# linux-r35: EG FUN_1024d00c(0) on power domain 8 (0x04281030), after r34.
DOM8_ASM = '''
        movs r1,#0xb8
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        movw r5,#0xa000
        movt r5,#0x0426
        ldr r0,[r4,#0x30]
        str.w r0,[r7,#268]
        ldr r0,[r5]
        str.w r0,[r7,#276]
        ldr r0,[r4,#0x30]
        orr r0,r0,#3
        str r0,[r4,#0x30]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x30]
        ldr r1,=0xfff800fb
        ands r0,r1
        ldr r1,=0x00032c00
        orrs r0,r1
        str r0,[r4,#0x30]
        dsb sy
        ldr r0,[r4,#0x30]
        bic r0,r0,#1
        str r0,[r4,#0x30]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x30]
        bic r0,r0,#2
        str r0,[r4,#0x30]
        dsb sy
        ldr r0,[r4,#0x30]
        ldr r1,=0xc0ffffff
        ands r0,r1
        orr r0,r0,#0x09000000
        str r0,[r4,#0x30]
        dsb sy
        movw r1,#48000
        bl eg_delay
        ldr r0,[r4,#0x30]
        str.w r0,[r7,#272]
        ldr r0,[r5]
        str.w r0,[r7,#280]
        ldr r0,=0xc1c20035
        str.w r0,[r7,#264]
        movs r1,#0xa9
        bl checkpoint
'''

# linux-r36: the remaining stock-with-USB-up words of the clock blocks (USBCLK 2 snapshot), after r35.
STOCKALL_ASM = '''
        movs r1,#0xb9
        bl checkpoint
        movw r4,#0x0000
        movt r4,#0x0428
        ldr r0,=0xffffffff
        str.w r0,[r4,#0x7c]
        ldr r0,=0x01ffc1ff
        str.w r0,[r4,#0x80]
        ldr r0,=0x11ffffc3
        str.w r0,[r4,#0x84]
        ldr r0,=0x000000ee
        str.w r0,[r4,#0x88]
        dsb sy
        movw r1,#48000
        bl eg_delay
        movs r1,#0xd1
        bl checkpoint
        movw r4,#0x0000
        movt r4,#0x0428
        ldr r0,[r4,#0x24]
        orr r0,r0,#1
        str r0,[r4,#0x24]
        ldr r0,[r4,#0x34]
        orr r0,r0,#0x50000000
        str r0,[r4,#0x34]
        dsb sy
        movw r1,#48000
        bl eg_delay
        movs r1,#0xd2
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        mov.w r0,#0x90000
        str r0,[r4,#0x20]
        dsb sy
        movw r1,#48000
        bl eg_delay
        movs r1,#0xd3
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,[r4,#0x34]
        orr r0,r0,#0x20000000
        str r0,[r4,#0x34]
        dsb sy
        movw r1,#48000
        bl eg_delay
        movs r1,#0xd4
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x00860b00
        str.w r0,[r4,#0x138]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xd5
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x00080000
        str.w r0,[r4,#0x13c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xd6
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x110b000f
        str.w r0,[r4,#0x140]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xd7
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x1004108a
        str.w r0,[r4,#0x144]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xd8
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x00000080
        str.w r0,[r4,#0x148]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xd9
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r0,=0x10b3b1b0
        str.w r0,[r4,#0x14c]
        dsb sy
        movw r1,#4800
        bl eg_delay
        movs r1,#0xda
        bl checkpoint
        movw r4,#0x1000
        movt r4,#0x0428
        mov.w r0,#0x20000000
        str r0,[r4,#0x58]
        movs r0,#0
        str r0,[r4,#0x5c]
        dsb sy
        ldr r1,=960000
        bl eg_delay
        movw r5,#0x0000
        movt r5,#0x0428
        ldr r0,[r5,#0x78]
        str.w r0,[r7,#288]
        ldr r0,[r5,#0x7c]
        str.w r0,[r7,#292]
        ldr r0,[r5,#0x80]
        str.w r0,[r7,#296]
        ldr r0,[r5,#0x84]
        str.w r0,[r7,#300]
        ldr r0,[r5,#0x88]
        str.w r0,[r7,#304]
        ldr r0,[r5,#0x24]
        str.w r0,[r7,#308]
        ldr r0,[r5,#0x34]
        str.w r0,[r7,#312]
        ldr r0,[r4,#0x20]
        str.w r0,[r7,#316]
        ldr r0,[r4,#0x34]
        str.w r0,[r7,#320]
        ldr r0,[r4,#0x38]
        str.w r0,[r7,#324]
        ldr r0,[r4,#0x3c]
        str.w r0,[r7,#328]
        ldr r0,[r4,#0x40]
        str.w r0,[r7,#332]
        ldr r0,[r4,#0x44]
        str.w r0,[r7,#336]
        ldr r0,[r4,#0x48]
        str.w r0,[r7,#340]
        ldr r0,[r4,#0x4c]
        str.w r0,[r7,#344]
        ldr r0,[r4,#0x58]
        str.w r0,[r7,#348]
        ldr r0,[r4,#0x5c]
        str.w r0,[r7,#352]
        movw r5,#0xa000
        movt r5,#0x0426
        ldr r0,[r5]
        str.w r0,[r7,#356]
        ldr r0,=0xc1c20036
        str.w r0,[r7,#284]
        movs r1,#0xdb
        bl checkpoint
'''

# linux-r37: DWC3 write probe, r0 = report byte offset of 9 words (see the module notes).
DWPROBE_ASM = '''
    dwprobe:
        push {r4-r6,lr}
        add r6,r7,r0
        mov.w r5,#0x28000000
        movs r0,#0xf
        str r0,[r5]
        dsb sy
        movw r4,#0xc000
        movt r4,#0x2aa0
        ldr.w r0,[r4,#0x400]
        str r0,[r6]
        ldr r0,=0xa0001000
        str.w r0,[r4,#0x400]
        dsb sy
        ldr.w r0,[r4,#0x400]
        str r0,[r6,#4]
        ldr r0,=0xc95c8c00
        str.w r0,[r4,#0x400]
        dsb sy
        ldr.w r0,[r4,#0x400]
        str r0,[r6,#8]
        mov.w r0,#0x1000
        str.w r0,[r4,#0x400]
        dsb sy
        ldr.w r0,[r4,#0x400]
        str r0,[r6,#12]
        movs r0,#0
        str.w r0,[r4,#0x400]
        ldr.w r0,[r4,#0x408]
        str r0,[r6,#16]
        mov.w r0,#0x400
        str.w r0,[r4,#0x408]
        dsb sy
        ldr.w r0,[r4,#0x408]
        str r0,[r6,#20]
        ldr r1,[r6,#16]
        str.w r1,[r4,#0x408]
        ldr r0,=0xc95c7420
        str.w r0,[r4,#0x804]
        dsb sy
        ldr.w r0,[r4,#0x804]
        str r0,[r6,#24]
        movs r0,#0
        str.w r0,[r4,#0x804]
        dsb sy
        ldr.w r0,[r4,#0x16c]
        str r0,[r6,#28]
        ldr.w r0,[r4,#0x110]
        str r0,[r6,#32]
        movs r0,#7
        str r0,[r5]
        dsb sy
        pop {r4-r6,pc}
'''

STOCKPROBE_TAIL = '''
        movw r4,#0x1000
        movt r4,#0x0428
        ldr r1,=960000
        bl eg_delay
        movs r1,#0xdb
        bl checkpoint
'''


def eg_powerup_asm(mode):
    """r28 isolates the domain hypothesis; do not replay board-wide GPIO/clock writes.

    r27 hardware stopped after A1, before A2 was persisted. Keep legacy True for
    reproducing that image; mode='domain' omits GPIO aliases, clocks and mailbox.
    B2 is persisted BEFORE domain writes, so a subsequent failure is distinguishable.
    """
    if mode not in (False, True, 'domain', 'domain67', 'clocks', 'clkrst', 'clkstock', 'clkmbox', 'usbdom',
                    'stockall', 'stockprobe', 'stocknopd'):
        raise ValueError('unknown EG power-up mode')
    if not mode:
        return ''
    if mode is True:
        return EG_POWERUP_ASM
    start = EG_POWERUP_ASM.index('        movw r4,#0x1000')
    domain = EG_POWERUP_ASM.index('        movw r4,#0x1000', start + 1)
    clocks = EG_POWERUP_ASM.index('        movw r4,#0x0000', domain)
    delay = EG_POWERUP_ASM.index('    @ r1 = generic-timer ticks')
    tail = EG_POWERUP_ASM[delay:]
    if mode == 'stockprobe':
        tail = DWPROBE_ASM + tail
    return (EG_POWERUP_ASM[:start] +
            '        movs r1,#0xb2\n        bl checkpoint\n' +
            EG_POWERUP_ASM[domain:clocks] + (DOMAIN67_ASM if mode in ('domain67', 'clocks') else '') +
            (CLOCKS_ASM if mode == 'clocks' else '') +
            (CLKRST_ASM if mode in ('clkrst', 'clkmbox', 'usbdom', 'stockall', 'stockprobe', 'stocknopd') else '') +
            (MBOX_ASM if mode in ('clkmbox', 'usbdom', 'stockall', 'stockprobe', 'stocknopd') else '') +
            (DOM8_ASM if mode in ('usbdom', 'stockall', 'stockprobe', 'stocknopd') else '') +
            ('        movs r1,#0xe1\n        bl checkpoint\n        movw r0,#364\n        bl dwprobe\n' if mode == 'stockprobe' else '') +
            (STOCKALL_ASM if mode == 'stockall' else '') +
            (STOCKALL_ASM.split('        movw r4,#0x1000\n        movt r4,#0x0428\n        mov.w r0,#0x20000000')[0] + STOCKPROBE_TAIL if mode in ('stockprobe', 'stocknopd') else '') +
            ('        movs r1,#0xe2\n        bl checkpoint\n        movw r0,#400\n        bl dwprobe\n        ldr r0,=0xc1c20037\n        str.w r0,[r7,#436]\n        movs r1,#0xe3\n        bl checkpoint\n' if mode == 'stockprobe' else '') +
            (CLKSTOCK_ASM if mode == 'clkstock' else '') +
            '        pop {r4-r6,pc}\n\n' + tail)


FULL_DDR = (0x80000000, 1 << 32)


def staged_kernel_address(entry):
    # Preserve the offset within a 512 MiB decoder window across the switch.
    return WINDOW[0] + (entry & 0x1fffffff)


def upper_bank_dtb_edits(images, base=0xc0000000):
    """Generate checked byte edits for the alternate layout of the built Z50 DTB."""
    dtb_address, dtb = images['dtb']
    initrd_address, initrd = images['initramfs']
    if (dtb_address, initrd_address) != (0xa8000000, 0xa8100000):
        raise ValueError('unexpected DTB/initrd layout')
    def cells(*values):
        return struct.pack(f'>{len(values)}I', *values)
    shift = 0x20000000
    pairs = [(b'memory@80000000' + bytes(1), f'memory@{base:08x}'.encode() + bytes(1)),
             (cells(0x80000000, 0x80000000), cells(base, 2**32-base))]
    if base == 0xc0000000:
        for value in (initrd_address, initrd_address + len(initrd)):
            pairs.append((cells(value), cells(value + shift)))
    edits = []
    for before, after in pairs:
        if dtb.count(before) != 1:
            raise ValueError('ambiguous or missing Z50 DTB field')
        start = dtb.index(before)
        for i,(original,replacement) in enumerate(zip(before,after)):
            if original != replacement:
                edits.append((start+i, replacement))
    return edits


def full_ddr_asm(images, raw_digest=DIRECT_IMAGE_SHA256):
    """Finish from boot SRAM, including stack, report, disk I/O and payload verification."""
    dest, kernel = images['zImage']
    staged = staged_kernel_address(dest)
    regions = [(staged, dest, len(kernel)), (svc.MAILBOX, svc.MAILBOX, 0x800),
               (svc.SERVICE, svc.SERVICE, len(svc.build_service()))]
    regions.extend((address, address, len(data)) for address, data in
                   (images['dtb'], images['initramfs']))
    for src, dst, size in regions:
        assert WINDOW[0] <= src < src + size <= WINDOW[1]
    for i, (src, dst, size) in enumerate(regions):
        for other, _, n in regions[i+1:]:
            assert src + size <= other or other + n <= src
            # Candidate locations differ by 512 MiB. Copies must never clobber a later source.
            assert (src % 0x20000000) + size <= (other % 0x20000000) or (other % 0x20000000) + n <= (src % 0x20000000)
    descriptors = chr(10).join(f'.word {src}, {dst}, {size}, 0, 0' for src,dst,size in regions)
    writes = chr(10).join(f'ldr r0,={addr}; ldr r1,={val}; str r1,[r0]' for addr,val in fl.WINDOW_WRITES[:-2])
    (first, one), (second, also_one) = fl.WINDOW_WRITES[-2:]
    assert one == also_one == 1
    chunk_size = 65536
    kernel_chunks = ','.join(hex(zlib.crc32(kernel[i:i+chunk_size])) for i in range(0,len(kernel),chunk_size))
    upper_select = upper_layout = retry_upper = ''
    if dest == 0x80008000 and hashlib.sha256(kernel).hexdigest() == raw_digest:
        edits = upper_bank_dtb_edits(images)
        # Descriptor destination words: kernel, mailbox, service, DTB, initrd.
        upper_select = """
            adr.w r0,regions
            cmp r8,r0
            bne standard_copy
            ldr r1,=0xc0008000
            cmp r4,r1
            bne standard_copy
            @ Check independence before copying the verified upper Image down.
            ldr r2,[r5]
            ldr r3,[r4]
            mvn r0,r3
            str r0,[r5]
            dsb sy
            ldr r1,[r4]
            ldr r11,[r5]
            str r2,[r5]
            dsb sy
            cmp r1,r3
            bne check_upper
            cmp r11,r0
            beq standard_copy
        check_upper:
            ldr r4,=0xc0008000
            mov r0,r4
            mov r1,r9
            bl checksum
            cmp r0,r10
            bne upper_damaged
            str r4,[r8,#4]
            ldr r1,=0xc8000000
            str r1,[r8,#64]
            ldr r1,=0xc8100000
            str r1,[r8,#84]
            movw r1,#0x225
            bl checkpoint_soft
            b next_region
        standard_copy:
        """
        retry_upper = """
            adr.w r1,regions
            cmp r8,r1
            bne copy_failed
            ldr r1,[r7,#40]
            ldr r2,=0xc0008000
            cmp r1,r2
            bne copy_failed
            ldr r5,[r8,#4]
            ldr r1,=0x81008000
            cmp r5,r1
            beq check_upper
            @ Preserve the first mismatching byte even after later checkpoints.
            str r0,[r7,#436]
            movs r11,#0
            ldr r5,[r8,#4]
        compare_banks:
            ldrb r1,[r2,r11]
            ldrb r3,[r5,r11]
            cmp r1,r3
            bne byte_differs
            adds r11,#1
            cmp r11,r9
            blo compare_banks
        byte_differs:
            ldr r0,=0x31464944
            str r0,[r7,#416]
            str r11,[r7,#420]
            str r1,[r7,#424]
            str r3,[r7,#428]
            str r10,[r7,#432]
            @ Exclude the low 16 MiB (aligned ARM physical base). Check that
            @ A16 distinguishes two words throughout the remaining low bank.
            ldr r5,=0x81008000
        check_a16:
            add r12,r5,#0x10000
            ldr r0,[r5]
            ldr r1,[r12]
            str r5,[r5]
            str r12,[r12]
            dsb sy
            ldr r2,[r5]
            ldr r3,[r12]
            str r1,[r12]
            str r0,[r5]
            dsb sy
            cmp r2,r5
            bne check_upper
            cmp r3,r12
            bne check_upper
            add r5,#0x200000
            cmp r5,#0xc0000000
            blo check_a16
            ldr r4,=0xc0008000
            mov r0,r4
            mov r1,r9
            bl checksum
            cmp r0,r10
            bne upper_damaged
            ldr r5,=0x81008000
            str r5,[r8,#4]
            b standard_copy
        upper_damaged:
            str r0,[r7,#52]
        copy_failed:
        """
        writes_dtb = chr(10).join(f'movs r1,#{value}; strb r1,[r2,#{offset}]' for offset,value in edits)
        shifted_dtb = chr(10).join(f'movs r1,#{value}; strb r1,[r2,#{offset}]' for offset,value in upper_bank_dtb_edits(images,0x81000000))
        upper_layout = f"""
            adr.w r0,regions
            ldr r1,[r0,#4]
            ldr r2,=0xc0008000
            cmp r1,r2
            bne check_shifted_layout
            ldr r2,[r0,#64]
            {writes_dtb}
            b sync_layout
        check_shifted_layout:
            ldr r2,=0x81008000
            cmp r1,r2
            bne layout_done
            ldr r2,[r0,#64]
            {shifted_dtb}
        sync_layout:
            dsb sy
        layout_done:
        """
    header = 512 + 12
    asm = f"""
    report: .space 512
    captured: .space 12
    start:
        ldr sp,=0x04008e00
        adr.w r7,report
        movw r1,#0x220
        bl checkpoint_soft
        adr.w r8,regions
        movs r6,#{len(regions)}
    snapshot:
        ldr r0,[r8]
        ldr r2,[r0]
        str r2,[r8,#16]
        ldr r1,[r8,#8]
        bl checksum
        str r0,[r8,#12]
        add r8,#20
        subs r6,#1
        bne snapshot
        movw r1,#0x221
        bl checkpoint_soft
        {writes}
        ldr r0,={first}
        ldr r2,={second}
        movs r1,#1
        str r1,[r0]
        str r1,[r2]
        dsb sy
        isb sy
        movw r1,#0x222
        bl checkpoint_soft
        adr.w r5,original
        ldr r4,=0x80000100
        movs r6,#32
    save_tag:
        ldr r0,[r4]
        str r0,[r5],#4
        add.w r4,r4,#0x04000000
        subs r6,#1
        bne save_tag
        ldr r4,=0x80000100
        movs r6,#32
    tag:
        str r4,[r4]
        add.w r4,r4,#0x04000000
        subs r6,#1
        bne tag
        dsb sy
        ldr r4,=0x80000100
        movs r6,#32
        movs r3,#0
    compare:
        ldr r0,[r4]
        cmp r0,r4
        it ne
        movne r3,r4
        add.w r4,r4,#0x04000000
        subs r6,#1
        bne compare
        adr.w r5,original
        movs r6,#32
        ldr r4,=0x80000100
    restore:
        ldr r0,[r5],#4
        str r0,[r4]
        add.w r4,r4,#0x04000000
        subs r6,#1
        bne restore
        dsb sy
        cmp r3,#0
        bne bad_map
        movw r1,#0x223
        bl checkpoint_soft
        adr.w r8,regions
        movs r6,#{len(regions)}
    relocate:
        ldm r8,{{r4,r5,r9,r10}}
        @ Prefer the final address, which may already hold the staged bytes.
        adr.w r0,regions
        cmp r8,r0
        it eq
        ldreq r10,={zlib.crc32(kernel)}
        mov r4,r5
        movs r11,#4
    try_alias:
        str r4,[r7,#40]
        mov r0,r4
        mov r1,r9
        bl checksum
        str r0,[r7,#52]
        cmp r0,r10
        beq found
        add.w r4,r4,#0x20000000
        orr r4,#0x80000000
        subs r11,#1
        bne try_alias
        adr.w r0,regions
        cmp r8,r0
        bne missing_region
        @ A single window need not retain every chunk of the staged kernel.
        @ Match each chunk to a build-time CRC and verify the whole destination.
        adr.w r3,kernel_chunks
        mov r2,r9
    recover_chunk:
        push {{r2,r3}}
        movw r9,#0xffff
        adds r9,#1
        cmp r2,r9
        it lo
        movlo r9,r2
        ldr r10,[r3]
        mov r4,r5
        movs r11,#4
    find_chunk:
        str r4,[r7,#40]
        mov r0,r4
        mov r1,r9
        bl checksum
        str r0,[r7,#52]
        cmp r0,r10
        beq chunk_found
        add.w r4,r4,#0x20000000
        orr r4,#0x80000000
        subs r11,#1
        bne find_chunk
        str r5,[r7,#48]
        str r10,[r7,#44]
        movw r1,#0x231
        b error
    chunk_found:
        cmp r4,r5
        beq chunk_already_present
        mov r2,r9
    copy_chunk:
        cmp r2,#4
        blo chunk_tail
        ldr r0,[r4],#4
        str r0,[r5],#4
        subs r2,#4
        bne copy_chunk
        b chunk_done
    chunk_tail:
        ldrb r0,[r4],#1
        strb r0,[r5],#1
        subs r2,#1
        bne chunk_tail
        b chunk_done
    chunk_already_present:
        add r5,r9
    chunk_done:
        pop {{r2,r3}}
        adds r3,#4
        subs r2,r9
        bne recover_chunk
        ldr r9,[r8,#8]
        ldr r10,={zlib.crc32(kernel)}
        b verify_copy
    missing_region:
        movw r1,#0x22f
        b bad_image
    found:
        {upper_select}
        cmp r4,r5
        beq next_region
        lsrs r2,r9,#2
        beq tail
    copy_words:
        ldr r0,[r4],#4
        str r0,[r5],#4
        subs r2,#1
        bne copy_words
    tail:
        ands r2,r9,#3
        beq verify_copy
    copy_bytes:
        ldrb r0,[r4],#1
        strb r0,[r5],#1
        subs r2,#1
        bne copy_bytes
    verify_copy:
        dsb sy
        ldr r0,[r8,#4]
        mov r1,r9
        bl checksum
        str r0,[r7,#52]
        cmp r0,r10
        beq next_region
        {retry_upper}
        movw r1,#0x230
        b bad_image
    next_region:
        add r8,#20
        subs r6,#1
        bne relocate
        {upper_layout}
        adr.w r0,regions
        ldr r1,[r0,#4]
        str r1,[r7,#40]
        movw r1,#0x224
        bl checkpoint_soft
        movs r0,#0
        mcr p15,0,r0,c7,c5,0
        dsb sy
        isb sy
        mov.w r1,#-1
        adr.w r3,regions
        ldr r2,[r3,#64]
        ldr r3,[r3,#4]
        bx r3
    bad_map:
        str r3,[r7,#48]
        movw r1,#0x22e
        b error
    bad_image:
        str r10,[r7,#44]
        ldr r0,[r8,#4]
        str r0,[r7,#48]
    error:
        bl checkpoint_soft
    fail_code:
        wfi
        b fail_code
    checksum:
        mvn r2,#0
        adr.w r12,crc_nibbles
    crc_byte:
        ldrb r3,[r0],#1
        eors r2,r3
        and r3,r2,#15
        ldr r3,[r12,r3,lsl #2]
        eor r2,r3,r2,lsr #4
        and r3,r2,#15
        ldr r3,[r12,r3,lsl #2]
        eor r2,r3,r2,lsr #4
        subs r1,#1
        bne crc_byte
        mvns r0,r2
        bx lr
        .align 2
    crc_nibbles:
        .word 0,0x1db71064,0x3b6e20c8,0x26d930ac,0x76dc4190,0x6b6b51f4,0x4db26158,0x5005713c
        .word 0xedb88320,0xf00f9344,0xd6d6a3e8,0xcb61b38c,0x9b64c2b0,0x86d3d2d4,0xa00ae278,0xbdbdf21c
    regions:
        {descriptors}
    kernel_chunks: .word {kernel_chunks}
    original: .space 128
        .ltorg
    """ + fl.CHECKPOINT_SOFT + PIO_ASM[PIO_ASM.index('    pio_write:'):] + '\n.align 2\n.ltorg'
    blob = fl.assemble(asm, fl.POST)
    assert len(blob) % 4 == 0 and fl.POST + len(blob) <= fl.POST_LIMIT
    words = ','.join(hex(w[0]) for w in struct.iter_unpack('<I',blob))
    return f"""
    full_ddr:
        adr.w r0,ddr_blob
        ldr r1,={fl.POST}
        movw r2,#{len(blob)//4}
    copy_blob:
        ldr r3,[r0],#4
        str r3,[r1],#4
        subs r2,#1
        bne copy_blob
        ldr r0,=report
        ldr r1,={fl.POST}
        movs r2,#{header//4}
    copy_state:
        ldr r3,[r0],#4
        str r3,[r1],#4
        subs r2,#1
        bne copy_state
        dsb sy
        movs r0,#0
        mcr p15,0,r0,c7,c5,0
        dsb sy
        isb sy
        ldr r0,={fl.POST + header + 1}
        bx r0
        .ltorg
        .align 2
    ddr_blob: .word {words}
    """


def stage2_asm(images, timing=fl.LED_TIMING, powerup=False, full_ddr=False, raw_digest=DIRECT_IMAGE_SHA256):
    SVC = svc.build_service()
    SVC += bytes(-len(SVC) % 4)
    SVC_WORDS = '.word ' + ','.join(f'{w:#x}' for w in struct.unpack(f'<{len(SVC) // 4}I', SVC))
    rows = []
    for i, (name, path) in enumerate(FILES):
        addr, data = images[name]
        if full_ddr and name == 'zImage':
            addr = staged_kernel_address(addr)
        rows.append(f'.word path{i}, {addr:#x}, {len(data)}, {zlib.crc32(data):#x}, {STAGE_BASE[name]:#x}')
    paths = ''.join(fl.string(f'path{i}', p) for i, (_, p) in enumerate(FILES))
    dtb, zimage = images['dtb'][0], images['zImage'][0]
    hole = dtb + placeholder_offset(images['dtb'][1])
    return f'''
        bl locate_log
        cmp r0,#0
        bne fail_code
        movs r0,#5
        bl led_group
        adr.w r7, report
        mrc p15,0,r0,c1,c0,0
        str r0,[r7,#8]
        mrc p15,0,r0,c14,c0,0
        str r0,[r7,#12]
        mrs r0,cpsr
        str r0,[r7,#16]
        mrc p15,4,r0,c15,c0,0
        str r0,[r7,#20]
        movs r1,#0x20
        bl checkpoint


        @ the two ends of the window answer with distinct values (resume-r5 scanned 32 points)
        ldr r4,={WINDOW[0] + 0x100:#x}
        ldr r5,={WINDOW[1] - 0x100:#x}
        ldr r0,=0x5a5aa5a5
        eors r0,r4
        mvns r1,r0
        str r0,[r4]
        str r1,[r5]
        dsb sy
        ldr r2,[r4]
        ldr r3,[r5]
        cmp r2,r0
        it eq
        cmpeq r3,r1
        beq ddr_ok
        str r2,[r7,#48]
        str r3,[r7,#52]
        movs r1,#0xee
        bl checkpoint
        movs r0,#{ERR_DDR}
        b fail_code
    ddr_ok:
        movs r1,#0x21
        bl checkpoint

        adr.w r10, files
        movs r11,#{len(FILES)}
    next_file:
        mov r0,r10
        bl load_file
        cmp r0,#0
        bne load_failed
        add r10,#20
        subs r11,#1
        bne next_file
        bl klog_locate
        adr.w r1, klog_args
        str r0,[r1,#8]
        movs r1,#0x8c
        add r1,r0
        bl checkpoint
        {'bl eg_powerup' if powerup else ''}
        movs r1,#0x90
        bl checkpoint

        @ hand-over: the resume-r8..r12 light deinit, card stays powered for Linux
        cpsid if
        movs r0,#0
        mcr p15,0,r0,c8,c7,0
        dsb sy
        isb sy
        {call(0x6ec)}
        movs r0,#1
        {call(0x5bc)}
        cpsid if
        movs r1,#0x91
        bl checkpoint_soft
        {call(0x854)}
        movs r1,#0x92
        bl checkpoint_soft
        @ 0x6ec stopped and zeroed the system counter (CNTCR at [0x7f000004]); Linux needs it running
        {call(0x6b4)}
        bl service_install
        movw r2,#{LED_REG & 0xffff:#x}
        movt r2,#{LED_REG >> 16:#x}
        movw r3,#0x200
        movt r3,#0x200
        str r3,[r2]
        dsb sy
        mrc p15,0,r0,c1,c0,0
        bic r0,r0,#5
        bic r0,r0,#0x2000
        mcr p15,0,r0,c1,c0,0
        isb sy
        movs r0,#0
        mcr p15,0,r0,c7,c5,0
        mcr p15,0,r0,c7,c5,6
        dsb sy
        isb sy
        movs r0,#0
        mov.w r1,#-1
        {'b.w full_ddr' if full_ddr else ''}
        ldr r2,={dtb:#x}
        ldr r3,={zimage:#x}
        bx r3

    @ linux-r2: early boot-mark service for the kernel (z50_service.py); only with a usable KERNLOG.BIN
    service_install:
        push {{r4-r6,lr}}
        adr.w r1, klog_args
        ldr r0,[r1,#8]
        cmp r0,#0
        bne si_done
        adr.w r2, svc_blob
        ldr r3,={svc.SERVICE:#x}
        movw r4,#{len(SVC) // 4}
    si_copy:
        ldr r0,[r2],#4
        str r0,[r3],#4
        subs r4,#1
        bne si_copy
        ldr r3,={svc.MAILBOX:#x}
        movs r0,#0
        movw r4,#0x200
    si_zero:
        str r0,[r3],#4
        subs r4,#1
        bne si_zero
        ldr r3,={svc.MAILBOX:#x}
        ldr r0,[r1]
        str r0,[r3,#{svc.MB_ARG0}]
        ldr r2,[r1,#4]
        str r2,[r3,#{svc.MB_STEP}]
        movw r4,#{KLOG_SECTORS}
        str r4,[r3,#{svc.MB_COUNT}]
        subs r4,#1
        mla r0,r2,r4,r0
        str r0,[r3,#{svc.MB_ARG}]
        ldr r0,={svc.ASM_ENTRY:#x}
        str r0,[r3,#{svc.MB_ENTRY}]
        mrrc p15,0,r0,r2,c14
        lsrs r0,r0,#4
        orr r0,r0,#1
        str r0,[r3,#{svc.MB_BOOT}]
        add r5,r3,#0x200
        ldr r2,={svc.RECORD_MAGIC:#x}
        str r2,[r5]
        str r0,[r5,#12]
        add r6,r5,#480
        ldr r2,={KLOG_MAGIC:#x}
        str r2,[r6]
        movw r2,#{KLOG_SECTORS - 1}
        str r2,[r6,#4]
        str r0,[r6,#12]
        adr.w r2, klog_nonce
        add r6,r5,#496
        movs r4,#4
    si_nonce:
        ldr r0,[r2],#4
        str r0,[r6],#4
        subs r4,#1
        bne si_nonce
        ldr r2,={svc.MAGIC:#x}
        str r2,[r3]
        dsb sy
        ldr r0,={svc.SERVICE:#x}
        mcr p15,0,r0,c12,c0,0
        isb sy
        movs r0,#0x0f
        ldr r1,={images['zImage'][0]:#x}
        ldr r3,={svc.C_ENTRY:#x}
        blx r3
        movs r1,#0x93
        bl checkpoint_soft
    si_done:
        pop {{r4-r6,pc}}

    load_failed:
        mov r4,r0
        movs r1,#0xee
        bl checkpoint
        mov r0,r4
        b fail_code
''' + ('' if powerup in ('stockall', 'stockprobe', 'stocknopd') else eg_powerup_asm(powerup)) + f'''

    @ KERNLOG.BIN: read it all (128-byte requests into klog_buf) while klog_watch checks every sector;
    @ on success fill the DTB placeholder. r0 = 0 ok, 1 not usable. Report [40] first LBA, [44] sectors
    @ seen in order, [48] bad flag, [52] SD argument of sector 0.
    klog_locate:
        push {{r4-r6,lr}}
        movs r0,#0
        str r0,[r7,#40]
        str r0,[r7,#44]
        str r0,[r7,#48]
        str r0,[r7,#52]
        adr.w r0, klog_name
        movs r1,#0
        movs r2,#0x20
        {call(0xd2f5)}
        cmp r0,#0
        blt kl_fail
        mov r4,r0
        movw r5,#{KLOG_SECTORS * 4}
        sub sp,#8
    kl_read:
        mov r0,r4
        adr.w r1, klog_buf
        movs r2,#128
        mov r3,sp
        movw r12,#0xd38f
        blx r12
        cmp r0,#0
        bne kl_close
        ldr r0,[sp]
        cmp r0,#128
        bne kl_close
        subs r5,#1
        bne kl_read
    kl_close:
        add sp,#8
        mov r0,r4
        {call(0xd4e1)}
        adr.w r1, klog_state
        ldr r0,[r1]
        ldr r2,[r1,#4]
        ldr r3,[r1,#8]
        str r2,[r7,#40]
        str r0,[r7,#44]
        str r3,[r7,#48]
        cmp r5,#0
        bne kl_fail
        cmp r3,#0
        bne kl_fail
        movw r3,#{KLOG_SECTORS}
        cmp r0,r3
        bne kl_fail
        adr.w r3, captured
        ldr r6,[r3,#4]
        ldr r0,[r3,#8]
        cmp r6,r0
        ite eq
        moveq r6,#1
        movne.w r6,#0x200
        mul r0,r2,r6
        str r0,[r7,#52]
        adr.w r3, klog_args
        str r0,[r3]
        str r6,[r3,#4]
        ldr r1,={hole + 7:#x}
        movs r2,#8
        bl hexput
        mov r0,r6
        ldr r1,={hole + 16:#x}
        movs r2,#3
        bl hexput
        movw r0,#{KLOG_SECTORS}
        ldr r1,={hole + 20:#x}
        movs r2,#3
        bl hexput
        dsb sy
        movs r0,#0
        pop {{r4-r6,pc}}
    kl_fail:
        movs r0,#1
        pop {{r4-r6,pc}}

    @ r0 value, r1 destination, r2 hex digits (most significant first, lower case)
    hexput:
        add r1,r2
    hp_loop:
        and r3,r0,#15
        cmp r3,#10
        ite lo
        addlo r3,#48
        addhs r3,#87
        strb r3,[r1,#-1]!
        lsrs r0,r0,#4
        subs r2,#1
        bne hp_loop
        bx lr

    @ ROM sector-read callback: read_watch (BOOTLOG.BIN) first, then the KERNLOG.BIN sector check.
    @ r0 = volume (word 0 = partition LBA), r1 = sector in volume, r2 = count, r3 = buffer.
    klog_watch:
        push {{r4-r8,lr}}
        mov r4,r0
        mov r5,r1
        mov r6,r2
        mov r7,r3
        bl read_watch
        mov r8,r0
        cmp r0,#0
        bne kw_end
        cmp r6,#1
        bne kw_end
        ldr r0,[r4]
        add r5,r0
        ldr r0,[r7,#480]
        ldr r1,={KLOG_MAGIC:#x}
        cmp r0,r1
        bne kw_end
        add r0,r7,#496
        adr.w r1, klog_nonce
        movs r2,#4
    kw_cmp:
        ldr r3,[r0],#4
        ldr r6,[r1],#4
        cmp r3,r6
        bne kw_end
        subs r2,#1
        bne kw_cmp
        ldr r2,[r7,#484]
        adr.w r3, klog_state
        ldr r0,[r3]
        ldr r1,[r3,#4]
        add r1,r2
        cmp r2,r0
        beq kw_new
        adds r6,r2,#1
        cmp r6,r0
        bne kw_bad
        cmp r1,r5
        bne kw_bad
        b kw_end
    kw_new:
        cbnz r2, kw_check
        str r5,[r3,#4]
        b kw_next
    kw_check:
        cmp r1,r5
        bne kw_bad
    kw_next:
        adds r0,#1
        str r0,[r3]
        b kw_end
    kw_bad:
        movs r0,#1
        str r0,[r3,#8]
    kw_end:
        mov r0,r8
        pop {{r4-r8,pc}}

    @ r0 = file record (path, dst, size, crc, stage). Returns 0 or the LED error code.
    @ Report: [40] stage of this file, [44] bytes read, [48] CRC32 computed, [52] ROM result / detail.
    load_file:
        push {{r4-r11,lr}}
        mov r4,r0
        ldr r1,[r4,#16]
        str r1,[r7,#40]
        movs r0,#0
        str r0,[r7,#44]
        str r0,[r7,#48]
        str r0,[r7,#52]
        bl checkpoint
        ldr r0,[r4]
        movs r1,#0
        movs r2,#0x20
        {call(0xd2f5)}
        str r0,[r7,#52]
        cmp r0,#0
        blt lf_open_bad
        mov r8,r0
        ldr r5,[r4,#4]
        ldr r6,[r4,#8]
        sub sp,#8
    lf_read:
        mov r0,r8
        mov r1,r5
        movs r2,#128
        cmp r6,#128
        it lo
        movlo r2,r6
        mov r9,r2
        mov r3,sp
        movw r12,#0xd38f
        blx r12
        cmp r0,#0
        bne lf_read_bad
        ldr r0,[sp]
        cmp r0,r9
        bne lf_read_bad
        add r5,r0
        subs r6,r0
        lsls r0,r5,#16
        bne lf_no_toggle
        movw r2,#{LED_REG & 0xffff:#x}
        movt r2,#{LED_REG >> 16:#x}
        ubfx r3,r5,#16,#1
        lsls r3,r3,#9
        orr r3,r3,#0x2000000
        str r3,[r2]
    lf_no_toggle:
        cmp r6,#0
        bne lf_read
        @ the file must end here: one more byte reads as zero bytes
        mov r0,r8
        add r1,sp,#4
        movs r2,#1
        mov r3,sp
        movw r12,#0xd38f
        blx r12
        str r0,[r7,#52]
        ldr r1,[sp]
        cmp r0,#0
        it eq
        cmpeq r1,#0
        bne lf_long
        add sp,#8
        mov r0,r8
        {call(0xd4e1)}
        ldr r1,[r4,#8]
        str r1,[r7,#44]
        ldr r1,[r4,#16]
        adds r1,#1
        bl checkpoint
        ldr r0,[r4,#4]
        ldr r1,[r4,#8]
        bl crc32
        str r0,[r7,#48]
        ldr r1,[r4,#12]
        cmp r0,r1
        bne lf_crc_bad
        ldr r1,[r4,#16]
        adds r1,#2
        bl checkpoint
        movs r0,#0
        pop {{r4-r11,pc}}
    lf_open_bad:
        movs r0,#{ERR_OPEN}
        pop {{r4-r11,pc}}
    lf_read_bad:
        str r0,[r7,#52]
        ldr r1,[r4,#8]
        subs r1,r1,r6
        str r1,[r7,#44]
        add sp,#8
        mov r0,r8
        {call(0xd4e1)}
        movs r0,#{ERR_READ}
        pop {{r4-r11,pc}}
    lf_long:
        add sp,#8
        mov r0,r8
        {call(0xd4e1)}
        movs r0,#{ERR_LONG}
        pop {{r4-r11,pc}}
    lf_crc_bad:
        movs r0,#{ERR_CRC}
        pop {{r4-r11,pc}}

    @ r0 = data, r1 = bytes (> 0); returns the IEEE CRC32 (zlib.crc32)
    crc32:
        push {{r4-r6,lr}}
        mov r2,r0
        mov.w r0,#-1
        ldr r6,=0xedb88320
    crc_byte:
        ldrb r3,[r2],#1
        eors r0,r3
        movs r4,#8
    crc_bit:
        lsrs r0,r0,#1
        it cs
        eorcs r0,r6
        subs r4,#1
        bne crc_bit
        subs r1,#1
        bne crc_byte
        mvns r0,r0
        pop {{r4-r6,pc}}

    @ r1 = stage; [56] = generic counter (low word) at the write; failure -> LED code 7
    checkpoint:
        push {{r4,lr}}
        str r1,[r7,#4]
        mrrc p15,0,r0,r1,c14
        str r0,[r7,#56]
        mov r0,r7
        movs r2,#15
        movs r3,#0
    report_sum:
        ldr r1,[r0],#4
        add r3,r1
        subs r2,#1
        bne report_sum
        rsbs r3,r3,#0
        str r3,[r7,#60]
        mov r0,r7
        bl pio_write
        cmp r0,#0
        bne write_failed
        pop {{r4,pc}}
    write_failed:
        movs r0,#7
        b fail_code
''' + fl.CHECKPOINT_SOFT + fl.led_asm(timing) + PIO_ASM + f'''
        .align 2
        .ltorg
    files:
        {chr(10).join(rows)}
    report:
        .word 0x31474c53
        .space 492
    nonce:
        .word 0xc7461e9a,0x40d258b3,0xb9a17562,0x8ec034df
    captured:
        .word 0,0,0
    klog_state:
        .word 0,0,0
    klog_nonce:
        .word 0x5a3c9e21,0xb7d4f66,0xd2e81a93,0x6c45b0f7
    klog_args:
        .word 0,0,1
    klog_buf:
        .space 128
        .align 2
    svc_blob:
        {SVC_WORDS}
    callbacks:
        .word 0x9b14
        .word klog_watch+1
        .word 0x9b8c
''' + fl.string('bin_name', 'A:\\BOOTLOG.BIN') + fl.string('drive_name', 'A:') + fl.string('klog_name', KLOG_NAME) + paths + ('        .align 2\n' + eg_powerup_asm(powerup) if powerup in ('stockall', 'stockprobe', 'stocknopd') else '') + (full_ddr_asm(images, raw_digest) if full_ddr else '') + '''
        .align 2
        .word 0x534d5953, locate_log, led_pulses, fail_code, report, captured
'''


ADR_REACH = 0xf00


def build_stage2(images, timing=fl.LED_TIMING, powerup=False, full_ddr=False, direct_image=False, raw_digest=DIRECT_IMAGE_SHA256):
    file_table(images, FULL_DDR if full_ddr else WINDOW, direct_image, raw_digest)
    stage = fl.assemble(stage2_asm(images, timing, powerup, full_ddr, raw_digest), fl.STAGE2)
    stage += bytes(-len(stage) % 4)
    assert len(stage) < 0x8000, hex(len(stage))
    # keystone encodes an out-of-range adr.w without an error (linux-r36 first build): the stage start
    # takes `adr.w r7, report`, so the report must stay within ADR_REACH of the stage
    at = stage.find(struct.pack('<I', 0x534d5953))
    report = struct.unpack_from('<4I', stage, at + 4)[3]
    assert at > 0 and report - fl.STAGE2 < ADR_REACH, f'report at +{report - fl.STAGE2:#x}: out of adr.w reach'
    return stage


def build_bootstrap(stage, timing=fl.LED_TIMING):
    """The camera-proven bootstrap, reading LNXSTG.BIN instead of DIAGSTG.BIN."""
    original = fl.string

    def renamed(label, text):
        return original(label, STAGE_NAME if label == 'stage_name' else text)
    fl.string = renamed
    try:
        return fl.build_bootstrap(stage, timing, progress=True)
    finally:
        fl.string = original


def load_bundle(bundle):
    """Release bundle from release.py (profile sapp1)."""
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['target'] != 'nikon-z50' or manifest['profile'] not in ('sapp1', 'sapp2'):
        raise ValueError('expected a nikon-z50 sapp1/sapp2 release')
    regions = {name: (lo, hi) for name, lo, hi in manifest['regions_end_exclusive']}
    names = {'zImage': 'zImage', 'dtb': 'board.dtb', 'initramfs': 'initramfs.cpio.gz'}
    images = {}
    for key, filename in names.items():
        data = (bundle / filename).read_bytes()
        meta = manifest['files'][filename]
        if meta != {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}:
            raise ValueError(f'manifest mismatch for {filename}')
        lo, hi = regions[key]
        if hi - lo != len(data):
            raise ValueError(f'{filename}: region size differs from the file')
        images[key] = (lo, data)
    lo, hi = regions['kernel']
    if lo != (images['zImage'][0] & 0xf8000000) + 0x8000:
        raise ValueError('kernel region is not where AUTO_ZRELADDR decompresses')
    return images, manifest


def write_kit(bundle, out, powerup=False, kit=None, full_ddr=False, raw_digest=None):
    images, manifest = load_bundle(bundle)
    direct_image = manifest.get('card_kernel_format') == 'Image'
    if direct_image:
        address, end = next((lo, hi) for name, lo, hi in manifest['regions_end_exclusive'] if name == 'kernel')
        raw = direct_kernel_image(images['zImage'][1], raw_digest)
        if address + len(raw) > end:
            raise ValueError('raw Image exceeds kernel reservation')
        images['zImage'] = (address, raw)
    stage = build_stage2(images, powerup=powerup, full_ddr=full_ddr, direct_image=direct_image, raw_digest=raw_digest or DIRECT_IMAGE_SHA256)
    stub = build_bootstrap(stage)
    out.mkdir(parents=True, exist_ok=False)
    card = {'SAPP.BIN': stub, 'LNXSTG.BIN': stage, 'BOOTLOG.BIN': SEED, 'KERNLOG.BIN': kernlog_seed(),
            'ZIMAGE': images['zImage'][1], 'Z50.DTB': images['dtb'][1], 'INITRD.GZ': images['initramfs'][1]}
    for name, data in card.items():
        (out / name).write_bytes(data)
    (out / 'manifest.json').write_text(json.dumps({
        'kit': kit or ('linux-r26' if manifest['profile'] == 'sapp2' else 'linux-r3'), 'eg_powerup': powerup, 'hardware_validation': 'pending', 'release_manifest': manifest,
        'addresses': {k: f'{v[0]:#010x}' for k, v in images.items()},
        'card_root': {n: {'bytes': len(d), 'sha256': hashlib.sha256(d).hexdigest()} for n, d in card.items()}},
        indent=2) + '\n', encoding='utf-8')
    return card


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('bundle', type=Path)
    p.add_argument('output', type=Path)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--eg-powerup', action='store_true', help='legacy r27 full replay (failed on camera after A1)')
    modes.add_argument('--eg-domain-only', action='store_true', help='r28: PLL and domain only; preserve GPIO and clocks')
    modes.add_argument('--eg-domain67', action='store_true', help='r30: r28 domain + domain bits 6/7')
    modes.add_argument('--eg-clocks', action='store_true', help='r31: r30 + EG boot clock enables 0x04280078-88')
    modes.add_argument('--eg-clkrst', action='store_true', help='r32: r28 domain + boot-only clock/reset words 0x04281038-4C')
    modes.add_argument('--eg-clkstock', action='store_true', help='r33: r32 + remaining stock bits of 0x04281038-4C')
    modes.add_argument('--eg-clkmbox', action='store_true', help='r34: r32 + EG boot mailbox commands 0, 1, 3')
    modes.add_argument('--eg-usbdom', action='store_true', help='r35: r34 + power domain 8 (0x04281030) as FUN_1024d00c')
    modes.add_argument('--eg-stockall', action='store_true', help='r36: r35 + the rest of the stock USB-up clock words')
    modes.add_argument('--eg-stockprobe', action='store_true', help='r37: r36 without RAM_PD + DWC3 write probes')
    modes.add_argument('--eg-stocknopd', action='store_true', help='r39: r36 without RAM_PD, no loader probes')
    p.add_argument('--kit', help='kit name for manifest.json')
    a = p.parse_args()
    for name, data in write_kit(a.bundle, a.output, 'stocknopd' if a.eg_stocknopd else 'stockprobe' if a.eg_stockprobe else 'stockall' if a.eg_stockall else 'usbdom' if a.eg_usbdom else 'clkmbox' if a.eg_clkmbox else 'clkstock' if a.eg_clkstock else 'clkrst' if a.eg_clkrst else 'clocks' if a.eg_clocks else 'domain67' if a.eg_domain67 else 'domain' if a.eg_domain_only else a.eg_powerup, a.kit).items():
        print(f'{name:12} {len(data):9} {hashlib.sha256(data).hexdigest()}')
