# z50-sapp — SAPP BRICK RESCUE для Nikon Z50

[English version](README.md)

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

[Опыты по теме / Related tests (reports in Russian)](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/2026-12-04-linux-plan/README.ru.md) · [Все 12 серий / All 12 series](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/isledovania/README.ru.md)

<!-- /quick-start -->

> **[Поддержать проект](https://donatr.ee/zondst/)** · Разработка заняла почти два месяца. Ваша поддержка поможет продолжить исследования Nikon Z50, тестировать новые функции на камере и выпускать обновления.

Документация и инструменты по **спасению окирпиченной камеры Nikon Z50** через служебный
карточный путь бутлоадера `SAPP*.BIN` (загрузка неподписанной сервисной прошивки с карты памяти)
и через восстановление по USB из Linux.

Для запуска Linux на исправной камере откройте [инструкцию по загрузке с карты](https://github.com/n510z/z50-linux/blob/main/GUIDE.ru.md) и [видео с 00:22](https://youtu.be/uACvmyoeXV8?t=22).

> Камера: Nikon Z50 (EXPEED 6 = Socionext Milbeaut M-10V, 2×Cortex-A7), стоковая прошивка EG C2.60.
> На Z50 подтверждён запуск с карты. Восстановление неработающей камеры по этой процедуре описано для **Z5**. Для Z50 этот сценарий остаётся [HYP]. Учебный пример ниже проверен в Unicorn [UNI].

---

# ⚠️ КРИТИЧЕСКОЕ ПРАВИЛО — ПРОЧИТАЙТЕ ПЕРЕД ЛЮБЫМИ ДЕЙСТВИЯМИ

## НА ОКИРПИЧЕННОЙ КАМЕРЕ ТРИ КНОПКИ НАДО ЖАТЬ **ДО** УСТАНОВКИ БАТАРЕИ

1. Переключатель питания — **OFF**.
2. Вставьте спасательную карту памяти.
3. **СНАЧАЛА зажмите три кнопки** (Playback ▶ + MENU + OK) и держите.
4. **ПОТОМ вставьте батарею**, продолжая держать кнопки несколько секунд.
5. Увидели мигание индикатора слота карты — отпустите.

**Почему так:** EX-микроконтроллер (сопроцессор питания) проверяет кнопки **только один раз —
в процедуре подачи питания** и там же отпускает сброс главного процессора. Если MAIN мёртв,
главный процессор часто **уже запит и крутится в цикле бутлоадера с момента вставки батареи**
(или с момента несостоявшегося рукопожатия выключения) — тогда перевод тумблера в ON **не
запускает процедуру подачи питания повторно**, кнопки никто не читает, и «классический» способ
«зажать кнопки и включить» на кирпиче молчит. Проверено на Z5 проектом
[WonderLantern/z5-sapp-rescue](https://github.com/WonderLantern/z5-sapp-rescue) (2026-12-02,
спасение реального кирпича без разборки). На исправной камере «кнопки → ON» работает, поэтому
дефект проявляется только на кирпиче — не тестируйте регламент на кирпиче по совету «на здоровой
работало». Подробности: [docs/rescue-guide.ru.md](docs/rescue-guide.ru.md).

---

## Как собрать своё приложение SAPP на ПК

**SAPP** запускает загрузчик до основной прошивки. У программы пока нет служб Nikon, меню и Linux. Для приложения, открываемого из меню камеры, используйте [NKA](https://github.com/n510z/z50-apps-menu/blob/main/README.ru.md). Сборка Linux с ядром и второй ступенью описана [отдельно](https://github.com/n510z/z50-linux/blob/main/README.ru.md).

Ниже учебный пример для ПК. Он складывает 17 и 25 в регистре R0 и остаётся в цикле. На экране камеры ничего не появится. **Оставьте файл на ПК.** Команда запускает только эмулятор инструкций Unicorn. На камере такой цикл заблокировал бы обычную загрузку.

Исходник уже есть в [example.py](example.py). Чтобы сохранить результат в текущей папке, убедитесь, что в ней нет SAPPTEST.BIN.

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

Проверено на ПК [UNI]. Получились 12 байт ARM-кода и [16 байт служебной записи](docs/what-is-sapp.ru.md). Адрес и формат взяты из [исходного примера сборщика](https://github.com/n510z/z50-firmware-re/blob/main/mv10-workspace/apps/fwpatch/build_sappblnk.py). Для собственного теста замените 17 на 20 в `mov` и 42 на 45 в `assert`. Измените `asm` и ожидаемое значение `value`, затем повторите сборку в новой папке. Файл не перезаписывается. Контрольная сумма изменится. Проверка одной виртуальной CPU не охватывает старт двух ядер, периферию или чтение карты загрузчиком.

## Что здесь есть

| Раздел | Содержание |
|---|---|
| [docs/what-is-sapp.ru.md](docs/what-is-sapp.ru.md) | Что такое SAPP: как бутлоадер DSC BootLoader Ver.0.02 находит `SAPP*.BIN`, формат файла (16-байтовая служебная запись), почему **нет подписи/шифрования/CRC**, два кнопочных гейта, состояние CPU на входе |
| [docs/fw-signing-service.ru.md](docs/fw-signing-service.ru.md) | Подпись контейнера прошивки Z50 вскрыта: полный формат контейнера (XOR/CRC16, SHA1-подпись с ключом из бута), строки DSC BootLoader, два кнопочных гейта, EX MCU (STM32F407-класс) и риски его обновления, таблица всех способов прошивки |
| [docs/rescue-guide.ru.md](docs/rescue-guide.ru.md) | Пошаговая инструкция спасения: что подготовить на SD-карте, порядок кнопок и батареи, коды светодиода, чтение BOOTLOG.BIN/KERNLOG.BIN |
| [docs/forbidden-operations.ru.md](docs/forbidden-operations.ru.md) | **Что НЕ делать**: список запрещённых операций (политика ArcaneLantern, адаптирована), операции, которые уже убивали/вешали камеры, чек-лист NOR-писателя |
| [docs/usb-recovery-linux.ru.md](docs/usb-recovery-linux.ru.md) | Восстановление по USB из Linux: автоматический реаниматор DWC3-гаджета ([`usb_recovery_linux.go`](usb_recovery_linux.go)), консоль CDC ACM с peek/poke |
| [docs/ptp-diagnostics.ru.md](docs/ptp-diagnostics.ru.md) | Диагностика по PTP на живой камере: сервисный канал 0x94FD/94FE/94FF, read-only FEE0/FEE1/FEE2, вендор-опкод 0x90D0 (papepopa/d7200fw) как кандидат |
| [docs/faq.ru.md](docs/faq.ru.md) | FAQ и поиск неисправностей: камера вообще не включается (лестница диагностики), SAPP молчит, ошибки загрузчика, частые вопросы |
| [docs/credits-and-history.ru.md](docs/credits-and-history.ru.md) | Источники и история: WonderLantern/z5-sapp-rescue (метод), ArcaneLantern (политика безопасности), серия resume-r1…r13 и Linux r48 на нашей камере |
| [docs/archive/](docs/archive/README.ru.md) | архив исходных отчётов исследований: дословные русские оригиналы и полные английские переводы (адреса, журналы экспериментов, пробы) |
| [usb_recovery_linux.go](usb_recovery_linux.go) | Linux-драйвер восстановления USB (DWC3-сторож); каноническая копия живёт в этом репозитории, z50-linux ссылается сюда |
| [tools/](tools) | Сборочный комплект SAPP и читалки журналов ([`tools/sapp1-layout.json`](tools/sapp1-layout.json) и скрипты; зависимости — [tools/README.ru.md](tools/README.ru.md)) |

## Статус и легенда

**Статус:** карточный путь SAPP на Z50 доказан на железе (серия resume-r1…r13, 17–18.11.2026;
resume-r12 впервые передал управление исправленной прошивке); кнопочная комбинация
Playback + MENU + OK подтверждена на исправной камере 17.11.2026, модель гейтов разобрана в
статике. На кирпиче Z50 регламент
«кнопки ДО батареи» **не проверялся** — кирпича с живым MAIN-блоком NOR не было; NOR-писателя-спасателя
(как у z5-sapp-rescue) **нет**: чтение NOR по PIO доказано, протокол записи не снят.

| Тег | Значение |
|---|---|
| `[CAM]` | подтверждено на физической камере (логи, файлы, фото) |
| `[STATIC]` | выведено из байтов образа / дизассемблирования / декомпиляции — без запуска |
| `[HYP]` | гипотеза, не проверено |
| `[UNI]` | исполнено в Unicorn или на хост-стенде с заглушками сервисов |

## Родственные репозитории

- [z50-open-gate](https://github.com/n510z/z50-open-gate/blob/main/README.ru.md) — Open Gate 3840×2560 и видео-LUT для Z50
- [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.ru.md) — Linux на камере; собирает образ с [`usb_recovery_linux.go`](usb_recovery_linux.go) из этого репозитория
- [z50-qemu-emulator](https://github.com/n510z/z50-qemu-emulator/blob/main/README.ru.md) — прогон сборок в эмуляторе **перед** касанием камеры (обязательный шаг)
- [z50-firmware-re](https://github.com/n510z/z50-firmware-re/blob/main/README.ru.md) — формат контейнера EXPEED 6, XOR-маски, приём неподписанных модулей (11ly322/nextz5-fw)
- [z50-ghidra](https://github.com/n510z/z50-firmware-re/blob/main/z50-ghidra/README.ru.md) — Ghidra-проекты, зависимости и методика поиска
- [z50-apps-menu](https://github.com/n510z/z50-apps-menu/blob/main/README.ru.md) — движок меню камеры и запуск приложений с SD-карты
- [z50-h264-codec](https://github.com/n510z/z50-h264-codec/blob/main/README.ru.md) — видеокодек H.264: протоколы кодера/декодера
- [z50-cpu-perf](https://github.com/n510z/z50-cpu-perf/blob/main/README.ru.md) — производительность CPU
- [nikon-research-landscape](https://github.com/n510z/z50-open-gate/blob/main/collection/nikon-research-landscape/README.ru.md) — внешний ландшафт и локальные копии внешних репозиториев
- [z50-firmware-reconstruction](https://github.com/n510z/z50-firmware-reconstruction/blob/main/README.ru.md) — реконструкция модуля EG на читаемом C по проверенным контрактам, карта символов с классами доказательности, образ EG-RECON с самотестами

## Благодарности

Внешние источники, у которых учились: WonderLantern (z5-sapp-rescue, z30-sapp), ArcaneLantern
(политика безопасности AGENTS.md), papepopa (d7200fw, PTP 0x90D0), 11ly322 (nextz5-fw),
summershrimp (NikonUnlock). Полный список: [docs/credits-and-history.ru.md](docs/credits-and-history.ru.md).

## Лицензия и права

Репозиторий публикуется под свободной лицензией **GNU GPL v3.0 или новее**
(`GPL-3.0-or-later`); текст лицензии — файл [LICENSE](LICENSE) в корне репозитория.
Лицензия покрывает собственные материалы: документы и сценарии этого репозитория,
написанные в рамках исследования Nikon Z50. Заголовков с лицензией в файлах
репозитория нет — на них распространяется лицензия репозитория.

Файлы прошивок Nikon и чужие бинарники в репозиторий **не попадают**
(см. `.gitignore`).

При повторном использовании материалов необходимо указывать этот репозиторий,
а также оригинальные репозитории и проекты, перечисленные в разделе «Благодарности».

## Первоисточники

workspace: [`линукс/sapp`](https://github.com/n510z/z50-open-gate/tree/main/collection/workspace-archive/linux-r1-r102/sapp) (скрипты tools/, серия resume-r1…r13 и Linux r48,
ноябрь–декабрь 2026); Z:\proshivka\линукс\usb_recovery_linux.go.
