"""Read the Z50 Linux boot journals from the card root and print a report (Python standard library only).

python read_z50_card.py E:\\        -> prints the report, writes E:\\Z50REPORT.TXT and E:\\KERNLOG.TXT

BOOTLOG.BIN - one 512-byte sector written by the SAPP loader (linux-r1) at every step.
KERNLOG.BIN - 512 sectors written by the Linux kernel itself (z50-stages.c, card console): sector 0
              status header, sectors 1..510 a ring of console text (480 bytes each), trailer at +480;
              linux-r2: the last sector is the early-mark record of the loader's boot-mark service
              (z50_service.py): decompressor, head.S and early C marks, exceptions.
"""
import struct
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import klog_v2  # noqa: E402
import z50_service  # noqa: E402

LOADER = {
    0: 'Журнал загрузчика не тронут: SAPP не дошёл до записи (или запуск не через Playback+Menu+OK).',
    0x20: 'Загрузчик Linux работает, журнал на карте пишется. Дальше: проверка окна DDR.',
    0x21: 'Окно DDR 0xA0000000-0xDFFFFFFF отвечает. Дальше: чтение ZIMAGE.',
    0x80: 'Открывается ZIMAGE.', 0x81: 'ZIMAGE прочитан целиком, считается CRC32.',
    0x82: 'ZIMAGE: CRC32 совпал. Дальше Z50.DTB.',
    0x84: 'Открывается Z50.DTB.', 0x85: 'Z50.DTB прочитан, считается CRC32.',
    0x86: 'Z50.DTB: CRC32 совпал. Дальше INITRD.GZ.',
    0x88: 'Открывается INITRD.GZ.', 0x89: 'INITRD.GZ прочитан, считается CRC32.',
    0x8a: 'INITRD.GZ: CRC32 совпал. Дальше поиск KERNLOG.BIN.',
    0x8c: 'KERNLOG.BIN найден и непрерывен: ядру передан адрес для журнала.',
    0x8d: 'KERNLOG.BIN не годится (нет файла / не непрерывен): Linux пойдёт без журнала на карте.',
    0x90: 'Все файлы в памяти. Дальше: остановка служб загрузчика.',
    0x91: 'Таймер и GIC загрузчика остановлены.',
    0x92: 'Последняя запись перед прыжком в ядро Linux (r0=0, r1=~0, r2=DTB). Дальше — журнал ядра.',
    0xb2: 'r28: GPIO/set-алиасы пропущены; далее проверка домена 0x04281028.',
    0xa1: 'r27/r28: PLL выставлен как в EG.', 0xa2: 'r27: set-регистры 0x04281138-14C записаны.',
    0xa3: 'r27: домен 0x04281028 включён (питание, ожидание, изоляция).', 0xa4: 'r27/r31: клоки 0x04280078-88 включены.',
    0xa5: 'r27/r34: мейлбокс 0x04287000, команды 0/1/3 отправлены.',
    0xb4: 'r30: дальше включение домена 0x04281028 биты 6/7.',
    0xa6: 'r30: домен 0x04281028 биты 6/7 включён (питание, 1 мс, изоляция).',
    0xb5: 'r31: дальше запись клоков EG 0x04280078-88.',
    0xb6: 'r32: дальше включение клоков/сбросов IP 0x04281038-4C.',
    0xc1: 'r32: 0x0428103C записан.', 0xc2: 'r32: 0x04281040 записан.',
    0xc3: 'r32: 0x04281044 записан.', 0xc4: 'r32: 0x0428104C записан.',
    0xa7: 'r32: клоки/сбросы IP включены, пауза 20 мс прошла.',
    0xc5: 'r33: 0x04281038 записан.', 0xc6: 'r33: 0x0428103C (остаток) записан.',
    0xc7: 'r33: 0x04281040 (остаток) записан.', 0xc8: 'r33: 0x04281044 (остаток) записан.',
    0xc9: 'r33: 0x04281048 записан.', 0xca: 'r33: 0x0428104C (остаток) записан.',
    0xa8: 'r33: клоки/сбросы IP как в стоке, пауза 20 мс прошла.',
    0xb7: 'r34: дальше команды 0/1/3 в мейлбокс 0x04287000.',
    0xb8: 'r35: дальше включение домена 8 (0x04281030).',
    0xa9: 'r35: домен 8 включён как FUN_1024D00C.',
    0xb9: 'r36: дальше стоковые клоки (CLKSTOP).', 0xd1: 'r36: CLKSTOP записан.',
    0xd2: 'r36: 0x04280024/34 записаны.', 0xd3: 'r36: 0x04281020 = 0x90000 записан.',
    0xd4: 'r36: 0x04281034 бит 29 записан.', 0xd5: 'r36: 0x04281038 (сток).', 0xd6: 'r36: 0x0428103C (сток).',
    0xd7: 'r36: 0x04281040 (сток).', 0xd8: 'r36: 0x04281044 (сток).', 0xd9: 'r36: 0x04281048 (сток).',
    0xda: 'r36: 0x0428104C (сток), дальше RAM_PD.', 0xdb: 'r36: RAM_PD как в стоке, всё записано.',
    0xe1: 'r37: проба записи DWC3 P1 (после r35).', 0xe2: 'r37: проба записи DWC3 P2 (после стоковых слов).',
    0xe3: 'r37: пробы записаны.',
    0x93: 'Служба ранних меток для ядра установлена и проверена записью на карту; прыжок в ядро Linux.',
    0xee: 'ОШИБКА загрузчика: см. поля ниже. Linux не запускался.',
}
ERRORS = {9: 'файл не открылся (нет на карте?)', 10: 'ошибка чтения или файл короче ожидаемого',
          11: 'файл длиннее ожидаемого (не тот файл)', 12: 'CRC32 не совпал (файл повреждён или не той сборки)',
          13: 'окно DDR не отвечает'}
