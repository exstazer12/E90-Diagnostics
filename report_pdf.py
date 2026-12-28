import os
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from handbook import detail


def save_report(path, rows, timestamp, demo, notes="", vin="", car=""):
    paths = [
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts/arial.ttf",
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    ]
    font = next((str(p) for p in paths if p.is_file()), None)
    if not font:
        raise ValueError("Установи шрифт DejaVu Sans для сохранения PDF.")
    pdfmetrics.registerFont(TTFont("Body", font))
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("E90 Diagnostics • " + ("ДЕМО" if demo else "Отчёт для мастера"))
    w, h = A4

    def text(x, y, value, size=11, color="#202735"):
        c.setFillColor(color)
        c.setFont("Body", size)
        c.drawString(x, y, value)

    def header():
        c.setFillColor("#191e27")
        c.rect(0, h - 90, w, 90, fill=1, stroke=0)
        text(36, h - 38, "E90  /  DIAGNOSTICS", 20, "#ffffff")
        text(
            36,
            h - 66,
            "ДЕМО   •   УЧЕБНЫЕ ДАННЫЕ"
            if demo
            else "ОТЧЁТ ДЛЯ МАСТЕРА   /   ДВИГАТЕЛЬ",
            11,
            "#ff8793",
        )
        text(36, 24, "Код ошибки сам по себе не определяет причину неисправности.", 9)
        text(w - 60, 24, str(c.getPageNumber()), 9)
        return h - 118

    y = header()

    def line(value, size=11, accent=False):
        nonlocal y
        for part in str(value).splitlines():
            while pdfmetrics.stringWidth(part, "Body", size) > w - 76:
                n = 1
                while pdfmetrics.stringWidth(part[: n + 1], "Body", size) < w - 76:
                    n += 1
                split = part.rfind(" ", 0, n + 1)
                if split <= 0:
                    split = n
                draw(part[:split], size, accent)
                part = part[split:].lstrip()
            draw(part, size, accent)

    def draw(value, size, accent):
        nonlocal y
        if y < 55:
            c.showPage()
            y = header()
        text(36, y, value, size, "#ab1e37" if accent else "#202735")
        y -= size + 6

    line(f"{timestamp}    /    Записей: {len(rows)}", 13)
    if not demo and car:
        line(car)
    if not demo and vin:
        line("VIN   " + vin)
    if notes.strip():
        line("Заметки", 12, True)
        line(notes.strip())
    for row in rows:
        y -= 12
        if y < 150:
            c.showPage()
            y = header()
        for i, value in enumerate(detail(row)):
            line(value, 13 if i == 0 else 10, i == 0)
    c.save()
