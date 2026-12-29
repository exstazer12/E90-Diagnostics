"""Read-only-first BMW EDIABAS access for the Windows K+DCAN build."""

from __future__ import annotations

from ctypes.util import find_library
from contextlib import contextmanager
import os
import re
import sys


ENGINE_GROUP = "D_MOTOR"
READ_FAULTS_JOB = "FS_LESEN"
CLEAR_FAULTS_JOB = "FS_LOESCHEN"


def fault_code(row):
    for field in ("F_CODE", "F_ORT_NR"):
        value = row.get(field)
        if type(value) is int and 0 <= value <= 0xFFFFFF:
            return f"{value:04X}"
        if isinstance(value, str):
            code = value.strip().upper().removeprefix("0X")
            if re.fullmatch(r"[0-9A-F]{4,6}|[PCBU][0-3][0-9A-F]{3}", code):
                return code
    return ""


def _job_result_rows(result):
    rows = result.as_dicts()[1:]
    for row in rows:
        for key in ("JOB_STATUS", "JOBSTATUS"):
            if key in row and str(row[key]).strip().upper() not in ("OK", "OKAY"):
                raise RuntimeError(f"{key}: {row[key]}")
    if str(result.jobstatus or "").strip().upper() not in ("", "OK", "OKAY"):
        raise RuntimeError(f"EDIABAS: {result.jobstatus}")
    return rows


def _prepare_api_path():
    """Expose the standard install only to this process if PATH has no API."""
    folder = r"C:\EDIABAS\BIN"
    if not find_library("api32") and os.path.isfile(os.path.join(folder, "API32.DLL")):
        os.environ["PATH"] = os.pathsep.join(filter(None, (folder, os.environ.get("PATH"))))


@contextmanager
def engine_session():
    """Connect through the existing EDIABAS configuration and read D_MOTOR."""
    if os.name != "nt":
        raise RuntimeError("Связь K+DCAN через EDIABAS доступна в Windows-сборке.")

    if sys.maxsize > 2**32:
        raise RuntimeError("Для API32.DLL нужен Python x86.")
    try:
        _prepare_api_path()
        from pydiabas import PyDIABAS
        from pydiabas.ecu import ECU
    except Exception as exc:
        raise RuntimeError(
            "Не удалось загрузить EDIABAS API. Проверьте путь C:\\EDIABAS\\BIN "
            "и совместимость установленного EDIABAS."
        ) from exc

    with PyDIABAS() as session:
        ecu = ECU(ENGINE_GROUP)
        jobs = ecu.get_jobs(session, details=False)
        if not jobs:
            raise RuntimeError(
                "Группа двигателя D_MOTOR не вернула список команд. "
                "Проверьте EDIABAS, OBD.ini и подключение K+DCAN."
            )

        normalized = {str(name).upper(): str(name) for name in jobs}
        yield session, ecu, normalized


def identify(link):
    session, ecu, jobs = link
    if "IDENT" not in jobs:
        raise RuntimeError("В профиле нет IDENT. Связь с ЭБУ не подтверждена.")
    rows = _job_result_rows(ecu.job(session, jobs["IDENT"]))
    if not any(k not in {"JOB_STATUS", "JOBSTATUS", "JOBNAME"} and v not in (None, "", b"")
               for row in rows for k, v in row.items()):
        raise RuntimeError("Нет данных идентификации от ЭБУ.")
    return rows


def read_engine_diagnostics(link=None, identification=None):
    if link is None:
        with engine_session() as active:
            return read_engine_diagnostics(active, identify(active))
    session, ecu, normalized = link
    report = {
        "ecu": ENGINE_GROUP,
        "jobs": sorted(normalized.values()),
        "identification": [],
        "faults": [],
        "clear_job": normalized.get(CLEAR_FAULTS_JOB),
        "clear_arguments": [],
        "clear_all_supported": False,
        "clear_selected_supported": False,
        "messages": [],
    }
    report["identification"] = identification
    if READ_FAULTS_JOB not in normalized:
        raise RuntimeError("В профиле D_MOTOR нет команды FS_LESEN.")
    rows = _job_result_rows(ecu.job(session, normalized[READ_FAULTS_JOB]))
    report["faults"] = [
        row for row in rows if any(k in row for k in
            ("F_CODE", "F_ORT_NR", "F_ORT_TEXT", "F_ART1_TEXT"))
    ]
    if not report["faults"]:
        counts = [str(row["F_ANZ"]) for row in rows if "F_ANZ" in row]
        if not counts or any(count != "0" for count in counts):
            raise RuntimeError("FS_LESEN не подтвердила отсутствие ошибок. Проверьте профиль ЭБУ.")
    return report
