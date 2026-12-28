"""Read-only ECU probes, recording format and offline examples."""

import csv
import math
from pathlib import Path

import ediabas_client as client
from handbook import CODES

MODULES = {
    "D_MOTOR": "Двигатель",
    "D_GETRIEBE": "Коробка передач",
    "D_ABS": "ABS / DSC",
    "D_KOMBI": "Приборная панель",
    "D_AIRBAG": "Подушки безопасности",
    "D_KLIMA": "Климат",
}
SENSORS = {
    "Обороты": ("STATUS_MOTORDREHZAHL", "STAT_MOTORDREHZAHL_WERT", "об/мин", 0, 12000),
    "Температура": (
        "STATUS_MOTORTEMPERATUR",
        "STAT_MOTORTEMPERATUR_WERT",
        "°C",
        -60,
        200,
    ),
    "Питание ЭБУ": ("STATUS_UBATT", "STAT_UBATT_WERT", "В", 0, 32),
}
SCENARIOS = ("Все примеры", "Всё исправно", "Пропуски зажигания", "Нет связи с ЭБУ")


def sample(link):
    session, ecu, jobs = link
    readings = []
    for job, key, unit, low, high in SENSORS.values():
        reading = None
        if job in jobs:
            try:
                rows = client._job_result_rows(ecu.job(session, jobs[job]))
                for row in rows:
                    if key not in row:
                        continue
                    u = row.get(key.replace("_WERT", "_EINH"))
                    if (
                        u
                        and str(u).strip().lower()
                        not in {
                            "°C": {"degreec", "°c", "c", "grad c"},
                            "В": {"v", "volt"},
                            "об/мин": {"1/min", "rpm", "u/min", "min-1", "/min"},
                        }[unit]
                    ):
                        continue
                    value = float(row[key])
                    if low <= value <= high:
                        reading = round(value, 2)
                        break
            except Exception:
                pass
        readings.append(reading)
    return tuple(readings)


def freeze(link, row):
    session, ecu, jobs = link
    key = "FS_LESEN_FREEZE_FRAME"
    code = row.get("F_ORT_NR", row.get("F_CODE"))
    if key not in jobs or type(code) is not int or not 0 <= code < 65535:
        return {}
    result = ecu.job(session, jobs[key], parameters=[str(code)])
    matches = [r for r in client._job_result_rows(result) if r.get("F_ORT_NR") == code]
    if len(matches) != 1:
        return {}
    return {
        k: v
        for k, v in matches[0].items()
        if k.startswith("F_FF")
        or k in ("F_UW_KM", "F_VORHANDEN_TEXT", "F_HFK", "F_PCODE_STRING")
    }


def scan_module(link, name):
    if name not in MODULES:
        raise ValueError(name)
    if name == "D_MOTOR":
        target = link
    else:
        from pydiabas.ecu import ECU

        ecu = ECU(name)
        jobs = {str(k).upper(): k for k in ecu.get_jobs(link[0], details=False)}
        target = (link[0], ecu, jobs)
    ident = client.identify(target)
    fields = []
    for key, label in [
        ("ID_BMW_NR", "Деталь"),
        ("ID_HW_NR", "HW"),
        ("ID_SW_NR", "ПО"),
        ("ID_SW_NR_MCV", "MCV"),
        ("ID_DIAG_INDEX", "Диагн. индекс"),
    ]:
        value = next(
            (str(row[key]) for row in ident if row.get(key) not in ("", None)), None
        )
        if value:
            fields.append(f"{label} {value[:40]}")
    codes = None
    if "FS_LESEN" in target[2]:
        try:
            rows = client.read_engine_diagnostics(target, ident)["faults"]
            codes = [client.fault_code(row) or "?" for row in rows]
        except Exception:
            pass
    return fields, codes


def demo_rows(scenario):
    if scenario == SCENARIOS[3]:
        return None
    codes = ["P0300", "P0301", "P0171", "P0420", "P0118", "P0562"]
    if scenario == SCENARIOS[1]:
        codes = []
    if scenario == SCENARIOS[2]:
        codes = codes[:2]
    rows = []
    for i, code in enumerate(codes):
        row = {
            "F_CODE": code,
            "F_ORT_TEXT": CODES[code],
            "F_VORHANDEN_TEXT": ("Активная", "Периодическая", "Сохранена")[i % 3],
        }
        for n, (name, value) in enumerate(
            zip(SENSORS, (850 + i * 230, 72 + i * 3, 11.1 if i == 5 else 13.9))
        ):
            row.update(
                {
                    f"F_FF{n}_TEXT": name,
                    f"F_FF{n}_WERT": value,
                    f"F_FF{n}_EINH": SENSORS[name][2],
                }
            )
        rows.append(row)
    return {"faults": rows}


def demo_values(t):
    return (
        round(950 + 220 * math.sin(t / 3) + 90 * math.sin(t)),
        round(18 + 74 * (1 - math.exp(-t / 55)), 1),
        round(14 + 0.12 * math.sin(t), 2),
    )


HEADER = ["seconds", "rpm", "engine_c", "ecu_v", "source"]


def save_trip(path, rows, source):
    with open(path, "w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(HEADER)
        for t, *readings in rows:
            writer.writerow([round(t, 3), *readings, source])


def load_trip(path):
    if Path(path).stat().st_size > 8_000_000:
        raise ValueError("Файл слишком большой")
    rows = []
    source = None
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        if next(reader, None) != HEADER:
            raise ValueError("Нужен CSV из E90 Diagnostics")
        for line in reader:
            if (
                len(line) != 5
                or line[-1] not in ("demo", "ecu")
                or source
                and source != line[-1]
            ):
                raise ValueError("Неверные данные")
            source = line[-1]
            t = float(line[0])
            if not 0 <= t <= 604800 or rows and t < rows[-1][0] or len(rows) >= 100000:
                raise ValueError("Неверная шкала времени")
            values = []
            for field, (_, _, _, lo, hi) in zip(line[1:4], SENSORS.values()):
                value = float(field) if field else None
                if value is not None and not lo <= value <= hi:
                    raise ValueError("Неверное значение")
                values.append(value)
            rows.append((t, *values))
    if not rows:
        raise ValueError("В записи нет показаний")
    return rows, source
