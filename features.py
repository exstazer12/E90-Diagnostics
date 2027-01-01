import paint as bodypaint
import csv
import os
import re
import sys
import time
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps

import handbook
import telemetry as tm
from ediabas_client import fault_code
from garage import Garage


def tk_photo(image):
    from io import BytesIO

    buf = BytesIO()
    image.save(buf, format="PNG")
    return tk.PhotoImage(data=buf.getvalue(), format="png")


PALETTES = {
    "Зимняя": (
        "#edf3fc",
        "#e0ebfb",
        "#d3e2f6",
        "#096efa",
        "#14243d",
        "#516785",
        "#fefeff",
        "#f8fbff",
    ),
    "Зелёная": (
        "#0b0e11",
        "#101417",
        "#20292f",
        "#51e6a3",
        "#edf1f3",
        "#8b9b9f",
        "#141a1e",
        "#182b27",
    ),
    "Синяя": (
        "#0c1320",
        "#162236",
        "#253954",
        "#66baff",
        "#eff6ff",
        "#a3bad7",
        "#111c2c",
        "#254e87",
    ),
    "Фиолетовая": (
        "#150f20",
        "#221b31",
        "#372c48",
        "#c59afa",
        "#fcf6ff",
        "#beadce",
        "#1b1426",
        "#543579",
    ),
    "Красная": (
        "#101216",
        "#1b1e24",
        "#30343d",
        "#ef4355",
        "#f4f5f7",
        "#a4adbb",
        "#111419",
        "#71313a",
    ),
    "Янтарная": (
        "#14110e",
        "#221c16",
        "#443628",
        "#e9942c",
        "#fff7ea",
        "#dabb94",
        "#17110b",
        "#7b4316",
    ),
    "Светлая": (
        "#eef1f5",
        "#ffffff",
        "#d7dfe9",
        "#b2243d",
        "#182330",
        "#46596d",
        "#f6f7fa",
        "#efc4cc",
    ),
}
BG, PANEL, LINE, RED, WHITE, MUTED, INPUT, SELECT = PALETTES["Красная"]