def clear_engine_faults(code: int | None = None) -> dict:
    # PyDIABAS returns [] even when _ARGUMENTS failed. Neither an empty
    # list nor a parameter name establishes the scope of FS_LOESCHEN.
    raise RuntimeError("Для этого профиля нет проверенной команды стирания.")


def cable_status():
    from serial.tools.list_ports import comports
    ports = [p for p in comports() if p.vid is not None or 'FTDIBUS' in p.hwid.upper()]
    label, match = _describe_ports(ports)
    return label, match, bool(ports)


def _describe_ports(ports):
    from configparser import ConfigParser
    from pathlib import Path
    if os.name != 'nt':
        devices = ', '.join(p.device for p in ports)
        return ('USB • ' + devices + ' • тип кабеля не подтверждён', None) if devices else ('USB • последовательный адаптер не найден', False)
    configured = ''
    for path in (Path(r'C:\EDIABAS\BIN\OBD.INI'), Path(os.environ.get('WINDIR', r'C:\Windows')) / 'OBD.INI'):
        config = ConfigParser(interpolation=None, strict=False)
        if config.read(path, encoding='latin1'):
            configured = config.get('OBD', 'Port', fallback='').strip().upper()
            if configured:
                break
    names = [p.device.upper() for p in ports]
    if not names:
        return 'USB-COM не найден • проверь кабель и драйвер', False
    label = 'USB-COM • ' + ', '.join(names)
    if configured and configured not in names:
        return label + ' • в OBD.ini указан ' + configured, False
    return label + (' • порт совпадает с OBD.ini' if configured else ' • тип кабеля не подтверждён'), bool(configured) or None


def explain_error(error):
    text = str(error)
    for code, hint in {
        'IFH-0009': 'ЭБУ не ответил. Проверь кабель, зажигание и COM-порт.',
        'IFH-0002': 'Адаптер не отвечает. Проверь USB и драйвер.',
        'IFH-0003': 'Ошибка обмена с адаптером. Проверь COM-порт и подключение к машине. Кабелю может требоваться питание от OBD.',
    }.items():
        if code in text.upper():
            return f'{code} • {hint}'
    return text[:200]


def vehicle_identity(link, ident):
    """Read identifiers once per session. AIF_SERIEN_NR identifies the tester."""
    session, ecu, jobs = link

    def optional(name):
        if name not in jobs:
            return []
        try:
            return _job_result_rows(ecu.job(session, jobs[name]))
        except Exception:
            return []

    def values(rows, keys, pattern):
        for row in rows:
            for key in keys:
                raw = row.get(key)
                if type(raw) not in (str, int):
                    continue
                value = str(raw).strip().upper()
                if re.fullmatch(pattern, value) and value.strip('0'):
                    yield value

    vin_keys = ('VIN', 'ID_VIN', 'FG_NR', 'FG_NR_LANG', 'ID_FG_NR', 'AIF_FG_NR_LANG', 'AIF_FG_NR')
    pattern = r'[A-HJ-NPR-Z0-9]{17}|[A-HJ-NPR-Z0-9]{7}'
    vins = set(values(ident, vin_keys, pattern))
    for job in ('C_FG_LESEN', 'AIF_LESEN'):
        if not any(len(v)==17 for v in vins):
            vins.update(values(optional(job), vin_keys, pattern))
    vin = max(vins, key=len, default='')
    if any(not vin.endswith(candidate) for candidate in vins):
        vin = 'данные расходятся'
    elif len(vin)==7:
        vin = '…'+vin+' (7 знаков)'
    serial_keys = ('ID_SERIEN_NR', 'ID_SERIENNUMMER', 'SERIENNUMMER', 'SERIEN_NR')
    serial_pattern = r'[0-9A-Z][0-9A-Z./_-]{0,39}'
    serial = next(values(ident, serial_keys, serial_pattern), '')
    if not serial:
        serial = next(values(optional('SERIENNUMMER_LESEN'), serial_keys, serial_pattern), '')
    part = next(values(ident, ('ID_BMW_NR',), serial_pattern), '')
    return vin or 'нет данных', serial or 'нет данных', part or 'нет данных'
