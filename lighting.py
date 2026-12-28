"""FRM identification and read-only snapshots. Preview has no vehicle transport."""

from paint import order_code
import re
import time
from dataclasses import dataclass

from ediabas_client import _job_result_rows

# BMW part numbers (last seven digits), not software versions or serial numbers.
PARTS = {
    "FRM1": {"6988000", "6977725", "6961135", "6961626"},
    "FRM2": {"9146059", "9153780", "9159809", "9166709", "9187550"},
    "FRM3": {
        "6827064",
        "9390491",
        "9383050",
        "9340339",
        "9308371",
        "9286887",
        "9263803",
        "9249086",
        "9240533",
    },
}
OUTPUTS = {
    "AL_{}": "Ближний свет",
    "FL_{}": "Дальний свет",
    "BEGRL_{}": "Габариты",
    "NSW_{}": "Противотуманные",
    "FRA_{}_VORN": "Повороты спереди",
    "FRA_{}_HINTEN": "Повороты сзади",
    "BREMSLICHT_{}": "Стоп-сигналы",
    "RFL_{}": "Задний ход",
}
SIDES = ("LINKS", "RECHTS")
EFFECTS = (
    "Приветствие",
    "Плавная волна",
    "Левый поворот",
    "Правый поворот",
    "Проводи меня",
)
READS = {"C_FA_LESEN", "IDENT", "STATUS_ECU_VARIANTE", "STATUS_LAMPEN_DIGITAL"}


@dataclass(frozen=True)
class Snapshot:
    generation: str
    profile: str
    part: str
    outputs: dict
    stamp: str
    note: str
    paint_code: str = ""


def classify(profile, part, variant):
    profile = profile.strip().upper().removesuffix(".PRG")
    part = re.sub(r"\s+", "", part)
    candidates = set()
    if profile == "FRM_87":
        candidates.add("FRM1")
    if re.fullmatch(r"(?:6135)?[0-9]{7}", part):
        candidates.update(key for key, parts in PARTS.items() if part[-7:] in parts)
    for token, name in (("1|I", "FRM1"), ("2|II", "FRM2"), ("3|III", "FRM3")):
        if re.search(
            r"(?<![A-Z0-9])FRM[ _-]?(?:" + token + r")(?![A-Z0-9])", variant.upper()
        ):
            candidates.add(name)
    if len(candidates) > 1 or (profile == "FRM_70" and "FRM1" in candidates):
        return "Данные расходятся"
    if candidates:
        return candidates.pop()
    return "FRM2 или FRM3" if profile == "FRM_70" else "Не определён"


def decode(rows):
    states = {}
    for pattern in OUTPUTS:
        for side in SIDES:
            name = pattern.format(side)
            key = "STAT_AUSGANG_" + name + "_EIN"
            values = {str(r[key]).strip() for r in rows if key in r}
            if values in ({"0"}, {"1"}):
                states[name] = values == {"1"}
    return states


def probe(session):
    from pydiabas.ecu import ECU

    ecu = ECU("D_KBM")
    jobs = {str(k).upper() for k in ecu.get_jobs(session, details=False)}

    def read(name):
        if name not in READS or name not in jobs:
            return {}, []
        result = ecu.job(session, name)
        rows = _job_result_rows(result)
        return result.as_dicts()[0], rows

    meta, ident = read("IDENT")
    if not ident:
        raise ValueError("Нет ответа IDENT")

    def find(rows, key):
        return next((str(r[key]).strip().upper() for r in rows if r.get(key)), "")

    profile = find([meta, *ident], "VARIANTE").removesuffix(".PRG")
    part = find(ident, "ID_BMW_NR")
    if not re.fullmatch(r"(?:6135)?[0-9]{7}", part):
        part = ""
    try:
        variant = find(read("STATUS_ECU_VARIANTE")[1], "STAT_VARIANTEN_BEZEICHNUNG")
    except Exception:
        variant = ""
    generation = classify(profile, part, variant)
    if generation in ("Не определён", "Данные расходятся"):
        return Snapshot(
            generation,
            "",
            part,
            {},
            time.strftime("%H:%M:%S"),
            "Нет однозначного подтверждения профиля FRM.",
        )
    try:
        states = decode(read("STATUS_LAMPEN_DIGITAL")[1])
    except Exception:
        states = {}
    try:
        code = (
            order_code(read("C_FA_LESEN")[1]) if profile in ("FRM_70", "FRM_87") else ""
        )
    except Exception:
        code = ""
    return Snapshot(
        generation,
        profile if profile in ("FRM_87", "FRM_70") else "",
        part,
        states,
        time.strftime("%H:%M:%S"),
        "Состояние выходов на момент чтения. Исправность ламп не проверяется."
        if states
        else "Блок не вернул состояние выходов.",
        code,
    )


def preview(effect, step):
    """Pure display model, never used to generate ECU requests."""
    if effect not in EFFECTS:
        return set()
    phase = step % 8
    if effect in EFFECTS[2:4]:
        side = SIDES[EFFECTS.index(effect) - 2]
        return (
            {"FRA_" + side + "_VORN", "FRA_" + side + "_HINTEN"}
            if phase % 2 == 0
            else set()
        )
    patterns = list(OUTPUTS)
    if effect == EFFECTS[1]:
        return {
            patterns[i].format(side) for i in (phase, (phase - 1) % 8) for side in SIDES
        }
    level = phase if effect == EFFECTS[0] else 7 - phase
    return {
        patterns[i].format(side)
        for i, threshold in [(2, 1), (0, 3), (3, 5)]
        if level >= threshold
        for side in SIDES
    }