FILE_OF = {0x80: 'ZIMAGE', 0x84: 'Z50.DTB', 0x88: 'INITRD.GZ'}
NONCE = struct.pack('<4I', 0xc7461e9a, 0x40d258b3, 0xb9a17562, 0x8ec034df)
KNONCE = struct.pack('<4I', 0x5a3c9e21, 0x0b7d4f66, 0xd2e81a93, 0x6c45b0f7)
KERNEL_MARKS = {3: 'ядро разобрало командную строку (setup_arch, ранний этап)', 4: 'setup_arch завершён (память, страницы)',
                5: 'init_IRQ вернулся (GIC)', 6: 'time_init вернулся (таймер)', 7: 'ядро запускает /init'}


def loader_report(data):
    out = []
    if len(data) != 512 or data[-16:] != NONCE:
        return ['BOOTLOG.BIN: не тот файл или повреждён.']
    w = struct.unpack('<16I', data[:64])
    if w[1] and sum(w) & 0xffffffff:
        out.append('BOOTLOG.BIN: контрольная сумма не сошлась (запись оборвалась) — данные ниже под вопросом.')
    stage = w[1]
    out.append(f'Загрузчик: последняя отметка 0x{stage:02x} — {LOADER.get(stage, "неизвестная отметка")}')
    out.append(f'  SCTLR=0x{w[2]:08x} CNTFRQ={w[3]} Гц CPSR=0x{w[4]:08x} CBAR=0x{w[5]:08x} счётчик=0x{w[14]:08x}')
    x = struct.unpack_from('<8I', data, 64)
    if any(x):
        lim = ' (ЛИМИТ 1 с)' if x[2] >> 31 else ''
        if x[6] == 0x67000000:
            out.append(f'  r28 домен 2/3: 0x04281028 0x{x[0]:08x} -> 0x{x[1]:08x}, ожидание {x[2] & 0x7fffffff:#x} тиков{lim}, '
                       f'0x04281030 0x{x[3]:08x}; 0x0426A000 = {x[7]:#x}')
            out.append(f'  r30 домен 6/7: 0x04281028 0x{x[5]:08x} -> 0x{x[4]:08x} (сток 0x31004110)')
        else:
            out.append(f'  r27 включение EG: 0x04281028 0x{x[0]:08x} -> 0x{x[1]:08x}, ожидание {x[2] & 0x7fffffff:#x} тиков{lim}, '
                       f'0x04281030 0x{x[3]:08x}; клоки 0x04280084 = 0x{x[4]:08x}; 0x04281044 = 0x{x[5]:08x}; '
                       f'мейлбокс ответил на команды (биты 0,1,3) {x[6]:#x}; 0x0426A000 = {x[7]:#x}')
    c = struct.unpack_from('<11I', data, 96)
    if c[5] == 0xc10c0001:
        out.append('  r31 клоки 0x04280078-88: ' + ', '.join(f'+0x{0x78 + 4 * i:02x} 0x{c[6 + i]:08x} -> 0x{c[i]:08x}' for i in range(5)))
    k = struct.unpack_from('<13I', data, 140)
    if k[0] in (0xc1c20032, 0xc1c20033) or 0xc1 <= stage <= 0xca or stage == 0xb6:
        out.append('  r32 промежуточные клоки/сбросы (до последующих шагов): ' + ', '.join(f'0x{0x04281038 + 4 * i:08x} 0x{k[1 + i]:08x} -> 0x{k[7 + i]:08x}' for i in range(6)))
    m = struct.unpack_from('<18I', data, 192)
    if m[0] == 0xc1c20034:
        out.append('  r34 мейлбокс 0x04287000: ответ на команды (бит n = команда n) ' + hex(m[9]) +
                   '; +0..+1C до: ' + ' '.join('%x' % v for v in m[1:9]) + '; после: ' + ' '.join('%x' % v for v in m[10:18]) +
                   ' (сток 3110 0 1 3c 0 3c 3c 0)')
    d8 = struct.unpack_from('<5I', data, 264)
    if d8[0] == 0xc1c20035:
        out.append(f'  r35 домен 8: 0x04281030 0x{d8[1]:08x} -> 0x{d8[2]:08x} (сток 0x09032c00); '
                   f'0x0426A000 0x{d8[3]:x} -> 0x{d8[4]:x} (сток 0x1f)')
    sa = struct.unpack_from('<19I', data, 284)
    if sa[0] == 0xc1c20036:
        names = ('80078', '8007C', '80080', '80084', '80088', '80024', '80034', '81020', '81034', '81038', '8103C',
                 '81040', '81044', '81048', '8104C', '81058', '8105C', '6A000')
        out.append('  r36 сток (после): ' + ' '.join(f'042{n}={v:x}' for n, v in zip(names, sa[1:])))
    pr = struct.unpack_from('<19I', data, 364)
    if pr[18] == 0xc1c20037 or stage in (0xe1, 0xe2, 0xe3):
        for name, w in (('P1 после r35', pr[0:9]), ('P2 после стоковых слов', pr[9:18])):
            out.append(f'  r37 {name}: GEVNTADR было {w[0]:x}, A0001000 -> {w[1]:x}, C95C8C00 -> {w[2]:x}, 1000 -> {w[3]:x}; '
                       f'GEVNTSIZ {w[4]:x} -> 400 -> {w[5]:x}; DEPCMDPAR1 C95C7420 -> {w[6]:x}; GDBGBMU {w[7]:x}; GCTL {w[8]:x}')
    if stage == 0xee or 0x80 <= stage <= 0x8a:
        f = FILE_OF.get(w[10] & ~3, '?')
        out.append(f'  файл {f}: прочитано {w[11]} байт, CRC32 0x{w[12]:08x}, код ROM/деталь 0x{w[13]:08x}')
    if stage in (0x8c, 0x8d):
        out.append(f'  KERNLOG.BIN: первый сектор {w[10]}, секторов по порядку {w[11]}, сбой порядка {w[12]}, '
                   f'аргумент SD 0x{w[13]:08x}')
    return out


