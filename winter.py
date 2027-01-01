import paint

"""Winter overview for the existing diagnostics session."""

from itertools import islice
import random
import time
import tkinter as tk
from PIL import Image, ImageDraw
from features import PALETTES, tk_photo
import telemetry as tm


class Winter:
    def layout(self):
        old = self.settings.get("legacy", False)
        self.brand.config(
            text="E90",
            font=("Arial", 26 if old else 17, "bold italic"),
            fg="#ff394b" if old else "white",
            bg=PALETTES[self.settings["theme"]][1] if old else "#1674f6",
            padx=0 if old else 7,
            pady=2 if old else 8,
        )
        self.wordmark.config(
            text="  DIAGNOSTICS" if old else "  Diagnostics",
            font=("Arial", 9 if old else 14, "bold"),
        )
        self.plan = self.plans[int(not old)]
        self.plan_size = None
        self.paint()
        self.render_lights()

    def overview(self):
        if self.settings.get("legacy"):
            self.classic_overview()
            return
        if not hasattr(self, "winter"):
            self.winter = WinterView(self)
        self.windows["overview"] = self.winter.canvas
        self.winter.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.show_page("overview")
        self.winter.draw()

    def set_style(self, old):
        if old == self.settings.get("legacy", False):
            return
        self.settings["legacy"] = old
        self.settings["theme"] = (
            self.settings.get("classic_theme", "Зелёная")
            if old
            else self.settings.get("winter_theme", "Зимняя")
        )
        if self.opened("overview"):
            win = self.windows.pop("overview")
            if isinstance(win, tk.Canvas):
                win.place_forget()
            else:
                win.destroy()
        self.garage.save()
        self.layout()
        self.plot()
        self.redraw_nodes()
        if old:
            self.show_page("body")
        else:
            self.overview()
        if hasattr(self, "native"):
            self.native.refresh()


