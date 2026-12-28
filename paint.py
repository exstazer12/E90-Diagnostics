"""Local illustration selection. No VIN lookup over the network."""

import hashlib
import re

NAMES = (
    "Красный",
    "Синий",
    "Белый",
    "Чёрный",
    "Серебристый",
    "Серый",
    "Зелёный",
    "Коричневый",
    "Бежевый",
)
CODES = {
    code: NAMES[i]
    for i, group in enumerate(
        (
            "314 A61 A75",
            "A35 A51 381 A76",
            "300 A96",
            "668 475",
            "354 A83",
            "A22 A52 A29",
            "A43",
            "A23",
            "A53",
        )
    )
    for code in group.split()
}


def order_code(rows):
    codes = {
        code
        for row in rows
        if str(row.get("SPEICHER_STATUS", "")).strip().upper() == "BELEGT"
        for code in re.findall(
            r"%0([A-Z0-9]{3})(?![A-Z0-9])", str(row.get("FAHRZEUGAUFTRAG", "")).upper()
        )
    }
    return codes.pop() if len(codes) == 1 else ""


def key(vin):
    if re.fullmatch("[A-HJ-NPR-Z0-9]{17}", vin or "") and len(set(vin)) > 1:
        return hashlib.sha256(vin.encode()).hexdigest()
    return ""


def resolve(settings, vin, code):
    manual = settings.get("paint_by_vin", {}).get(key(vin)) if key(vin) else None
    return manual if manual in NAMES else CODES.get(code)
