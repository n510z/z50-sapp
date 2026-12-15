"""Z50 early boot-mark service: written into DDR by the SAPP loader (linux-r2), used by the kernel
from its very first instruction, before Linux has any way of its own to reach the card.

Layout (physical, inside the DDR window the loader keeps working):
  MAILBOX 0xA0001000  - magic, SD argument of the record sector, KERNLOG geometry, counters, stack
  RECORD  0xA0001200  - the 512-byte record sector, written as the LAST sector of KERNLOG.BIN
  SERVICE 0xA0002000  - exception vectors (VBAR), then the service code (ARM state)

The decompressor maps 0xA0000000-0xAFFFFFFF 1:1 and executable, the kernel head.S adds 1:1 sections
for the mailbox and the SD/gate/LED registers (z50-stage-led patch), so the same physical addresses
work from the decompressor up to paging_init. The kernel never uses 0xA0000000-0xA0003FFF before
paging_init (its page tables start at 0xA0004000).

Entries:
  0xA0002040 asm  - from the z50_card_mark macro: lr points at a .word with the mark id; the caller
                    saved r0 in TPIDRURW, its lr in TPIDRURO, CPSR in TPIDRPRW. Every register except
                    r0/lr is preserved; returns to lr + 4. The record's value is ACTLR (SMP bit 6).
  0xA0002044 C    - z50_svc(id, value): AAPCS, all registers preserved.
Exceptions taken while VBAR = 0xA0002000 (loader, decompressor, kernel until it enables the MMU with
high vectors) are recorded (type, lr, spsr, fault registers) and the LED then blinks fast forever.

Record sector: +0 'EARL', +4 last sequence, +8 last id, +12 boot id, +16 26 entries x 16 bytes
{id | seq << 16, CNTPCT low, value, SCTLR}, +432 exception block (10 words + 'EXCP'),
+476 SD write errors, +480 the KERNLOG trailer (magic, index = count - 1, 0, boot id, KERNLOG nonce)
so that the loader still accepts KERNLOG.BIN as one consecutive file on the next boot.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mv10' / 'apps' / 'fwpatch'))
import build_sapp_filelog as fl  # noqa: E402

MAILBOX = 0xA0001000
RECORD = MAILBOX + 0x200
SERVICE = 0xA0002000
ASM_ENTRY = SERVICE + 0x40
C_ENTRY = SERVICE + 0x44
MAGIC = 0x5A00005A               # chosen so ARM immediates can test it without a spare register
RECORD_MAGIC = 0x4C524145        # 'EARL'
EXC_MAGIC = 0x50435845           # 'EXCP'
NONCE = (0x5a3c9e21, 0x0b7d4f66, 0xd2e81a93, 0x6c45b0f7)   # the KERNLOG nonce
KLOG_MAGIC = 0x474f4c4b
ENTRIES = 26
EXC_OFF = 432
ERR_OFF = 476
LED_REG = 0x04282020

# mailbox words
MB_MAGIC, MB_ARG, MB_ARG0, MB_STEP, MB_COUNT, MB_ENTRY, MB_SEQ, MB_SP, MB_BOOT, MB_ERR, MB_EXC = (
    0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C, 0x20, 0x24, 0x28)


def service_asm():
    return f'''
    vectors:
        ldr pc, vec0
        ldr pc, vec1
        ldr pc, vec2
        ldr pc, vec3
        ldr pc, vec4
        ldr pc, vec5
        ldr pc, vec6
        ldr pc, vec7
    vec0: .word ex0
    vec1: .word ex1
    vec2: .word ex2
    vec3: .word ex3
    vec4: .word ex4
    vec5: .word ex5
    vec6: .word ex6
    vec7: .word ex7
        b do_asm
        b do_c

    do_asm:
        ldr r0, ={MAILBOX:#x}
        str sp, [r0, #{MB_SP}]
        add sp, r0, #0x800
        push {{r1-r12, lr}}
        ldr r0, [lr]
        mrc p15, 0, r1, c1, c0, 1
        mrc p15, 0, r2, c1, c0, 0
        bl record
        pop {{r1-r12, lr}}
        ldr r0, ={MAILBOX:#x}
        ldr sp, [r0, #{MB_SP}]
        add lr, lr, #4
        bx lr

    do_c:
        push {{r0-r12, lr}}
        mrc p15, 0, r2, c1, c0, 0
        bl record
        pop {{r0-r12, lr}}
        bx lr

    @ r0 id, r1 value, r2 second value
    record:
        push {{r4-r11, lr}}
        ldr r4, ={MAILBOX:#x}
        ldr r5, [r4, #{MB_SEQ}]
        add r5, r5, #1
        str r5, [r4, #{MB_SEQ}]
        add r6, r4, #0x200
        str r5, [r6, #4]
        str r0, [r6, #8]
        sub r7, r5, #1
    rec_mod:
        cmp r7, #{ENTRIES}
        blo rec_slot
        sub r7, r7, #{ENTRIES}
        b rec_mod
    rec_slot:
        add r8, r6, #16
        add r8, r8, r7, lsl #4
        uxth r9, r0
        orr r9, r9, r5, lsl #16
        mrrc p15, 0, r10, r11, c14
        str r9, [r8]
        str r10, [r8, #4]
        str r1, [r8, #8]
        str r2, [r8, #12]
        ldr r0, [r4, #{MB_ERR}]
        str r0, [r6, #{ERR_OFF}]
        mov r0, r6
        bl pio_write
        @ clean+invalidate the mailbox, record and stack lines: the decompressor cleans only the
        @ inflated image before turning its caches off (camera run 2 lost mark 0x13 that way)
        ldr r0, ={MAILBOX:#x}
        add r1, r0, #0x800
    rec_clean:
        mcr p15, 0, r0, c7, c14, 1
        add r0, r0, #32
        cmp r0, r1
        blo rec_clean
        dsb sy
        pop {{r4-r11, pc}}

    @ r0 = 512-byte buffer, written by PIO CMD24 to the SD argument in the mailbox, host gate held at 7
    pio_write:
        push {{r4-r11, lr}}
        mov r4, r0
        ldr r6, ={MAILBOX:#x}
        ldr r6, [r6, #{MB_ARG}]
        mov r7, #0x28000000
        ldr r11, [r7]
        mov r0, #7
        str r0, [r7]
        dsb sy
        bl sd_open
        cmp r0, #0
        bne pw_fail
        ldr r0, =0x00010200
        str r0, [r5, #4]
        str r6, [r5, #8]
        ldr r0, =0x183a0000
        str r0, [r5, #12]
        mov r0, #1
        bl poll_status
        cmp r0, #0
        bne pw_fail
        ldr r0, [r5, #0x10]
        ldr r1, =0xfdffe008
        tst r0, r1
        bne pw_fail
        mov r0, #0x10
        bl poll_status
        cmp r0, #0
        bne pw_fail
        mov r0, #0x10
        str r0, [r5, #0x30]
        mov r1, #128
    pw_fifo:
        ldr r0, [r4], #4
        str r0, [r5, #0x20]
        subs r1, r1, #1
        bne pw_fifo
        dsb sy
        mov r0, #2
        bl poll_status
        cmp r0, #0
        bne pw_fail
        bl wait_idle
        cmp r0, #0
        bne pw_fail
        bl sd_close
        str r11, [r7]
        dsb sy
        mov r0, #0
        pop {{r4-r11, pc}}
    pw_fail:
        bl sd_reset
        bl sd_close
        str r11, [r7]
        dsb sy
        ldr r1, ={MAILBOX:#x}
        ldr r0, [r1, #{MB_ERR}]
        add r0, r0, #1
        str r0, [r1, #{MB_ERR}]
        mov r0, #1
        pop {{r4-r11, pc}}

    @ r5 = host; r8/r9 saved signal/status enables; r10 = CPSR (IRQs masked meanwhile)
    sd_open:
        mrs r10, cpsr
        cpsid i
        ldr r5, =0x2a100000
        ldr r8, [r5, #0x38]
        ldr r9, [r5, #0x34]
        mov r0, #0
        str r0, [r5, #0x38]
        mvn r0, #0
        str r0, [r5, #0x34]
        str r0, [r5, #0x30]
    wait_idle:
        mov r1, #0x200000
    idle_loop:
        ldr r0, [r5, #0x24]
        ands r0, r0, #3
        bxeq lr
        subs r1, r1, #1
        bne idle_loop
        mov r0, #1
        bx lr
    sd_close:
        mvn r0, #0
        str r0, [r5, #0x30]
        str r9, [r5, #0x34]
        str r8, [r5, #0x38]
        dsb sy
        msr cpsr_c, r10
        bx lr
    sd_reset:
        ldr r0, [r5, #0x2c]
        orr r0, r0, #0x06000000
        str r0, [r5, #0x2c]
        mov r1, #0x200000
    reset_wait:
        ldr r0, [r5, #0x2c]
        tst r0, #0x06000000
        beq reset_done
        subs r1, r1, #1
        bne reset_wait
    reset_done:
        mvn r0, #0
        str r0, [r5, #0x30]
        bx lr
    poll_status:
        mov r1, #0x200000
        ldr r3, =0xffff8000
    poll_loop:
        ldr r2, [r5, #0x30]
        tst r2, r3
        bne poll_fail
        tst r2, r0
        bne poll_ok
        subs r1, r1, #1
        bne poll_loop
    poll_fail:
        mov r0, #1
        bx lr
    poll_ok:
        mov r0, #0
        bx lr

    ex0: mov r0, #0
        b ex_common
    ex1: mov r0, #1
        b ex_common
    ex2: mov r0, #2
        b ex_common
    ex3: mov r0, #3
        b ex_common
    ex4: mov r0, #4
        b ex_common
    ex5: mov r0, #5
        b ex_common
    ex6: mov r0, #6
        b ex_common
    ex7: mov r0, #7
    ex_common:
        ldr r1, ={MAILBOX:#x}
        add sp, r1, #0x800
        ldr r2, [r1, #{MB_EXC}]
        add r3, r2, #1
        str r3, [r1, #{MB_EXC}]
        cmp r2, #0
        bne ex_blink
        mov r4, r0
        mov r5, lr
        mrs r6, spsr
        mrs r8, cpsr
        mrc p15, 0, r9, c5, c0, 0
        mrc p15, 0, r10, c6, c0, 0
        add r7, r1, #0x200
        add r7, r7, #{EXC_OFF}
        stmia r7!, {{r4, r5, r6, r8, r9, r10}}
        mrc p15, 0, r9, c5, c0, 1
        mrc p15, 0, r10, c6, c0, 2
        mrc p15, 0, r11, c1, c0, 0
        mrc p15, 0, r12, c12, c0, 0
        stmia r7!, {{r9, r10, r11, r12}}
        ldr r9, ={EXC_MAGIC:#x}
        str r9, [r7]
        add r0, r4, #0xe0
        mov r1, r5
        mov r2, r6
        bl record
    ex_blink:
        ldr r2, ={LED_REG:#x}
        ldr r3, =0x02000200
        mov r4, #0x02000000
    ex_loop:
        str r3, [r2]
        mov r0, #0x80000
    ex_d1:
        subs r0, r0, #1
        bne ex_d1
        str r4, [r2]
        mov r0, #0x80000
    ex_d2:
        subs r0, r0, #1
        bne ex_d2
        b ex_loop
        .ltorg
'''


def build_service():
    code = fl.assemble(service_asm(), SERVICE, thumb=False)
    assert struct.unpack_from('<I', code, 0x40)[0] >> 24 == 0xEA, 'asm entry must be a branch at +0x40'
    assert struct.unpack_from('<I', code, 0x44)[0] >> 24 == 0xEA, 'C entry must be a branch at +0x44'
    assert len(code) < 0x1000, hex(len(code))
    return code


def record_template(boot_id, count=512):
    rec = bytearray(512)
    struct.pack_into('<4I', rec, 0, RECORD_MAGIC, 0, 0, boot_id)
    struct.pack_into('<4I', rec, 480, KLOG_MAGIC, count - 1, 0, boot_id)
    struct.pack_into('<4I', rec, 496, *NONCE)
    return bytes(rec)


MARKS = {
    0x0F: 'загрузчик: служба установлена, прыжок в ZIMAGE',
    0x11: 'распаковщик: первая инструкция (MMU выключен)',
    0x12: 'распаковщик: кэш включён, начинается распаковка',
    0x13: 'распаковщик: ядро распаковано',
    0x14: 'распаковщик: прыжок в распакованное ядро',
    0x21: 'ядро head.S: stext, режим SVC',
    0x22: 'ядро head.S: тип процессора найден',
    0x23: 'ядро head.S: таблицы страниц построены, включается MMU',
    0x24: 'ядро head.S: MMU включён (__mmap_switched)',
    0x31: 'ядро C: start_kernel',
    0x32: 'ядро C: setup_arch начат, журнал ядра на карту включается',
    0x33: 'ядро C: setup_processor пройден',
    0x34: 'ядро C: DTB разобран (setup_machine_fdt)',
    0x35: 'ядро C: fixmap/early_ioremap готовы, дальше разбор командной строки',
}
EXCEPTIONS = {0: 'reset', 1: 'undefined instruction', 2: 'SVC', 3: 'prefetch abort', 4: 'data abort',
              5: 'hyp/unused', 6: 'IRQ', 7: 'FIQ'}


def decode_record(sector):
    """-> (lines in Russian, entries) or (None, []) when the sector is not a record of this kind."""
    if len(sector) != 512 or struct.unpack_from('<I', sector, 0)[0] != RECORD_MAGIC \
            or struct.unpack_from('<4I', sector, 496) != NONCE:
        return None, []
    _, last_seq, last_id, boot = struct.unpack_from('<4I', sector, 0)
    entries = []
    for i in range(ENTRIES):
        w0, cnt, val, sctlr = struct.unpack_from('<4I', sector, 16 + i * 16)
        if w0:
            entries.append((w0 >> 16, w0 & 0xffff, cnt, val, sctlr))
    entries.sort()
    lines = [f'Ранние метки ядра (служба загрузчика): записей {last_seq}, последняя 0x{last_id:02x}, '
             f'ошибок записи на карту {struct.unpack_from("<I", sector, ERR_OFF)[0]}']
    prev = None
    for seq, mid, cnt, val, sctlr in entries:
        dt = '' if prev is None else f' +{((cnt - prev) & 0xffffffff) / 48000:.1f} мс'
        prev = cnt
        name = MARKS.get(mid) or (f'ИСКЛЮЧЕНИЕ: {EXCEPTIONS.get(mid - 0xe0, "?")}' if mid >= 0xe0 else 'метка')
        lines.append(f'  #{seq:<3} 0x{mid:02x} {name}; значение 0x{val:08x}, SCTLR 0x{sctlr:08x}{dt}')
    exc = struct.unpack_from('<11I', sector, EXC_OFF)
    if exc[10] == EXC_MAGIC:
        t, lr, spsr, cpsr, dfsr, dfar, ifsr, ifar, sctlr, vbar = exc[:10]
        lines.append(f'  ИСКЛЮЧЕНИЕ {EXCEPTIONS.get(t, t)}: lr=0x{lr:08x} spsr=0x{spsr:08x} cpsr=0x{cpsr:08x} '
                     f'DFSR=0x{dfsr:08x} DFAR=0x{dfar:08x} IFSR=0x{ifsr:08x} IFAR=0x{ifar:08x} '
                     f'SCTLR=0x{sctlr:08x} VBAR=0x{vbar:08x}')
    return lines, entries


if __name__ == '__main__':
    code = build_service()
    print(len(code), 'bytes')
