"""Generic OBD-II codes only. No inference from BMW hexadecimal codes."""

import re

from ediabas_client import fault_code

CODES = {
    "P0100": "Цепь расходомера воздуха",
    "P0101": "Расход воздуха вне ожидаемого диапазона",
    "P0102": "Низкий сигнал расходомера воздуха",
    "P0103": "Высокий сигнал расходомера воздуха",
    "P0105": "Цепь датчика абсолютного или атмосферного давления",
    "P0112": "Низкий сигнал температуры воздуха на впуске",
    "P0113": "Высокий сигнал температуры воздуха на впуске",
    "P0115": "Цепь датчика температуры охлаждающей жидкости",
    "P0117": "Низкий сигнал датчика температуры охлаждающей жидкости",
    "P0118": "Высокий сигнал датчика температуры охлаждающей жидкости",
    "P0128": "Температура охлаждающей жидкости ниже порога термостата",
    "P0130": "Цепь датчика кислорода перед катализатором, ряд 1",
    "P0133": "Медленный отклик датчика кислорода 1, ряд 1",
    "P0135": "Цепь нагревателя датчика кислорода 1, ряд 1",
    "P0171": "Слишком бедная смесь, ряд 1",
    "P0172": "Слишком богатая смесь, ряд 1",
    "P0174": "Слишком бедная смесь, ряд 2",
    "P0175": "Слишком богатая смесь, ряд 2",
    "P0300": "Случайные или множественные пропуски воспламенения",
    "P0325": "Цепь датчика детонации 1",
    "P0335": "Цепь датчика положения коленвала A",
    "P0340": "Цепь датчика положения распредвала A, ряд 1",
    "P0401": "Недостаточный поток рециркуляции выхлопных газов",
    "P0420": "Низкая эффективность катализатора, ряд 1",
    "P0430": "Низкая эффективность катализатора, ряд 2",
    "P0442": "Малая утечка в системе улавливания паров топлива",
    "P0455": "Крупная утечка в системе улавливания паров топлива",
    "P0500": "Датчик скорости автомобиля A",
    "P0562": "Низкое напряжение бортовой сети",
    "P0563": "Высокое напряжение бортовой сети",
    "P0700": "Запрос индикатора неисправности от блока трансмиссии",
}
for i in range(1, 9):
    CODES[f"P030{i}"] = f"Пропуски воспламенения в цилиндре {i}"
    CODES[f"P020{i}"] = f"Цепь форсунки цилиндра {i}"


def search(query):
    words = query.casefold().replace("ё", "е").split()
    return [
        (code, text)
        for code, text in sorted(CODES.items())
        if all(
            word in (code + " " + text).casefold().replace("ё", "е") for word in words
        )
    ]


def generic(row):
    return str(row.get("F_PCODE_STRING") or fault_code(row)).strip().upper()


def status(row):
    raw = str(row.get("F_VORHANDEN_TEXT") or "").strip()
    return {
        "fehler momentan vorhanden": "Активная",
        "fehler vorhanden": "Активная",
        "fehler momentan nicht vorhanden": "Сохранена, сейчас отсутствует",
        "fehler nicht vorhanden": "Сейчас отсутствует",
        "sporadisch": "Периодическая",
    }.get(raw.casefold(), raw or "Нет данных")


def frame(row):
    result = []
    for key in sorted(row):
        if not re.fullmatch(r"F_FF[0-9]+_WERT", key) or row[key] in ("", None):
            continue
        base = key[:-5]
        label = row.get(base + "_TEXT") or base
        result.append(f"{label}  {row[key]} {row.get(base + '_EINH') or ''}".strip())
    if row.get("F_UW_KM") not in ("", None):
        result.append("Пробег при регистрации  " + str(row["F_UW_KM"]))
    return result


def description(row):
    return (
        row.get("F_ORT_TEXT")
        or row.get("F_ART1_TEXT")
        or CODES.get(generic(row), "Нет описания")
    )


def detail(row):
    code = generic(row)
    title = fault_code(row) or "Без кода"
    if code in CODES and code != title:
        title += " / " + code
    return [
        title + "  •  " + str(description(row)),
        "Статус  •  " + status(row),
        "Справочник  •  "
        + CODES.get(code, "Для этого кода требуется описание профиля BMW."),
        "Стоп-кадр",
    ] + (frame(row) or ["Нет данных"])
