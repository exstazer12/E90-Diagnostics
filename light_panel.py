"""A read-only snapshot and a separate on-screen light simulator."""

import tkinter as tk


import lighting as lights


class LightPanel:
    def open_lights(self):
        if self.opened("lights"):
            self.show_page("lights")
            return
        win = self.window("lights", "Свет  /  BMW E90", "840x620")

        self.light_info = self.info(win, "")
        bar = self.strip(win)
        self.read_lights = self.action(bar, "Обновить состояние", self.request_lights)
        self.action(bar, "Стоп", self.stop_preview)
        self.effect = tk.StringVar(win, value=lights.EFFECTS[0])
        self.manual = None
        tiles = self.strip(win)

        def select(name):
            self.effect.set(name)
            self.run_preview()

        for name in lights.EFFECTS:
            self.action(tiles, name, lambda n=name: select(n))
        self.diagram = tk.Canvas(win, bg="#11141b", height=365, highlightthickness=0)
        self.diagram.pack(fill="both", expand=True, padx=16, pady=8)
        self.diagram.bind("<Configure>", lambda _: self.render_lights())
        self.light_caption = self.info(win, "")
        self.info(
            win,
            "Эффекты работают только на экране. Программа не переключает свет автомобиля.",
        )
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
            header = "Без связи с автомобилем   /   Для идентификации FRM подключись в Windows."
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
            else "Нажми на лампу или выбери эффект. Прочерк означает отсутствие данных."
        )
        c = self.diagram
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 150 or h < 150:
            return

        def text(x, y, label, color="#e7eaf0", size=11, anchor="center"):
            return c.create_text(
                x, y, text=label, fill=color, font=("Arial", size), anchor=anchor
            )

        x = w * 0.228
        y = h / 2
        text(x, 17, "ПЕРЕД", "#98a3b6", 10)
        text(x, h - 16, "ЗАД", "#98a3b6", 10)

        def poly(points, fill, edge):
            c.create_polygon(
                *[v for a, b in points for v in (x + a, y + b * (h - 70) / 300)],
                fill=fill,
                outline=edge,
                width=2,
                smooth=True,
            )

        poly(
            [
                (-86, -132),
                (0, -158),
                (86, -132),
                (90, 85),
                (78, 145),
                (0, 150),
                (-78, 145),
                (-90, 85),
            ],
            "#252e3d",
            "#68778a",
        )
        poly(
            [(-74, -60), (0, -95), (74, -60), (60, 65), (0, 85), (-60, 65)],
            "#101620",
            "#48586e",
        )
        poly(
            [(-58, -25), (0, -40), (58, -25), (56, 44), (0, 53), (-56, 44)],
            "#293343",
            "#48586e",
        )
        text(x, y, "E90", "#aab4c3", 16)
        text(
            w * 0.48,
            24,
            "ПРЕДПРОСМОТР" if mode else "ВЫХОДЫ FRM",
            "#ffb550" if mode else "#a7b3c5",
            11,
            "w",
        )
        for side, xx in zip(lights.SIDES, (0.81, 0.93)):
            text(w * xx, 24, "Левый" if side == "LINKS" else "Правый", "#a7b3c5", 10)
        positions = [
            (55, -125),
            (32, -126),
            (68, -104),
            (52, -91),
            (79, -78),
            (79, 96),
            (55, 126),
            (30, 129),
        ]
        for i, (pattern, label) in enumerate(lights.OUTPUTS.items()):
            line = 51 + i * (h - 65) / 8
            c.create_line(w * 0.48, line - 3, w * 0.97, line - 3, fill="#30394a")
            text(w * 0.48, line + 13, label, anchor="w")
            for sign, side, xx in zip((-1, 1), lights.SIDES, (0.81, 0.93)):
                state = values.get(pattern.format(side))
                color = (
                    ("#ffad32" if i in (4, 5) else "#ff4957" if i == 6 else "#e3f6ff")
                    if state
                    else "#485468"
                )
                cell = text(
                    w * xx,
                    line + 13,
                    "—" if state is None else "Вкл" if state else "Выкл",
                    color if state else "#97a3b5",
                    10,
                )
                dx, dy = positions[i]
                a, b = x + sign * dx, y + dy * (h - 70) / 300
                if state:
                    c.create_oval(
                        a - 12, b - 12, a + 12, b + 12, outline=color, width=1
                    )
                lamp = c.create_oval(a - 8, b - 6, a + 8, b + 6, fill=color, outline="")

                for obj in (cell, lamp):
                    c.tag_bind(
                        obj,
                        "<Button-1>",
                        lambda _, name=pattern.format(side): self.toggle_lamp(name),
                    )
