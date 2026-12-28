"""Read-only-first BMW EDIABAS access for the Windows K+DCAN build."""

from __future__ import annotations

from ctypes.util import find_library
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


def read_engine_diagnostics() -> dict:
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

        if "IDENT" in normalized:
            try:
                report["identification"] = _job_result_rows(ecu.job(session, normalized["IDENT"]))
            except Exception as exc:
                report["messages"].append(f"Ошибка IDENT: {exc}")
        else:
            report["messages"].append("IDENT недоступна.")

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