class WinterView:
    def __init__(self, app):
        self.app = app
        self.canvas = c = tk.Canvas(app.workspace, highlightthickness=0)
        c.bind("<Configure>", lambda _: self.draw())
        c.bind("<Button-1>", self.press)
        c.bind("<Motion>", lambda e: c.config(cursor="hand2" if self.target(e) else ""))
        self.targets = []
        self.size = None
        self.dots = [
            (random.random(), random.random(), random.uniform(0.45, 1.8))
            for _ in range(100)
        ]
        self.last = 0
        self.tick()

    def target(self, e):
        return next(
            (fn for x, y, r, b, fn in self.targets if x <= e.x <= r and y <= e.y <= b),
            None,
        )

    def press(self, e):
        fn = self.target(e)
        if fn:
            fn()

    def tick(self):
        a = self.app
        active = (
            a.current_page == "overview"
            and not a.settings.get("legacy")
            and self.canvas.winfo_viewable()
        )
        snow = active and a.settings.get("snow", True)
        a.root.after(40 if snow else 250, self.tick)
        if not active:
            return
        now = time.monotonic()
        if now - self.last >= 1:
            self.draw()
            self.last = now
        if snow and self.size:
            c = self.canvas
            w, h = self.size
            c.delete("snow")
            for x, y, r in self.dots:
                px = 18 + (x * (w - 36) + now * (4 + r)) % (w - 36)
                py = 74 + (y * (h - 30) + now * (10 + 12 * r)) % (h - 30)
                c.create_oval(
                    px - r,
                    py - r,
                    px + r,
                    py + r,
                    fill="#ffffff",
                    outline="",
                    tags="snow",
                )
            c.tag_raise("snow", "landscape")

    def change(self, theme=False):
        a = self.app
        if theme:
            a.settings["winter_theme"] = a.settings["theme"] = (
                "Синяя" if a.settings["theme"] in ("Зимняя", "Светлая") else "Зимняя"
            )
            a.layout()
            a.plot()
        else:
            a.settings["snow"] = not a.settings.get("snow", True)
        a.garage.save()
        self.draw()

    def readings(self):
        a = self.app
        if a.state == "Демо" and a.diag_report and not a.live and not a.playback:
            t = int(time.monotonic() - a.demo_started) + 41
            return [tm.demo_values(i) for i in range(t - 40, t)]
        if a.live and (
            (a.state == "Подключено" and a.trip_source == "ecu")
            or (a.state == "Демо" and a.trip_source == "demo")
        ):
            return [p[1:] for p in islice(reversed(a.points), 41)][::-1]
        return []

    def draw(self):
        a, c = self.app, self.canvas
        w, h = c.winfo_width() - 28, c.winfo_height()
        if w < 350 or h < 340:
            return
        bg, panel, line, blue, ink, muted, card, select = PALETTES[a.settings["theme"]]
        c.configure(bg=bg)
        c.delete("all")
        self.targets = []

        def rect(x, y, r, b, color, rad=16, fn=None):
            if fn:
                self.targets.append((x, y, r, b, fn))
            d = min(rad, (b - y) / 2)
            c.create_polygon(
                x + d,
                y,
                r - d,
                y,
                r,
                y,
                r,
                y + d,
                r,
                b - d,
                r,
                b,
                r - d,
                b,
                x + d,
                b,
                x,
                b,
                x,
                b - d,
                x,
                y + d,
                x,
                y,
                fill=color,
                smooth=True,
                tags="front",
            )

        def text(x, y, value, size=13, color=ink, bold=False, anchor="w"):
            c.create_text(
                x,
                y,
                text=value,
                font=("Arial", size, "bold" if bold else "normal"),
                anchor=anchor,
                fill=color,
                tags="front",
            )

        text(15, 28, "Обзор", 26, ink, True)
        snow = a.settings.get("snow", True)
        for x, label, fn, on in [
            (w - 70, "❄", self.change, snow),
            (w - 24, "◐", lambda: self.change(True), False),
        ]:
            rect(x - 18, 9, x + 18, 45, blue if on else card, 18, fn)
            text(x, 27, label, 20, "#ffffff" if on else ink, False, "center")
        hh = min(int(w / 2.42), h - 320)
        if hh < 116:
            return
        if self.size != (w, hh):
            self.size = (w, hh)
            im = a.landscape.resize(self.size, Image.Resampling.LANCZOS)
            mask = Image.new("L", self.size)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, w - 1, hh - 1), radius=24, fill=255
            )
            im.putalpha(mask)
            self.image = tk_photo(im)
            shade = Image.new("RGBA", self.size)
            draw = ImageDraw.Draw(shade)
            for lens in (
                [(824, 449), (860, 455), (864, 497), (812, 490), (816, 465)],
                [
                    (1096, 498),
                    (1120, 453),
                    (1240, 443),
                    (1279, 447),
                    (1260, 475),
                    (1227, 490),
                ],
            ):
                draw.polygon(
                    [(x * w / 1942, y * hh / 809) for x, y in lens],
                    fill=(9, 25, 44, 173),
                )
            self.shade = tk_photo(shade)
        c.create_image(14, 58, image=self.image, anchor="nw", tags="landscape")
        if not a.cable_present:
            c.create_image(14, 58, image=self.shade, anchor="nw", tags="landscape")
        x = 14 + w * 0.044
        y = 58 + hh * 0.49
        dark = "#102440"
        demo = a.state == "Демо"
        online = a.state == "Подключено"
        text(
            x,
            y - hh * 0.23,
            "ДЕМО  /  УЧЕБНЫЙ АВТОМОБИЛЬ" if demo else "BMW   /   3 СЕРИЯ",
            11,
            dark,
            True,
        )
        model, engine = paint.spec_labels(
            paint.vehicle_spec(a.settings, a.car_key(), demo)
        )
        text(x, y - hh * 0.065, model, min(46, hh // 6), dark, True)
        label = (
            a.paint_label.cget("text")
            if online
            else "Учебные показания"
            if demo
            else "Нет подключения"
        )
        text(x, y + hh * 0.066, engine or label, 13, dark)
        self.targets.append((x + w * 0.37, 58, w + 14, 58 + hh, a.preferences))

        def action():
            if a.controls and a.state != "Подключено":
                a.show_page("body")
                return
            if not demo and not online:
                if a.controls:
                    return
                a.show_page("body")
                self.draw()
            else:
                a.show_page("body")
                if online:
                    a.start_diagnostics()

        title = (
            "К ошибкам  →" if demo else "Прочитать ошибки" if online else "Диагностика  →"
        )
        if a.controls and not online:
            title = "Диагностика  →"
        rect(x, y + hh * 0.16, x + 178, y + hh * 0.16 + 40, "#096efa", 20, action)
        text(x + 89, y + hh * 0.16 + 20, title, 13, "white", True, "center")
        y = hh + 89
        text(15, y, "Показания двигателя", 18, ink, True)
        text(w + 12, y, "Все приборы   ›", 13, blue, True, "e")
        self.targets.append((w - 120, y - 20, w + 14, y + 20, a.dashboard))
        rows = self.readings()

        def metric(name):
            a.dashboard()
            a.axes[0][0].set(name)
            a.plot()

        width = (w - 26) / 3
        top = y + 26
        base = h - 88
        for i, name in enumerate(tm.SENSORS):
            x = 14 + i * (width + 13)
            color = ("#2288ff", "#e87e26", "#0bae93")[i]
            rect(x, top, x + width, base, card, 20, lambda n=name: metric(n))
            text(x + 18, top + 24, "●", 14, color)
            text(x + 37, top + 24, name, 13, muted, True)
            v = rows[-1][i] if rows else None
            value = "—" if v is None else f"{v:g} {tm.SENSORS[name][2]}"
            text(x + 18, top + 57, value, 21, ink, True)
            vals = [r[i] for r in rows if r[i] is not None]
            if len(vals) > 1:
                lo, hi = min(vals), max(vals)
                pts = []
                for k, r in enumerate(rows):
                    if r[i] is not None:
                        pts.extend(
                            (
                                x + 10 + (width - 20) * k / (len(rows) - 1),
                                base
                                - 16
                                - (r[i] - lo)
                                / max(0.001, hi - lo)
                                * min(48, base - top - 90),
                            )
                        )
                    if r[i] is None or k == len(rows) - 1:
                        if len(pts) >= 4:
                            c.create_line(*pts, fill=color, width=2, smooth=True)
                        pts = []
            elif not rows:
                text(
                    x + 18,
                    base - 22,
                    "К приборам  ›" if online else "Нет данных",
                    11,
                    muted,
                )
        rect(14, h - 72, w + 14, h - 5, card, 18, lambda: a.show_page("body"))
        text(35, h - 47, "Диагностика двигателя", 14, ink, True)
        text(35, h - 25, a.diag_message[:86], 11, muted)
        text(w - 6, h - 40, "›", 21, blue, True, "e")
