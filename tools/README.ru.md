# tools/ — сборочный комплект SAPP и читалки журналов

[English version](README.md)

Опубликованные копии скриптов, которые собирают спасательный комплект SAPP (SAPP.BIN +
LNXSTG.BIN + загрузочные журналы) и читают журналы с карты после прогона. Копии здесь —
побайтовые снимки рабочих версий; каноническое место для них — этот репозиторий.

| Файл | Назначение | Зависимости |
|---|---|---|
| [`build_sapp_linux.py`](build_sapp_linux.py) | сборщик комплекта SAPP (SAPP.BIN + LNXSTG.BIN + журналы) и второй ступени; история ревизий r1…r48 в шапке | Модули Python есть в [fwpatch](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/apps/fwpatch). Для импорта нужен `PYTHONPATH` с этой папкой и пакет `keystone-engine`. |
| [`z50_service.py`](z50_service.py) | служба ранних меток ядра (0xA0002000) + декодер записи KERNLOG; таблица меток 0x0F…0xE3 | Модули Python есть в [fwpatch](https://github.com/n510z/z50-firmware-re/tree/main/mv10-workspace/apps/fwpatch). Для импорта нужен `PYTHONPATH` с этой папкой и пакет `keystone-engine`. |
| [`read_z50_card.py`](read_z50_card.py) | читалка журналов с карты: `python read_z50_card.py E:\` — печатает отчёт BOOTLOG/KERNLOG, пишет `Z50REPORT.TXT` и `KERNLOG.TXT` | стандартная библиотека Python + `klog_v2` + `z50_service` (из этой же папки) |
| [`klog_v2.py`](klog_v2.py) | декодер KERNLOG.BIN v2 (сектор-заголовок, кольцо консоли, трейлер) | стандартная библиотека Python |
| [`sapp1-layout.json`](sapp1-layout.json) | раскладка памяти комплекта: zImage 0xa2000000, kernel 0xa0008000, dtb 0xa8000000, initramfs 0xa8100000; резерв LCD 0xdfc00000+4 МиБ | — |

Родственный файл этого репозитория (вне `tools/`):
[`../usb_recovery_linux.go`](../usb_recovery_linux.go) — сторож USB-гаджета DWC3 (мягкий
reconnect при пустом буфере событий), часть Go-модуля Linux на камере; см.
[../docs/usb-recovery-linux.ru.md](../docs/usb-recovery-linux.ru.md).

Что **не** копировано сюда и почему:

- `test_sapp_linux.py` (Unicorn-стенд, 21 КБ) и серия `test_rNN_*.py` — итерации отладки клоков/
  доменов, привязаны к дереву рабочей области; см. шапку `build_sapp_linux.py`.
- `session-2026-11-2*/` — скрипты правки ядра для конкретных ревизий (r40–r48), актуальны только
  в контексте сборки Linux (репозиторий [z50-linux](https://github.com/n510z/z50-linux/blob/main/README.ru.md)).
- Любые `.BIN` — по политике репозитория бинарники не хранятся; комплект собирается скриптом.

Быстрый старт (для импорта нужен путь выше; сборщику нужно дерево рабочей области):

```bash
python read_z50_card.py E:\        # прочитать журналы с карты после прогона
```

## Первоисточники

workspace: [`линукс/sapp/build_sapp_linux.py`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/sapp/build_sapp_linux.py), z50_service.py, read_z50_card.py,
klog_v2.py, sapp1-layout.json; [`Z:\proshivka\линукс\usb_recovery_linux.go`](https://github.com/n510z/z50-open-gate/blob/main/collection/workspace-archive/linux-r1-r102/usb_recovery_linux.go) (серия исследований
ноября–декабря 2026, ревизии r1…r48).