class Features:
    def init_features(self):
        self.garage = (
            Garage() if "--self-test" not in sys.argv else Garage(Path(os.devnull))
        )
        self.settings = self.garage.data
        if "legacy" not in self.settings:
            self.settings["classic_theme"] = self.settings["theme"]
            self.settings.update(legacy=False, theme="Зимняя")
        self.windows = {}
        self.scenario = tm.SCENARIOS[0]
        self.vehicle = None
        self.report_time = ""
        self.scan_event = None
        self.nodes = {}
        self.live = False
        self.playback = None
        self.points = deque(maxlen=86400)
        self.trip_source = ""
        self.play_idx = 0
        self.pending_frame = None
        self.listen_started = None
        self.demo_job = None
        self.frame_msg = ""

    def window(self, key, title, size):
        old = self.windows.get(key)
        if old and old.winfo_exists():
            old.destroy()
        if key in ("details", "pdf"):
            win = self.windows[key] = tk.Toplevel(self.root)
            win.title("E90  /  " + title)
            win.geometry(size)
        else:
            win = self.windows[key] = tk.Frame(self.workspace)
            win.place(x=0, y=0, relwidth=1, relheight=1)
            self.show_page(key)
        win.config(bg=BG)
        self.label(win, title, 25, WHITE, True, BG).pack(
            anchor="w", padx=16, pady=(14, 8)
        )
        win.after_idle(lambda: self.paint(win))
        return win

    def show_page(self, key):
        self.current_page = key
        page = self.windows[key]
        tk.Misc.lift(page)
        if (
            key != "body"
            and not self.settings.get("legacy")
            and self.root.winfo_viewable()
        ):
            # Keep the controls alive while revealing the selected page.
            start = time.monotonic()

            def slide():
                if self.current_page != key or not page.winfo_exists():
                    return
                t = min(1, (time.monotonic() - start) / 0.22)
                page.place_configure(y=round(11 * (1 - t) ** 3))
                if t < 1:
                    self.root.after(16, slide)

            slide()
        for name, button in self.nav.items():
            button.action_accent = name == key
            self.paint(button)

    def opened(self, key):
        return key in self.windows and self.windows[key].winfo_exists()

    def strip(self, parent):
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", padx=12, pady=4)
        return bar

    def action(self, bar, text, fn):
        b = self.themed_button(bar, text, fn, padx=10, pady=7, font=("Arial", 11))
        b.pack(side="left", padx=3)
        return b

    def info(self, parent, text):
        label = self.label(parent, text, 11, MUTED, bg=BG)
        label.config(justify="left", wraplength=630)
        label.pack(fill="x", padx=16, pady=5)
        return label

    def paint(self, widget=None):
        widget = widget or self.root
        palette = PALETTES.get(self.settings["theme"], PALETTES["Красная"])
        for w in widget.winfo_children():
            self.paint(w)
        w = widget
        if isinstance(w, (tk.Menu, ttk.Widget)):
            return
        opts = {}
        for attr in (
            "background",
            "foreground",
            "highlightbackground",
            "selectbackground",
            "selectforeground",
            "insertbackground",
        ):
            if attr not in w.keys():
                continue
            old = str(w.cget(attr))
            for colors in PALETTES.values():
                if old in colors:
                    opts[attr] = palette[colors.index(old)]
                    break
        if getattr(w, "is_action", False):
            opts["font"] = (
                "Arial",
                14 if self.settings["large"] else 11,
                "bold" if self.settings["large"] else "normal",
            )
            opts["pady"] = 10 if self.settings["large"] else 7
            opts["disabledforeground"] = palette[5]
            opts["background"] = palette[3 if w.action_accent else 2]
            opts["foreground"] = palette[4]
            if w.action_accent:
                opts["foreground"] = (
                    "#ffffff"
                    if self.settings["theme"] in ("Светлая", "Зимняя")
                    else "#101216"
                )
        if getattr(w, "nav", False):
            opts.update(
                background=palette[7 if w.action_accent else 1],
                foreground=palette[
                    3 if w.action_accent or self.settings.get("legacy") else 4
                ],
                highlightbackground=palette[
                    (3 if self.settings.get("legacy") else 7) if w.action_accent else 1
                ],
                pady=12,
                font=("Arial", 15 if self.settings["large"] else 13),
            )
        if opts:
            w.config(**opts)

    def preferences(self):
        win = self.window("preferences", "Настройки", "485x365")
        def mode():
            if self.live or self.playback or self.scan_event or self.controls is not None or self.diag_busy:
                return
            self.demo()
            switch_mode.configure(text="Демо-режим · "+("включён" if self.state=="Демо" else "выключен"))
        switch_mode=ttk.Button(win,text="Демо-режим · "+("включён" if self.state=="Демо" else "выключен"),command=mode)
        switch_mode.pack(fill="x",padx=12,pady=4)
        legacy = tk.BooleanVar(win, value=self.settings.get("legacy", False))
        snow = tk.BooleanVar(win, value=self.settings.get("snow", True))
        controls = self.strip(win)
        self.old_switch = ttk.Checkbutton(
            controls, text="Старый интерфейс", variable=legacy
        )
        self.old_switch.pack(side="left", padx=5)
        ttk.Checkbutton(controls, text="Снег на зимнем обзоре", variable=snow).pack(
            side="left", padx=8
        )
        self.info(win, "Тема приложения • сохраняется сразу")
        theme = tk.StringVar(win, value=self.settings["theme"])
        switch = ttk.Combobox(
            self.strip(win), textvariable=theme, values=list(PALETTES), state="readonly"
        )
        switch.pack(side="left")

        def select_theme(_):
            self.settings["theme"] = theme.get()
            self.settings[
                "classic_theme" if self.settings["legacy"] else "winter_theme"
            ] = theme.get()
            self.paint()
            self.render_lights()
            self.redraw_nodes()
            self.plot()
            self.garage.save()

        switch.bind("<<ComboboxSelected>>", select_theme)
        self.theme_switch = switch
        large = tk.BooleanVar(win, value=self.settings["large"])
        private = tk.BooleanVar(win, value=self.settings["private"])
        for label, var in [
            ("Гаражный режим • крупные кнопки", large),
            ("Скрыть идентификаторы для скриншотов", private),
        ]:
            ttk.Checkbutton(self.strip(win), text=label, variable=var).pack(anchor="w")

        key = self.car_key()
        demo = self.state == "Демо"
        self.info(
            win,
            "Цвет E90 • "
            + (
                "учебный автомобиль"
                if demo
                else "сохранится для текущего VIN"
                if key
                else "подключи машину с полным VIN"
            ),
        )
        color = tk.StringVar(
            win,
            value=self.settings.get("demo_paint", "Красный")
            if demo
            else self.settings.get("paint_by_vin", {}).get(key, "Авто"),
        )
        options = bodypaint.NAMES if demo else ("Авто", *bodypaint.NAMES)
        ttk.Combobox(
            self.strip(win),
            textvariable=color,
            values=options,
            state="readonly" if demo or key else "disabled",
        ).pack(side="left")
        self.info(
            win,
            "Авто использует код краски из FRM. Иллюстрация передаёт примерный оттенок.",
        )

        spec = bodypaint.vehicle_spec(self.settings, key, demo)
        fields = []
        if demo or key:
            self.info(win, "Модель • объём (л) • мощность (л. с.) • топливо")
            line = self.strip(win)
            for attr in ("model", "volume", "power", "fuel"):
                v = tk.StringVar(win, value=spec.get(attr, ""))
                fields.append(v)
                widget = (
                    ttk.Combobox(
                        line,
                        textvariable=v,
                        values=["", "Бензин", "Дизель", "Другое"],
                        width=12,
                        state="readonly",
                    )
                    if attr == "fuel"
                    else ttk.Entry(line, textvariable=v, width=12)
                )
                widget.pack(side="left", padx=3)

        def apply():
            if fields and (
                (demo and self.state == "Демо") or (key and key == self.car_key())
            ):
                try:
                    bodypaint.save_spec(
                        self.settings, key, demo, *[v.get() for v in fields]
                    )
                except ValueError as exc:
                    messagebox.showerror("Профиль", str(exc), parent=self.root)
                    return
            if demo and self.state == "Демо":
                self.settings["demo_paint"] = color.get()
            elif key and key == self.car_key():
                saved = self.settings.setdefault("paint_by_vin", {})
                if color.get() == "Авто":
                    saved.pop(key, None)
                elif color.get() in bodypaint.NAMES:
                    saved[key] = color.get()
            self.update_car()
            self.settings.update(
                theme=theme.get(),
                large=large.get(),
                private=private.get(),
                snow=snow.get(),
            )
            self.garage.save()
            for page in ("garage", "pdf", "details"):
                if self.opened(page):
                    self.windows[page].destroy()
            if private.get() and "/dev/" in self.usb.cget("text"):
                self.usb.config(text="USB • последовательный порт найден")
            self.display_identity()
            self.render_lights()
            self.redraw_nodes()
            self.root.minsize(1120, 760) if large.get() else self.root.minsize(900, 660)
            self.paint()
            win.destroy()
            if legacy.get() != self.settings.get("legacy"):
                self.set_style(legacy.get())
            elif legacy.get():
                self.show_page("body")
            else:
                self.overview()

        self.apply_settings = self.action(self.strip(win), "Применить", apply)

    def display_identity(self):
        if not self.vehicle or self.state != "Подключено":
            self.identity.config(text="VIN  —     •     Серийный номер ЭБУ  —")
        elif self.settings["private"]:
            self.identity.config(text="Идентификаторы скрыты")
            self.fault_detail.config(text="Номер детали скрыт")
        else:
            vin, serial, part = self.vehicle
            self.identity.config(
                text=f"VIN  {vin}     •     Серийный номер ЭБУ  {serial}"
            )
            self.fault_detail.config(text=f"Номер детали BMW  {part}")

    def garage_page(self):
        if self.settings["private"]:
            messagebox.showinfo(
                "Мой гараж",
                "Сначала выключи скрытие идентификаторов.",
                parent=self.root,
            )
            return
        win = self.window("garage", "Мой гараж", "690x605")
        self.info(
            win,
            "Профиль выбирается вручную. История сохраняется только на этом компьютере.",
        )
        cars = self.settings["cars"]
        name = tk.StringVar(win, value=self.settings["active"])
        km = tk.StringVar(win)
        path = tk.StringVar(win)
        box = ttk.Combobox(
            self.strip(win), textvariable=name, values=list(cars), width=36
        )
        box.pack(side="left")
        self.info(win, "Выбери машину или введи новое название. Пробег в км")
        ttk.Entry(self.strip(win), textvariable=km).pack(side="left")
        bar = self.strip(win)
        photo = self.label(win, "Фото не выбрано", 11, MUTED, bg=BG)
        photo.pack(pady=5)
        self.info(win, "Последние проверки двигателя")
        history = tk.Listbox(win, bg=INPUT, fg=WHITE, height=6, relief="flat")
        history.pack(fill="both", expand=True, padx=16, pady=8)

        def preview():
            photo.config(image="", text="Фото не выбрано")
            if not path.get():
                return
            try:
                with Image.open(path.get()) as img:
                    thumb = ImageOps.exif_transpose(img)
                    thumb.thumbnail((500, 145))
                    photo.img = tk_photo(thumb)
                photo.config(image=photo.img, text="")
            except (OSError, ValueError, Image.DecompressionBombError):
                photo.config(text="Не удалось открыть фото")

        def load(*_):
            car = cars.get(name.get(), {})
            km.set(car.get("km", ""))
            path.set(car.get("photo", ""))
            preview()
            history.delete(0, "end")
            for stamp, mileage, codes in car.get("history", []):
                history.insert(
                    "end",
                    f"{stamp}  •  {mileage or '—'} км  •  {', '.join(codes) or 'Ошибок нет'}",
                )

        def select():
            file = filedialog.askopenfilename(
                parent=win, filetypes=[("Фото", "*.png *.jpg *.jpeg")]
            )
            if file:
                path.set(file)
                preview()

        def save():
            try:
                self.garage.store(name.get(), km.get().strip(), path.get())
            except (OSError, ValueError) as err:
                messagebox.showerror("Мой гараж", str(err), parent=win)
                return
            self.garage_page()

        def archive():
            if (
                self.state != "Подключено"
                or not self.diag_report
                or not name.get()
                or name.get() != self.settings["active"]
            ):
                messagebox.showinfo(
                    "История",
                    "Сохрани профиль и прочитай ошибки автомобиля.",
                    parent=win,
                )
                return
            self.garage.remember(
                self.report_time, [fault_code(r) or "?" for r in self.fault_items]
            )
            load()

        box.bind("<<ComboboxSelected>>", load)
        self.action(bar, "Новое авто", lambda: (name.set(""), load()))
        self.action(bar, "Фото", select)
        self.action(bar, "Сохранить профиль", save)
        self.action(bar, "Добавить проверку", archive)
        load()

    def guide(self, row=None):
        win = self.window("guide", "Справочник OBD-II", "730x540")
        self.info(
            win, "Поиск по коду или описанию. Например, P0301, смесь или цилиндр."
        )
        query = tk.StringVar(win)
        entry = ttk.Entry(win, textvariable=query, font=("Arial", 14))
        entry.pack(fill="x", padx=16, pady=8)
        entry.focus_set()
        summary = self.info(win, "")
        self.info(
            win,
            "Источник • стандарт SAE J2012, общие коды OBD-II. Код описывает наблюдение блока и сам по себе не доказывает поломку детали.",
        )
        results = tk.Listbox(
            win,
            bg=INPUT,
            fg=WHITE,
            font=("Arial", 12),
            selectbackground=SELECT,
            relief="flat",
        )
        results.pack(fill="both", expand=True, padx=16, pady=10)

        def search(*_):
            matches = handbook.search(query.get())
            results.delete(0, "end")
            for key, value in matches:
                results.insert("end", key + "    " + value)
            summary.config(
                text=f"Найдено: {len(matches)} из {len(handbook.CODES)}"
                if matches
                else "Нет в справочнике. Для кодов BMW сверяйся с данными ЭБУ."
            )

        query.trace_add("write", search)
        if row is None:
            row = self.selected_row()
        query.set(handbook.generic(row) if row else "")
        entry.selection_range(0, "end")

    def selected_row(self):
        sel = self.fault_list.curselection()
        return (
            self.fault_items[sel[0]] if sel and sel[0] < len(self.fault_items) else None
        )

    def details(self):
        row = self.selected_row()
        if not row:
            return
        win = self.window("details", "Карточка ошибки", "680x500")
        self.info(
            win,
            "ДЕМО • учебный стоп-кадр"
            if self.state == "Демо"
            else "Данные блока двигателя",
        )
        bar = self.strip(win)

        def show_guide():
            win.destroy()
            self.guide(row)

        self.action(bar, "Справочник", show_guide)
        self.action(bar, "Искать онлайн", lambda: self.search_fault(fault_code(row)))
        if self.state == "Подключено":

            def request():
                if self.controls and not self.diag_busy and self.pending_frame is None:
                    self.pending_frame = row
                    self.frame_msg = "Читаю стоп-кадр…"
                    self.controls.put(("frame", row.copy()))
                    self.fill_details()

            self.action(bar, "Запросить стоп-кадр", request)
        self.detail_text = tk.Text(
            win,
            bg=INPUT,
            fg=WHITE,
            relief="flat",
            wrap="word",
            font=("Arial", 13),
            padx=14,
            pady=12,
        )
        self.detail_text.pack(fill="both", expand=True, padx=16, pady=10)
        self.detail_row = row
        self.frame_msg = ""
        self.fill_details()

    def fill_details(self):
        if not self.opened("details"):
            return
        box = self.detail_text
        box.config(state="normal")
        box.delete("1.0", "end")
        box.insert(
            "end",
            "\n\n".join(handbook.detail(self.detail_row)) + "\n\n" + self.frame_msg,
        )
        box.config(state="disabled")

    def report_dialog(self):
        if not self.diag_report:
            return
        from report_pdf import save_report

        win = self.window("pdf", "Отчёт для мастера", "560x400")
        demo = self.state == "Демо"
        report = self.diag_report
        vin = self.vehicle[0] if self.vehicle and not self.settings["private"] else ""
        include = tk.BooleanVar(win, value=False)
        self.info(
            win,
            ("ДЕМО • учебные данные" if demo else "Двигатель • " + self.report_time)
            + f"   /   Записей: {len(self.fault_items)}",
        )
        if not demo and re.fullmatch("[A-HJ-NPR-Z0-9]{17}", vin):
            ttk.Checkbutton(
                self.strip(win), text="Включить VIN", variable=include
            ).pack(anchor="w")
        self.info(
            win,
            "Заметки для мастера. Для добавления стоп-кадра сначала запроси его в карточке кода.",
        )
        notes = tk.Text(
            win,
            bg=INPUT,
            fg=WHITE,
            insertbackground=WHITE,
            height=6,
            wrap="word",
            padx=8,
            pady=6,
        )
        notes.pack(fill="x", padx=16, pady=8)

        def save():
            path = filedialog.asksaveasfilename(
                parent=win,
                defaultextension=".pdf",
                initialfile="E90-" + time.strftime("%Y%m%d-%H%M") + ".pdf",
            )
            if not path or report is not self.diag_report:
                return
            try:
                save_report(
                    path,
                    report["faults"],
                    self.report_time,
                    demo,
                    notes.get("1.0", "end").strip(),
                    vin if include.get() else "",
                )
            except (OSError, ValueError) as exc:
                messagebox.showerror("PDF", str(exc), parent=win)
                return
            win.destroy()

        self.action(self.strip(win), "Сохранить PDF", save)

    def set_scenario(self, name):
        if self.controls:
            return
        self.reset("Демо", "Учебный сценарий • " + name)
        self.demo_started = time.monotonic()
        self.scenario = name
        self.report_time = time.strftime("%d.%m.%Y %H:%M")
        self.diag_report = tm.demo_rows(name)
        if self.diag_report is None:
            self.diag_message = (
                "ДЕМО • ЭБУ не ответил. Проверь подключение адаптера и зажигание."
            )
        self.refresh()

    def map_window(self):
        win = self.window("map", "Карта блоков", "850x590")
        self.map_info = self.info(win, "")
        bar = self.strip(win)
        self.scan_button = self.action(bar, "Опросить блоки", self.start_map)
        self.stop_button = self.action(bar, "Остановить", self.stop_map)
        self.map_status = self.info(win, "")
        grid = tk.Frame(win, bg=BG)
        grid.pack(fill="both", expand=True, padx=12, pady=8)
        self.tiles = {}
        for i, (name, title) in enumerate(tm.MODULES.items()):
            grid.columnconfigure(i % 2, weight=1, uniform="nodes")
            grid.rowconfigure(i // 2, weight=1)
            tile = self.panel(grid)
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)
            self.label(tile, title, 13, WHITE, True).pack(
                anchor="w", padx=12, pady=(8, 4)
            )
            self.tiles[name] = self.label(tile, "", 11, MUTED)
            self.tiles[name].config(wraplength=350, justify="left")
            self.tiles[name].pack(anchor="w", padx=12)
        self.redraw_nodes()

    def redraw_nodes(self):
        self.render_lights()
        self.update_diagnostics_buttons()
        self.sync_start_button()
        if not self.opened("map"):
            return
        demo = self.state == "Демо"
        self.map_info.config(
            text="ДЕМО  •  " + self.scenario
            if demo
            else "Опрос шести групп EDIABAS. Нет ответа также при отсутствии профиля или блока."
        )
        self.map_status.config(
            text=f"Проверено {len(self.nodes)} из {len(tm.MODULES)}"
            + ("   •   идёт опрос" if self.scan_event else "")
        )
        self.scan_button.config(
            state="normal"
            if self.state in ("Подключено", "Демо")
            and not self.diag_busy
            and not self.scan_event
            and not self.live
            else "disabled"
        )
        self.stop_button.config(state="normal" if self.scan_event else "disabled")
        for key, tile in self.tiles.items():
            text = "○  Не опрошен"
            if key in self.nodes:
                node = self.nodes[key]
                if node is None:
                    text = "●  Нет ответа или недоступен профиль"
                else:
                    fields, codes = node
                    text = "●  Ответил   /   " + (
                        "Память не прочитана"
                        if codes is None
                        else ", ".join(codes) or "Ошибок нет"
                    )
                    text += "\n" + (
                        "Данные скрыты"
                        if self.settings["private"]
                        else "   •   ".join(fields) or "Нет данных паспорта"
                    )
            tile.config(
                text=text,
                fg=RED
                if text.startswith("●  Нет")
                else MUTED
                if key not in self.nodes
                else WHITE,
            )
        self.paint(self.windows["map"])

    def stop_map(self):
        if self.scan_event:
            self.scan_event.set()
            if self.state == "Демо":
                self.scan_event = None
                self.redraw_nodes()

    def start_map(self):
        if self.scan_event or self.live or self.diag_busy:
            return
        import threading

        self.nodes = {}
        token = self.scan_event = threading.Event()
        if self.state == "Демо":

            def step(i=0):
                if self.scan_event is not token:
                    return
                if token.is_set() or i == len(tm.MODULES):
                    self.scan_event = None
                else:
                    key = list(tm.MODULES)[i]
                    codes = (
                        [fault_code(row) for row in self.fault_items] if i == 0 else []
                    )
                    self.nodes[key] = (
                        None
                        if i == 0 and self.diag_report is None
                        else (["ДЕМО  •  HW 02  •  ПО 1.0"], codes)
                    )
                    self.root.after(2100 if i < len(tm.MODULES)-1 else 350, lambda: step(i + 1))
                self.redraw_nodes()

            self.root.after(2100, step)
        elif self.controls and self.state == "Подключено":
            self.controls.put(("scan", token))
        else:
            self.scan_event = None
        self.redraw_nodes()

    def dashboard(self):
        if self.opened("live"):
            self.show_page("live")
            self.plot()
            return
        win = self.window("live", "Параметры двигателя", "900x650")

        self.live_info = self.info(win, "")
        bar = self.strip(win)
        self.start_button = self.action(bar, "Начать замер", self.begin_live)
        self.action(bar, "Стоп", self.stop_live)
        self.action(bar, "Сохранить CSV", self.export_trip)
        self.action(bar, "Воспроизвести", self.replay)
        self.action(bar, "Прогрев", self.warmup)
        self.metrics = []
        bar = self.strip(win)
        for key in tm.SENSORS:
            card = self.panel(bar)
            card.pack(side="left", expand=True, fill="both", padx=4)
            self.label(card, key, 11, MUTED).pack(anchor="w", padx=12, pady=(8, 0))
            value = self.label(card, "—", 20, WHITE, True)
            value.pack(anchor="w", padx=12, pady=(4, 10))
            self.metrics.append(value)
        self.axes = []
        for key in list(tm.SENSORS)[:2]:
            choice = ttk.Combobox(
                self.strip(win), state="readonly", values=list(tm.SENSORS)
            )
            choice.set(key)
            choice.pack(side="left")
            choice.bind("<<ComboboxSelected>>", lambda _: self.plot())
            chart = tk.Canvas(win, bg=INPUT, highlightthickness=0, height=124)
            chart.pack(fill="both", expand=True, padx=16, pady=3)
            chart.bind("<Configure>", lambda _: self.plot())
            self.axes.append((choice, chart))
        self.warm_info = self.info(win, "")
        self.plot()

    def warmup(self):
        self.axes[0][0].set("Температура")
        self.axes[1][0].set("Обороты")
        self.plot()

    def begin_live(self):
        if (
            self.state not in ("Демо", "Подключено")
            or self.live
            or self.scan_event
            or self.playback
        ):
            return
        if self.state == "Демо" and not self.diag_report:
            return
        if self.points and not messagebox.askyesno(
            "Новый замер",
            "Заменить текущую запись? Сохрани её в CSV, если она нужна.",
            parent=self.windows["live"],
            default="no",
        ):
            return
        self.points.clear()
        self.live = True
        self.trip_source = "demo" if self.state == "Демо" else "ecu"
        self.listen_started = time.monotonic()
        if self.state == "Демо":

            def step():
                if not self.live or self.state != "Демо":
                    return
                t = time.monotonic() - self.listen_started
                self.add_point(tm.demo_values(t))
                self.demo_job = self.root.after(1000, step)

            step()
        else:
            self.controls.put("live")
        self.redraw_nodes()
        self.plot()

    def stop_live(self):
        if self.demo_job:
            self.root.after_cancel(self.demo_job)
            self.demo_job = None
        if self.controls and self.live:
            self.controls.put("pause")
        self.live = False
        self.playback = None
        self.redraw_nodes()
        self.plot()

    def add_point(self, values):
        if not self.live:
            return
        self.points.append((time.monotonic() - self.listen_started, *values))
        if len(self.points) >= self.points.maxlen:
            self.stop_live()
        self.plot()

    def export_trip(self):
        if not self.points:
            messagebox.showinfo(
                "Запись", "Сначала начни замер.", parent=self.windows["live"]
            )
            return
        path = filedialog.asksaveasfilename(
            parent=self.windows["live"],
            initialfile=f"E90-{self.trip_source}-"
            + time.strftime("%Y%m%d-%H%M%S")
            + ".csv",
            defaultextension=".csv",
        )
        if not path:
            return
        try:
            tm.save_trip(path, self.points, self.trip_source)
        except OSError as exc:
            messagebox.showerror("Запись", str(exc), parent=self.windows["live"])

    def replay(self):
        if self.live or self.playback:
            return
        path = filedialog.askopenfilename(
            parent=self.windows["live"], filetypes=[("Запись E90", "*.csv")]
        )
        if not path:
            return
        try:
            rows, source = tm.load_trip(path)
        except (ValueError, OSError, csv.Error) as exc:
            messagebox.showerror(
                "Не удалось прочитать запись", str(exc), parent=self.windows["live"]
            )
            return
        if (source=="demo") != (self.state=="Демо"):
            messagebox.showinfo("Запись", "Файл относится к другому режиму. Переключи режим в настройках.", parent=self.windows["live"])
            return
        if self.points and not messagebox.askyesno(
            "Воспроизведение",
            "Заменить текущие показания записью из файла?",
            parent=self.windows["live"],
            default="no",
        ):
            return
        self.points.clear()
        self.trip_source = source
        self.playback = rows
        self.play_idx = 0
        start = time.monotonic() - rows[0][0]

        def step():
            if self.playback is not rows:
                return
            while (
                self.play_idx < len(rows)
                and rows[self.play_idx][0] <= time.monotonic() - start
            ):
                self.points.append(rows[self.play_idx])
                self.play_idx += 1
            if self.play_idx == len(rows):
                self.playback = None
            else:
                self.root.after(150, step)
            self.plot()

        step()

    def sync_start_button(self):
        if not self.opened("live"):
            return
        ready = self.state == "Подключено" or self.state == "Демо" and self.diag_report
        self.start_button.config(
            state="normal"
            if ready and not self.live and not self.playback and not self.scan_event
            else "disabled"
        )

    def plot(self):
        if not self.opened("live") or not hasattr(self, "axes"):
            return
        names = list(tm.SENSORS)
        colors = PALETTES[self.settings["theme"]]
        source = {
            "demo": "ДЕМО • учебные данные",
            "ecu": "Запись ЭБУ",
            "": "Нет измерений",
        }[self.trip_source]
        mode = (
            "Воспроизведение"
            if self.playback
            else "Идёт запись"
            if self.live
            else "Остановлено"
        )
        if (
            not self.live
            and not self.playback
            and self.state == "Демо"
            and not self.diag_report
        ):
            mode = "ДЕМО • ЭБУ не отвечает"
        if self.live and self.trip_source == "ecu":
            source = "ЭБУ • текущий замер"
        self.live_info.config(
            text=f"{source}    /    {mode}    /    Точек: {len(self.points)}"
        )
        self.sync_start_button()
        for i, label in enumerate(self.metrics):
            v = self.points[-1][i + 1] if self.points else None
            label.config(
                text=f"{v:g} {tm.SENSORS[names[i]][2]}" if v is not None else "—"
            )
        for i, (selector, chart) in enumerate(self.axes):
            chart.delete("all")
            idx = names.index(selector.get()) + 1
            w, h = chart.winfo_width(), chart.winfo_height()
            data = [p[idx] for p in self.points if p[idx] is not None]
            if not data:
                chart.create_text(w / 2, h / 2, text="Нет показаний", fill=colors[5])
                continue
            lo, hi = min(data), max(data)
            if hi == lo:
                hi += 1
            t0 = self.points[0][0]
            span = max(1, self.points[-1][0] - t0)
            for fraction in (0, 0.5, 1):
                y = 12 + (h - 36) * fraction
                chart.create_line(64, y, w - 12, y, fill=colors[2])
                chart.create_text(
                    55,
                    y,
                    text=f"{hi - (hi - lo) * fraction:g}",
                    anchor="e",
                    fill=colors[5],
                )
            chart.create_text(
                w - 12,
                h - 10,
                anchor="e",
                text=f"{self.points[-1][0]:.1f} с",
                fill=colors[5],
            )
            chart.create_text(
                64, h - 10, anchor="w", text=f"{t0:.1f} с", fill=colors[5]
            )
            last = None
            step = max(1, len(self.points) // max(2, w))
            color = (
                colors[3]
                if i == 0
                else ("#257090" if colors[0] == "#eef1f5" else "#69bcea")
            )
            for n, p in enumerate(self.points):
                if p[idx] is None:
                    last = None
                    continue
                if n % step and n != len(self.points) - 1:
                    continue
                x = 64 + (w - 76) * (p[0] - t0) / span
                y = 12 + (h - 36) * (hi - p[idx]) / (hi - lo)
                if last:
                    chart.create_line(*last, x, y, fill=color, width=2)
                else:
                    chart.create_oval(
                        x - 2, y - 2, x + 2, y + 2, fill=color, outline=""
                    )
                last = x, y
        temps = [p for p in self.points if p[2] is not None]
        self.warm_info.config(
            text=(
                f"Прогрев   •   {temps[0][2]:g} → {temps[-1][2]:g} °C за {temps[-1][0] - temps[0][0]:.0f} с"
                if temps
                else "Прогрев   •   нет показаний температуры"
            )
        )

    def features_event(self, kind, data):
        if kind == "sample":
            if self.trip_source == "ecu":
                self.add_point(data)
        elif kind == "node":
            token, name, result = data
            if token is self.scan_event:
                self.nodes[name] = result
            self.redraw_nodes()
        elif kind == "scan_end":
            if data is self.scan_event:
                self.scan_event = None
            self.redraw_nodes()
            self.plot()
        elif kind == "frame":
            if self.pending_frame is not None:
                self.pending_frame.update(data)
                if self.opened("details") and self.detail_row is self.pending_frame:
                    self.frame_msg = (
                        "Данные обновлены"
                        if data
                        else "Для этого кода стоп-кадр недоступен"
                    )
                self.pending_frame = None
                self.update_diagnostics_buttons()
                self.fill_details()
        else:
            return False
        return True
