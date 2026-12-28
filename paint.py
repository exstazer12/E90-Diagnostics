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


def vehicle_spec(settings, vin_key="", demo=False):
    if demo:
        return settings.get(
            "demo_spec", dict(model="320i", volume="2,0", power="", fuel="Бензин")
        )
    return settings.get("spec_by_vin", {}).get(vin_key, {}) if vin_key else {}


def save_spec(settings, vin_key, demo, model, volume, power, fuel):
    model = re.sub(r"^BMW\s+", "", model.strip(), flags=re.I)
    volume = volume.strip().replace(".", ",")
    power = power.strip()
    if model and not re.fullmatch(r"[a-zA-Z0-9 -]{1,20}", model):
        raise ValueError("Модель укажи латиницей, например 325i или 320d.")
    if volume and not re.fullmatch(r"[1-9](,[0-9]{1,2})?", volume):
        raise ValueError("Объём укажи в литрах, например 2,5.")
    if power and not re.fullmatch("[1-9][0-9]{0,3}", power):
        raise ValueError("Мощность укажи целым числом в л. с.")
    if fuel not in ("", "Бензин", "Дизель", "Другое"):
        raise ValueError("Выбери тип топлива.")
    spec = dict(model=model, volume=volume, power=power, fuel=fuel)
    if demo:
        settings["demo_spec"] = spec
    elif vin_key:
        settings.setdefault("spec_by_vin", {})[vin_key] = spec


def spec_labels(spec):
    model = "BMW " + (spec.get("model") or "E90")
    return model, " · ".join(
        filter(
            None,
            [
                spec.get("volume") and spec["volume"] + " л",
                spec.get("power") and spec["power"] + " л. с.",
                spec.get("fuel"),
            ],
        )
    )


# Dynamic paint swatches for the generated winter scene. Only chromatic red
# reflections on the car contribute to the paint tint. Preserve glass and ice.
def render_scene(silver, crimson, name):
    from PIL import Image, ImageChops as ops

    if name not in NAMES or name == NAMES[4]:
        return silver
    if name == NAMES[0]:
        return crimson
    r, g, b = crimson.convert("RGB").split()
    chroma = ops.subtract(r, g)
    weight = chroma.point(lambda v: min(255, max(0, (v - 3) * 14)))
    weight.paste(0, (0, 0, int(r.width * 0.39), r.height))
    factors = [
        (1, 0, 0),
        (0.04, 0.31, 1.08),
        (1.72, 1.78, 1.86),
        (0.015, 0.04, 0.055),
        (0.95, 1, 1.1),
        (0.41, 0.44, 0.49),
        (0.03, 0.52, 0.33),
        (0.57, 0.24, 0.10),
        (1.25, 1.07, 0.77),
    ][NAMES.index(name)]
    result = Image.merge(
        "RGB", tuple(ops.add(g, chroma.point(lambda v: v * k)) for k in factors)
    )
    if name==NAMES[2]:
        result=result.point(lambda v: min(255,60+v*1.14))
    return Image.composite(result, crimson, weight)
