"""A read-only snapshot and a separate on-screen light simulator."""

import tkinter as tk


import lighting as lights
from features import PALETTES, tk_photo
from PIL import Image


class LightPanel:
    def open_lights(self):
        if self.opened("lights"):
            self.show_page("lights")
            return
        win = self.window("lights", "Студия света", "")
        bar = self.strip(win)
        self.read_lights = self.action(bar, "Обновить FRM", self.request_lights)
        self.read_lights.pack_configure(side="right")
        self.light_info = self.label(bar, "", 11, "#a4adbb", bg="#101216")
        self.light_info.config(wraplength=470, justify="left")
        self.light_info.pack(side="left", padx=4)
        self.effect = tk.StringVar(win, value=lights.EFFECTS[0])
        self.manual = None
        self.diagram = tk.Canvas(win, highlightthickness=0)
        self.diagram.pack(fill="both", expand=True, padx=16, pady=8)
        # Register handlers once, even when animations rebuild every canvas item.
        self.light_actions = {}

        def handle(event):
            current = self.diagram.find_withtag("current")
            action = self.light_actions.get(current[0]) if current else None
            self.diagram.config(cursor="hand2" if action else "")
            if action and event.type == tk.EventType.ButtonPress:
                action()

        self.diagram.bind("<Motion>", handle)
        self.diagram.bind("<Button-1>", handle)
        self.diagram.bind("<Configure>", lambda _: self.render_lights())
        self.light_caption = self.info(win, "")
        self.effect_step = None
        self.effect_timer = None
        self.render_lights()
        if self.state == "Подключено":
            self.request_lights()

    def request_lights(self):
        if (
            self.state != "Подключено"
            or not self.controls
            or self.light_pending
            or self.scan_event
            or self.diag_busy
        ):
            return
        self.stop_preview()
        self.light_pending = True
        self.light_snapshot = None
        self.controls.put("lights")
        self.render_lights()

    def toggle_lamp(self, name):
        selected = set(self.manual or ())
        self.stop_preview()
        selected.symmetric_difference_update([name])
        self.manual = selected
        self.render_lights()

    def stop_preview(self):
        self.manual = None
        if getattr(self, "effect_timer", None) is not None:
            self.root.after_cancel(self.effect_timer)
        self.effect_timer = None
        self.effect_step = None
        self.render_lights()

    def run_preview(self):
        self.stop_preview()
        window = self.windows["lights"]

        def step(n=0):
            if not window.winfo_exists():
                return
            if n == 16:
                self.stop_preview()
                return
            self.effect_step = n
            self.render_lights()
            self.effect_timer = self.root.after(500, lambda: step(n + 1))

        step()

    def render_lights(self):
        if not self.opened("lights") or not hasattr(self, "diagram"):
            return
        snap = self.light_snapshot
        active = self.state == "Подключено"
        self.read_lights.config(
            state="normal"
            if active
            and not self.light_pending
            and not self.scan_event
            and not self.diag_busy
            else "disabled"
        )
        if self.light_pending:
            header = "Определяю блок света…"
        elif not active:
            header = "BMW E90   /   Эффекты только на экране"
        elif snap is None:
            header = "Нет ответа блока света. Проверь доступность группы D_KBM."
        else:
            header = "   •   ".join(
                filter(
                    None,
                    [
                        snap.generation,
                        snap.profile,
                        "" if self.settings["private"] else snap.part,
                        snap.stamp,
                    ],
                )
            )
        self.light_info.config(text=header)
        mode = self.effect_step is not None or self.manual is not None
        values = snap.outputs if snap and active else {}
        if mode:
            on = (
                self.manual
                if self.manual is not None
                else lights.preview(self.effect.get(), self.effect_step)
            )
            values = {
                p.format(side): p.format(side) in on
                for p in lights.OUTPUTS
                for side in lights.SIDES
            }
        self.light_caption.config(
            text="ДЕМО   •   "
            + ("Ручной выбор" if self.manual is not None else self.effect.get())
            if mode
            else snap.note
            if snap and active
            else "Нажми на лампу или выбери сцену. Эффекты работают только на экране."
        )
        c = self.diagram
        self.light_actions.clear()
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 300 or h < 280:
            return
        bg, panel, line, accent, ink, muted, card, selected = PALETTES[
            self.settings["theme"]
        ]
        c.configure(bg=bg)

        def rect(x, y, r, b, fill, radius=8, outline=""):
            d = min(radius, (b - y) / 2, (r - x) / 2)
            return c.create_polygon(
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
                fill=fill,
                outline=outline,
                smooth=True,
            )

        def txt(x, y, t, col=ink, size=12, anchor="w", bold=False):
            return c.create_text(
                x,
                y,
                text=t,
                fill=col,
                font=("Arial", size, "bold" if bold else "normal"),
                anchor=anchor,
            )

        def click(ids, fn):
            for item in ids:
                self.light_actions[item] = fn

        c.config(cursor="")
        split = int(w * 0.55)
        bottom = h - 123
        rect(1, 1, split, bottom, panel, 16, line)
        rect(split + 14, 1, w - 1, bottom, card, 16, line)
        for x in range(25, split - 5, 26):
            c.create_line(x, 5, x, bottom - 5, fill=card)
        for y in range(25, bottom - 5, 26):
            c.create_line(5, y, split - 5, y, fill=card)
        rect(18, 16, 58, 40, selected)
        txt(38, 28, "E90", accent, 10, "center", True)
        txt(
            split - 18,
            28,
            f"{sum(values.values())} из {len(values)} включено"
            if values
            else "Нет данных",
            muted,
            11,
            "e",
        )
        scale = (bottom - 70) / 460
        scale = min(scale, (split - 80) / 260)
        size = (int(260 * scale), int(460 * scale))
        if getattr(self, "plan_size", None) != size:
            self.plan_image = tk_photo(self.plan.resize(size, Image.Resampling.LANCZOS))
            self.plan_size = size
        ox = (split - size[0]) / 2
        oy = (bottom - size[1]) / 2 + 4
        c.create_image(ox, oy, image=self.plan_image, anchor="nw")
        txt(split / 2, bottom - 16, "Выбери лампу на схеме", muted, 11, "center")
        start = split + 32
        txt(start, 32, "Группы света", ink, 14, "w", True)
        click(
            [txt(w - 18, 32, "Выключить всё" if mode else "В демо", accent, 11, "e")],
            self.clear_screen,
        )
        coords = [
            (60, 40, 22, 12),
            (82, 34, 13, 10),
            (53, 57, 25, 6),
            (51, 85, 15, 9),
            (39, 65, 8, 18),
            (42, 402, 9, 20),
            (67, 425, 42, 12),
            (100, 429, 16, 9),
        ]
        if not self.settings.get("legacy"):
            coords = [
                (54, 34, 13, 10),
                (68, 23, 11, 9),
                (50, 48, 13, 5),
                (58, 64, 14, 7),
                (39, 45, 7, 13),
                (46, 421, 9, 15),
                (56, 428, 14, 10),
                (73, 435, 16, 6),
            ]
        for i, (pattern, label) in enumerate(lights.OUTPUTS.items()):
            dy = (bottom - 67) / 8
            y = 52 + (i + 0.5) * dy
            if i:
                c.create_line(start, y - dy / 2, w - 18, y - dy / 2, fill=line)
            txt(
                start,
                y,
                label,
                accent
                if any(values.get(pattern.format(s)) for s in lights.SIDES)
                else ink,
                12,
            )
            for k, side in enumerate(lights.SIDES):
                name = pattern.format(side)
                state = values.get(name)
                a, b, l, t = coords[i]
                x = ox + (260 - a if k else a) * scale
                z = oy + b * scale
                l, t = max(3, l * scale / 2), max(2, t * scale / 2)
                color = "#ff5362" if i == 6 else "#ffae43" if i in (4, 5) else "#eaffff"
                if state:
                    rect(
                        x - l - 2,
                        z - t - 2,
                        x + l + 2,
                        z + t + 2,
                        "#ac4650"
                        if i == 6
                        else "#996735"
                        if i in (4, 5)
                        else "#94b6bf",
                        4,
                    )
                lamp = rect(
                    x - l, z - t, x + l, z + t, color if state else "#273540", 3
                )
                dx = w - 69 + 35 * k
                d = min(12, dy * 0.4)
                box = rect(
                    dx - 13,
                    y - d,
                    dx + 13,
                    y + d,
                    selected if state else line,
                    6,
                    accent if state else "",
                )
                letter = txt(dx, y, "ЛП"[k], accent if state else muted, 11, "center")
                click([lamp, box, letter], lambda n=name: self.toggle_lamp(n))
        txt(1, bottom + 34, "Световые сцены", ink, 15, "w", True)
        running = self.effect_step is not None
        txt(
            202,
            bottom + 34,
            self.effect.get()
            if running
            else "Ручной режим"
            if mode
            else "Предпросмотр",
            muted,
            11,
        )
        if mode:
            click(
                [txt(w - 132, bottom + 34, "Сбросить", accent, 12, "e")],
                self.stop_preview,
            )
        click(
            [
                rect(w - 112, bottom + 17, w, bottom + 51, accent),
                txt(
                    w - 56,
                    bottom + 34,
                    "■  Стоп" if running else "▷  Запустить",
                    bg,
                    12,
                    "center",
                    True,
                ),
            ],
            self.stop_preview if running else self.run_preview,
        )
        for i, title in enumerate(lights.EFFECTS):
            width = (w - 36) / 5
            x = i * (width + 9)
            ids = [
                rect(
                    x + 1,
                    h - 60,
                    x + width - 1,
                    h - 1,
                    card,
                    10,
                    accent if running and self.effect.get() == title else line,
                ),
                txt(x + width / 2, h - 17, title, accent, 11, "center"),
            ]
            for j in range(8):
                pos = x + width * (0.12 + j * 0.096)
                phase = (self.effect_step or 0) if title == self.effect.get() else 0
                lit = (j - phase) % 8 in (
                    (0, 7),
                    (4, 5, 6, 7),
                    (0, 1, 2),
                    (5, 6, 7),
                    (3, 4),
                )[i]
                ids.append(
                    rect(
                        pos,
                        h - 44,
                        pos + width * 0.075,
                        h - 39,
                        accent if lit else selected,
                        2,
                    )
                )
            click(ids, lambda title=title: self.play_scene(title))

    def clear_screen(self):
        self.stop_preview()
        self.manual = set()
        self.render_lights()

    def play_scene(self, title):
        self.effect.set(title)
        self.run_preview()