def early_report(data):
    if len(data) < 1024:
        return []
    lines, _ = z50_service.decode_record(data[-512:])
    return lines or ['Ранних меток ядра нет (сектор службы не тронут: загрузчик r1 или служба не ставилась).']


def kernel_report(data):
    if len(data) < 1024:
        return ['KERNLOG.BIN: нет файла.'], ''
    sectors = [data[i:i + 512] for i in range(0, len(data), 512)]
    head, fields, text, boot = klog_v2.decode(sectors)
    if head is None:
        return ['Ядро Linux в журнал на карте не писало (заготовка не тронута). '
                'Смотрите отметку загрузчика: если она 0x92 — ядро получило управление, но остановилось '
                'до разбора командной строки (декомпрессор или самый вход в ядро; тут поможет только диод: '
                'пульсы 1 и 2). Если отметка 0x8d — загрузчик не передал ядру журнал.'], ''
    stage = int(fields.get('stage', '0'), 0)
    what = 'PANIC (см. конец журнала)' if stage & 0x100 else KERNEL_MARKS.get(stage, f'отметка {stage}')
    out = [f'Ядро Linux: последняя отметка этапа — {what}; в журнале {len(text)} символов, '
           f'ошибок записи на карту {fields.get("errors")}, оборотов кольца {fields.get("wraps")}.']
    for line in text.splitlines():
        if 'stage=' in line or 'Kernel panic' in line or 'z50-init' in line:
            out.append('  ' + line.strip())
    # A registered gadget/ttyGS0 does not establish host enumeration.
    usb_states = re.findall(r'GEVNTCOUNT (0x[0-9a-f]+|0) ADR (0x[0-9a-f]+|0):(0x[0-9a-f]+|0)', text)
    if usb_states and all(int(lo, 0) == 0 and int(hi, 0) == 0 for _, hi, lo in usb_states):
        out.append('USB: во всех сохранённых снимках GEVNTADR=0. Буфер событий не настроен; '
                   'наличие ttyGS0 не подтверждает соединение с ПК. Причина нулевого адреса ещё не установлена.')
    for line in text.splitlines():
        if 'r40 addrtest' in line or 'r25 sysctl 042810' in line:
            out.append('  ' + line.strip())
    if 'tgprobe: next:' in text and 'tgprobe: 0x04294000 ' not in text:
        out.append('TG: есть начало чтения 0x04294000 без результата. Возможное зависание на MMIO; '
                   'по одному обрыву журнала это не доказано. В r40 тест удалён.')
    tail = [l for l in text.splitlines() if l.strip()][-5:]
    out.append('Последние строки журнала (здесь ядро было последним, когда писало):')
    out += ['  ' + l for l in tail]
    return out, text


def main(root):
    root = Path(root)
    report = ['Отчёт о запуске Linux на Z50', '']
    boot = root / 'BOOTLOG.BIN'
    report += loader_report(boot.read_bytes()) if boot.exists() else ['BOOTLOG.BIN: нет файла.']
    report.append('')
    klog = root / 'KERNLOG.BIN'
    kdata = klog.read_bytes() if klog.exists() else b''
    report += early_report(kdata)
    report.append('')
    lines, text = kernel_report(kdata)
    report += lines
    if text:
        (root / 'KERNLOG.TXT').write_text(text, encoding='utf-8')
        report.append(f'Полный журнал ядра: {root / "KERNLOG.TXT"}')
    body = '\n'.join(report) + '\n'
    (root / 'Z50REPORT.TXT').write_text(body, encoding='utf-8')
    sys.stdout.buffer.write(body.encode('utf-8'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
