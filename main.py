import paint as bodypaint
from PIL import Image
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import webbrowser
from collections import deque
from tkinter import messagebox
from urllib.parse import quote_plus

import ediabas_client as client
import handbook
import lighting
import telemetry as tm
import updater
from ediabas_client import fault_code
from features import PALETTES, Features, tk_photo
from light_panel import LightPanel

BG = "#101216"
PANEL = "#1b1e24"
LINE = "#30343d"
RED = "#ef4355"
WHITE = "#f4f5f7"
MUTED = "#a4adbb"


def asset_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


from winter import Winter


class App(Winter, Features, LightPanel):
    def __init__(self, root):
        self.root = root
        self.init_features()
        self.light_snapshot = None
        self.light_pending = False
        self.state = "Не подключено"
        self.diag_busy = False
        self.diag_report = None
        self.diag_message = (
            "Нажми «Подключить» для связи с ЭБУ."
            if os.name == "nt"
            else "Связь с ЭБУ доступна в Windows."
        )
        self.journal = deque(maxlen=100)
        self.last_state = None
        self.last_usb = None
        self.cable_present = False
        self.journal_window = None
        self.events = queue.Queue()
        self.controls = None
        self.last_reply = None
        self.fault_items = []
        root.title("E90 Diagnostics  /  v0.9.2")
        root.geometry("1160x790")
        place_on_right(root)
        root.minsize(640, 450)
        root.configure(bg=BG)
        try:
            self.icon = tk.PhotoImage(file=asset_path("assets/e90-diagnostics.png"))
            root.iconphoto(True, self.icon)
        except tk.TclError:
            self.icon = None
        menubar = tk.Menu(root)
        app_menu = tk.Menu(menubar, tearoff=0)
        app_menu.add_command(label="О программе", command=self.about)
        app_menu.add_separator()
        app_menu.add_command(
            label="Выход",
            command=self.close,
            accelerator="⌘Q" if sys.platform == "darwin" else "Ctrl+Q",
        )
        menubar.add_cascade(label="E90 Diagnostics", menu=app_menu)
        menu = tk.Menu(menubar, tearoff=0)
        for scenario in tm.SCENARIOS:
            menu.add_command(
                label=scenario, command=lambda value=scenario: self.set_scenario(value)
            )
        self.mode_menu = menubar, menu
        self.menu_demo = False
        tools = tk.Menu(menubar, tearoff=0)
        for title, fn in [
            ("Справочник", self.guide),
            ("Свет", self.open_lights),
            ("Мой гараж", self.garage_page),
            ("Настройки", self.preferences),
        ]:
            tools.add_command(label=title, command=fn)
        menubar.add_cascade(label="Инструменты", menu=tools)
        root.config(menu=menubar)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind_all("<Control-q>", lambda _: self.close())
        side = tk.Frame(root, bg=PANEL, width=220)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = tk.Frame(side, bg=PANEL)
        brand.pack(fill="x", padx=20, pady=(19, 20))
        self.brand = tk.Label(
            brand, text="E90", fg="#ff394b", bg=PANEL, font=("Arial", 26, "bold italic")
        )
        self.brand.pack(side="left")
        self.wordmark = self.label(brand, "  DIAGNOSTICS", 9, WHITE, True)
        self.wordmark.pack(side="left", pady=(9, 0))
        self.label(side, "РАБОЧАЯ  ОБЛАСТЬ", 9, MUTED, True).pack(
            anchor="w", padx=22, pady=(0, 8)
        )
        main = tk.Frame(root, bg=BG)
        main.pack(fill="both", expand=True)
        top = tk.Frame(main, bg=BG)
        top.pack(fill="x", padx=22, pady=13)

        def toggle_side(_=None):
            if side.winfo_manager():
                side.pack_forget()
            else:
                side.pack(side="left", fill="y", before=main)

        self.toggle_side = toggle_side
        root.bind("<Control-b>", toggle_side)
        menu_button = self.action(top, "☰", toggle_side)
        menu_button.config(padx=6)
        self.link_button = self.action(top, "Подключить", self.connection)
        self.demo_button = self.action(top, "Демо", self.demo)
        self.usb_button = self.action(top, "Проверить кабель", self.scan)
        for btn in (self.link_button, self.demo_button, self.usb_button):
            btn.pack_configure(side="right")
        self.demo_button.pack_forget()
        connection_info = tk.Frame(top, bg=BG)
        connection_info.pack(side="left", fill="x", expand=True, padx=7)
        self.status = self.label(connection_info, "", 12, RED, True, BG)
        self.status.config(wraplength=180, justify="left")
        self.status.pack(anchor="w")
        self.usb = self.label(connection_info, "USB • поиск порта…", 11, MUTED, bg=BG)
        self.usb.config(wraplength=198, justify="left")
        self.usb.pack(anchor="w")

        def fit_status(event):
            for label in (self.status, self.usb):
                label.config(wraplength=max(100, event.width - 6))

        connection_info.bind("<Configure>", fit_status)
        tk.Frame(main, bg=LINE, height=1).pack(fill="x")
        self.workspace = tk.Frame(main, bg=BG)
        self.workspace.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        self.body = tk.Frame(self.workspace, bg=BG)
        self.windows["body"] = self.body
        self.body.pack(fill="both", expand=True)
        tools = self.strip(self.body)
        self.label(tools, "Диагностика", 23, WHITE, True, BG).pack(
            side="left", padx=(0, 18)
        )
        self.action(tools, "Журнал связи", self.show_journal)
        self.update_info = None
        self.updating = self.checking = False
        self.update_button = self.action(tools, "Обновления", self.update_action)
        self.update_label = self.label(self.body, "", 10, MUTED, bg=BG)
        self.update_label.pack(anchor="w")
        if "--self-test" not in sys.argv:
            root.after(500, self.periodic_plus_check)
        self.next_scan = 0
        self.nav = {}
        for key, title, fn in [
            ("overview", "Обзор", self.overview),
            ("body", "Диагностика", lambda: self.show_page("body")),
            ("map", "Блоки", self.map_window),
            ("live", "Приборы", self.dashboard),
            ("lights", "Свет", self.open_lights),
            ("guide", "Справочник", self.guide),
            ("garage", "Мой гараж", self.garage_page),
            *((("gear", "АКПП", lambda:self.native.open_simple(8)),
               ("media", "Мультимедиа", lambda:self.native.open_simple(7)),
               ("profiles", "Профили INPA", lambda:self.native.open_simple(3)))
              if sys.platform in ("win32","darwin") and "--self-test" not in sys.argv and "--studio" not in sys.argv else ()),
            ("preferences", "Настройки", self.preferences),
        ]:
            icon = {
                "overview": "⌂",
                "body": "⌁",
                "map": "▦",
                "live": "◴",
                "lights": "☼",
                "garage": "▱",
                "guide": "▤",
                "preferences": "⚙", "gear":"⇅", "media":"♫", "profiles":"≡",
            }[key]
            button = self.themed_button(side, icon + "    " + title, fn, anchor="w")
            button.configure(font=("Segoe UI",10),pady=4)
            button.nav = True
            self.nav[key] = button
            button.pack(
                side="bottom" if key == "preferences" else "top",
                fill="x",
                padx=14,
                pady=3,
            )
        self.paint_label = self.label(side, "", 11, MUTED)
        def fit_sidebar(event):
            if event.widget!=side:return
            if event.height<735:
                self.car.pack_forget()
                self.paint_label.pack_forget()
            elif not self.car.winfo_manager():
                self.paint_label.pack(side="bottom",pady=4)
                self.car.pack(side="bottom")
        side.bind("<Configure>",fit_sidebar,add="+")
        self.paint_label.pack(side="bottom", pady=4)
        self.car = tk.Label(side, bg=PANEL, cursor="hand2", borderwidth=0)
        self.car.pack(side="bottom")
        self.car.bind("<Button-1>", lambda _: self.preferences())
        with Image.open(asset_path("assets/e90-paints.png")) as atlas:
            n = atlas.width // 3
            self.cars = {}
            for i, name in enumerate(bodypaint.NAMES):
                x, y = i % 3 * n, i // 3 * n
                self.cars[name] = tk_photo(
                    atlas.crop((x, y + n // 5, x + n, y + 5 * n // 6)).resize(
                        (184, 116), Image.Resampling.LANCZOS
                    )
                )
        with Image.open(asset_path("assets/car.png")) as original:
            from PIL import ImageOps

            self.cars[None] = tk_photo(ImageOps.fit(original, (184, 116)))
        self.pdf_button = self.action(tools, "PDF", self.report_dialog)
        self.identity = self.label(self.body, "", 12, MUTED, bg=BG)
        self.identity.pack(anchor="w", padx=14, pady=(0, 10))
        with Image.open(asset_path("assets/e90-top.png")) as car:
            self.plans = [car.convert("RGBA")]
        with Image.open(asset_path("assets/studio-top.png")) as car:
            self.plans.append(car.convert("RGBA"))
        with Image.open(asset_path("assets/winter.png")) as im:
            self.silver = im.convert("RGB")
            with Image.open(asset_path("assets/crimson.png")) as photo:
                self.crimson = photo.convert("RGB")
            self.landscape = self.silver.copy()
            veil = Image.new("RGBA", im.size, (243, 248, 255, 255))
            mask = Image.new("L", (im.width, 1))
            mask.putdata(
                [int(228 * max(0, 1 - x / (im.width * 0.54))) for x in range(im.width)]
            )
            self.veil, self.veilmask = veil, mask.resize(im.size)
        self.plan = self.plans[0]
        self.build_diagnostics_page()
        self.show_page("body")
        self.layout()
        if not self.settings.get("legacy"):
            self.overview()
        self.refresh()
        self.root.after(150, self.poll)
        if self.settings["large"]:
            self.root.minsize(760, 520)
        self.paint()

        if (
            sys.platform in ("darwin", "win32")
            and "--self-test" not in sys.argv
            and "--studio" not in sys.argv
        ):
            from native_winter import NativeWinter

            self.native = NativeWinter(self, asset_path("assets"))

    def car_key(self):
        return (
            bodypaint.key(self.vehicle[0])
            if self.state == "Подключено" and self.vehicle
            else ""
        )

    def update_car(self):
        code = ""
        if self.state == "Подключено":
            code = getattr(self.light_snapshot, "paint_code", "")
            name = bodypaint.resolve(
                self.settings, self.vehicle[0] if self.vehicle else "", code
            )
            manual = self.car_key() in self.settings.get("paint_by_vin", {})
            label = (name or "Цвет неизвестен") + (
                " • вручную" if manual else " • " + code if code else ""
            )
        else:
            name = (
                self.settings.get("demo_paint", "Красный")
                if self.state == "Демо"
                else None
            )
            label = "Демо • " + name if name else "BMW  /  E90"
        if getattr(self, "paint_name", False) != name:
            self.paint_name = name
            self.landscape = bodypaint.render_scene(
                self.silver, self.crimson, name
            ).copy()
            self.landscape.paste(self.veil, (0, 0), self.veilmask)
            if hasattr(self, "winter"):
                self.winter.size = None
        self.car.config(image=self.cars.get(name, self.cars[None]))
        self.paint_label.config(text=label)

    def classic_overview(self):
        win = self.window("overview", "Обзор", "")
        for source in (
            self.car,
            self.paint_label,
            self.status,
            self.usb,
            self.identity,
        ):
            copy = self.label(win, "", 14, WHITE, bg=BG)
            copy.pack(pady=5)
            copy.config(wraplength=740)
            copy.source = source

        def sync():
            for child in win.winfo_children():
                if hasattr(child, "source"):
                    child.config(
                        image=child.source.cget("image"), text=child.source.cget("text")
                    )
            win.after(500, sync)

        sync()

    def record(self, text):
        self.journal.append(time.strftime("%H:%M:%S") + "   " + text)
        if self.journal_window and self.journal_window.winfo_exists():
            self.fill_journal()

    def journal_text(self):
        return f"E90 Diagnostics {updater.VERSION} • {sys.platform}\n" + "\n".join(
            self.journal
        )

    def fill_journal(self):
        box = self.journal_box
        box.config(state="normal")
        box.delete("1.0", "end")
        box.insert("end", self.journal_text())
        box.see("end")
        box.config(state="disabled")
        self.copy_button.config(text="Копировать отчёт")

    def copy_journal(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.journal_text())
        self.copy_button.config(text="Скопировано ✓")

    def show_journal(self):
        if self.journal_window and self.journal_window.winfo_exists():
            self.journal_window.deiconify()
            self.journal_window.lift()
            return
        win = self.journal_window = tk.Toplevel(self.root)
        win.title("Журнал связи")
        win.configure(bg=BG)
        win.geometry("630x430")
        self.label(win, "Журнал связи", 18, WHITE, True, BG).pack(
            anchor="w", padx=16, pady=12
        )
        self.label(
            win, "Последние 100 событий • без VIN и серийных номеров", 11, MUTED, bg=BG
        ).pack(anchor="w", padx=16)
        self.copy_button = self.themed_button(
            win, "Копировать отчёт", self.copy_journal
        )
        self.copy_button.pack(side="bottom", pady=12)
        self.journal_box = tk.Text(
            win, bg=PANEL, fg=WHITE, relief="flat", wrap="word", padx=10, pady=10
        )
        self.journal_box.pack(fill="both", expand=True, padx=16, pady=(12, 0))
        self.fill_journal()

    def background_update(self, kind, operation):
        def worker():
            try:
                result = operation()
            except Exception:
                self.events.put((kind + "_error", None))
            else:
                self.events.put((kind, result))

        threading.Thread(target=worker, daemon=True).start()

    def periodic_plus_check(self):
        self.root.after(86400000,self.periodic_plus_check)
        if not self.controls and not self.live:
            self.check_updates()

    def check_updates(self):
        if self.checking or self.updating or self.update_info:
            return
        self.checking = True
        self.update_label.config(text="Проверяю GitHub…")
        self.background_update("checked", updater.check)

    def update_action(self):
        if self.controls or self.updating or self.checking:
            return
        if not self.update_info:
            self.check_updates()
            return
        self.updating = True
        self.refresh()
        self.update_label.config(text="Загрузка и проверка…")
        info = self.update_info
        self.background_update("downloaded", lambda: updater.download(info))

    def update_result(self, kind, data):
        self.checking = self.updating = False
        if kind == "checked":
            self.update_info = data
            self.update_button.config(
                text="Обновить до " + data[0] if data else "Обновления"
            )
            self.update_label.config(
                text="Доступна новая версия" if data else "Версия актуальна"
            )
        elif kind == "checked_error":
            self.update_label.config(text="Проверка недоступна")
        elif kind == "downloaded_error":
            self.update_label.config(text="Ошибка загрузки или проверки файла")
        elif not self.controls:
            try:
                updater.launch(data)
            except OSError:
                messagebox.showinfo("Файл сохранён", str(data), parent=self.root)
            else:
                self.update_label.config(text="Файл проверен и сохранён в Downloads")
                if os.name == "nt":
                    self.close()
                    return False
        self.sync_update()
        return True

    def sync_update(self):
        self.update_button.config(
            state="disabled" if self.controls or self.updating else "normal"
        )

    def close(self):
        self.stop_map()
        if self.controls:
            self.controls.put("stop")
        self.root.destroy()

    def label(self, parent, text, size=12, color=WHITE, bold=False, bg=PANEL):
        return tk.Label(
            parent,
            text=text,
            font=("Arial", size, "bold" if bold else "normal"),
            fg=color,
            bg=bg,
            anchor="w",
        )

    def about(self):
        from tkinter import messagebox

        messagebox.showinfo(
            "О программе",
            "E90 Diagnostics v0.9.2\nДиагностика двигателя через K+DCAN / EDIABAS в Windows.\n",
            parent=self.root,
        )

    def panel(self, parent):
        return tk.Frame(
            parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1
        )

    def themed_button(
        self,
        parent,
        text,
        command,
        anchor="center",
        padx=14,
        pady=9,
        base=LINE,
        fg=WHITE,
        hover="#414650",
        pressed="#252932",
        font=("Arial", 12),
    ):
        b = tk.Label(
            parent,
            text=text,
            anchor=anchor,
            cursor="hand2",
            bg=base,
            fg=fg,
            font=font,
            padx=padx,
            pady=pady,
            highlightthickness=1,
            highlightbackground=LINE,
        )
        b.is_action = True
        b.action_accent = base == RED

        def style(phase):
            if getattr(b, "nav", False) and not phase:
                self.paint(b)
                return
            colors = PALETTES[self.settings["theme"]]
            bg = colors[3 if b.action_accent else 2]
            fg = colors[4]
            if b.action_accent:
                fg = (
                    "#ffffff"
                    if self.settings["theme"] in ("Светлая", "Зимняя")
                    else "#101216"
                )
            if phase and b.cget("state") != "disabled":
                bg = pressed if phase == "press" else hover
                fg = "#ffffff"
            b.config(bg=bg, fg=fg)

        def activate(event):
            style(None)
            if (
                b.cget("state") != "disabled"
                and 0 <= event.x < b.winfo_width()
                and 0 <= event.y < b.winfo_height()
            ):
                command()

        b.bind("<Enter>", lambda _: style("hover"))
        b.bind("<Leave>", lambda _: style(None))
        b.bind("<ButtonPress-1>", lambda _: style("press"))
        b.bind("<ButtonRelease-1>", activate)
        return b

    def scan(self):
        if self.usb_button.cget("state") == "disabled":
            return
        self.usb_button.config(state="disabled")

        def check():
            try:
                result = client.cable_status()
            except Exception:
                result = ("USB • не удалось проверить порты и OBD.ini", False, False)
            self.events.put(("usb", result))

        threading.Thread(target=check, daemon=True).start()

    def demo(self):
        ui=getattr(self,'native',None)
        if self.controls is not None or self.state=="Подключено" or self.live or self.playback or self.scan_event or self.diag_busy:
            return
        if ui and hasattr(ui,'switch_gear_mode'):
            if ui.gear19.data['busy'] or ui.busy90:return
            ui.switch_gear_mode(self.state!="Демо")
        if self.state == "Демо":
            self.reset("Не подключено", "Подключи автомобиль для диагностики.")
            if hasattr(self, "_vehicle_trip"):
                self.points,self.trip_source = self._vehicle_trip
                del self._vehicle_trip
                self.refresh()
            return
        self._vehicle_trip = self.points,self.trip_source
        self.points = deque(maxlen=self.points.maxlen)
        self.trip_source = ""
        self.set_scenario(tm.SCENARIOS[0])

    def reset(self, state, message):
        self.light_snapshot = None
        self.light_pending = False
        self.stop_preview()
        self.stop_map()
        self.scan_event = None
        self.nodes = {}
        self.pending_frame = None
        self.vehicle = None
        self.stop_live()
        if self.trip_source == "demo":
            self.points.clear()
            self.trip_source = ""
        for key in ("pdf", "details"):
            if self.opened(key):
                self.windows[key].destroy()
        self.state = state
        self.diag_message = message
        self.last_reply = None
        self.diag_busy = False
        self.diag_report = None
        self.refresh()

    def refresh(self):
        self.update_car()
        if self.state != "Подключено":
            self.identity.config(text="VIN  —     •     Серийный номер ЭБУ  —")
        if self.last_state != self.state:
            self.last_state = self.state
            self.record(self.state)
        self.render_lights()
        self.sync_update()
        active = self.controls is not None
        demo = self.state == "Демо"
        online = self.state == "Подключено"
        caption = "ДЕМО  •  без связи" if demo else self.state
        if online:
            caption += "  •  ответ ЭБУ в " + time.strftime("%H:%M:%S")
        self.status.config(
            text="●  " + caption, fg="#70d69a" if online else "#ffc45c" if demo else RED
        )
        self.link_button.config(
            text="Завершение…"
            if active and self.state in ("Нет ответа", "Связь потеряна")
            else "Отключить"
            if active
            else "Подключить",
            state="disabled"
            if self.updating
            or os.name != "nt"
            or demo
            or self.state in ("Отключение…", "Нет ответа", "Связь потеряна")
            and active
            else "normal",
        )
        if self.menu_demo != demo:
            bar, scenarios = self.mode_menu
            if demo:
                bar.add_cascade(label="Сценарии демо", menu=scenarios)
            else:
                bar.delete("Сценарии демо")
            self.menu_demo = demo
        self.demo_button.config(
            text="Выйти из демо" if demo else "Демо",
            state="disabled" if active else "normal",
        )
        self.render_diagnostics_page()
        self.redraw_nodes()
        self.plot()
        self.paint()

    def connection(self):
        if self.updating:
            return
        if self.controls:
            self.controls.put("stop")
            self.reset("Отключение…", "Закрываю сеанс EDIABAS.")
            return
        if os.name != "nt" or self.state == "Демо":
            return
        self.controls = queue.Queue()
        self.reset("Подключение…", "Жду ответа блока двигателя.")
        self.started = time.monotonic()
        self.scan()
        threading.Thread(
            target=monitor, args=(self.controls, self.events), daemon=True
        ).start()

    def start_diagnostics(self):
        if (
            self.state != "Подключено"
            or self.diag_busy
            or self.scan_event
            or self.pending_frame
        ):
            return
        for key in ("pdf", "details"):
            if self.opened(key):
                self.windows[key].destroy()
        self.diag_busy = True
        self.diag_report = None
        self.diag_message = "Чтение памяти ошибок…"
        self.render_diagnostics_page()
        self.controls.put("read")

    def poll(self):
        if time.monotonic() >= self.next_scan:
            self.next_scan = time.monotonic() + 3
            self.scan()
        while not self.events.empty():
            kind, data = self.events.get_nowait()
            if kind in ("end", "read_error") and data:
                code = re.search(r"\b(?:IFH|SYS|EDI|BIP)-[0-9]{4}\b", data.upper())
                self.record(
                    "Ошибка связи • " + code.group() if code else "Ошибка диагностики"
                )
            if kind in ("checked", "checked_error", "downloaded", "downloaded_error"):
                if not self.update_result(kind, data):
                    return
                if kind.startswith("downloaded"):
                    self.refresh()
            elif kind == "usb":
                label, ok, self.cable_present = data
                if label != self.last_usb:
                    self.last_usb = label
                    ports = ", ".join(re.findall(r"\bCOM[0-9]{1,4}\b", label))
                    summary = "USB • адаптер не обнаружен"
                    if "не удалось" in label:
                        summary = "USB • ошибка проверки"
                    elif self.cable_present:
                        summary = "USB • порт обнаружен"
                        if ok is True:
                            summary += " • совпадает с OBD.ini"
                        if ok is False:
                            summary += " • проверь OBD.ini"
                    self.record(summary + (" • " + ports if ports else ""))
                if self.settings["private"] and "/dev/" in label:
                    label = "USB • последовательный порт найден"
                self.usb.config(
                    text=label, fg={True: "#70d69a", False: RED, None: MUTED}[ok]
                )
                self.usb_button.config(state="normal")
            elif kind == "end":
                self.controls = None
                if self.state == "Отключение…":
                    self.reset("Не подключено", "Соединение закрыто.")
                elif self.state not in ("Связь потеряна", "Нет ответа"):
                    self.reset(
                        "Связь потеряна"
                        if self.last_reply
                        else "Не удалось подключиться",
                        data,
                    )
                else:
                    self.refresh()
            elif self.state in ("Отключение…", "Связь потеряна", "Нет ответа"):
                continue
            elif kind == "lights":
                self.light_snapshot = data
                self.update_car()
                self.light_pending = False
                self.render_lights()
            elif self.features_event(kind, data):
                continue
            elif kind == "reply":
                self.last_reply = time.monotonic()
                if self.state != "Подключено":
                    self.state = "Подключено"
                    self.diag_message = "ЭБУ ответил. Нажми «Прочитать ошибки»."
                    self.refresh()
                self.status.config(
                    text="●  Подключено  •  ответ ЭБУ в " + time.strftime("%H:%M:%S")
                )
                if data:
                    self.vehicle = data
                    self.update_car()
                    self.display_identity()
                    self.request_lights()
            elif kind in ("report", "read_error"):
                self.diag_busy = False
                if kind == "report":
                    codes = ", ".join(filter(None, map(fault_code, data["faults"])))
                    self.record(
                        f"Прочитано ошибок: {len(data['faults'])}"
                        + (" • " + codes if codes else "")
                    )
                self.report_time = time.strftime("%d.%m.%Y %H:%M")
                self.diag_report = data if kind == "report" else None
                self.diag_message = (
                    f"Записей ошибок: {len(data['faults'])}"
                    if kind == "report"
                    else data
                )
                self.render_diagnostics_page()
        if (
            self.state in ("Подключение…", "Подключено")
            and time.monotonic() - (self.last_reply or self.started) > 12
        ):
            self.controls.put("stop")
            self.reset(
                "Связь потеряна" if self.last_reply else "Нет ответа",
                "Истекло время ожидания. Завершаю сеанс.",
            )
        self.root.after(150, self.poll)

    def build_diagnostics_page(self):
        top = self.panel(self.body)
        top.pack(fill="x")
        self.label(top, "K+DCAN / EDIABAS  •  БЛОК ДВИГАТЕЛЯ", 15, RED, True).pack(
            anchor="w", padx=16, pady=(14, 4)
        )
        self.diag_status_label = self.label(top, self.diag_message, 12, WHITE, bg=PANEL)
        self.diag_status_label.pack(anchor="w", padx=16, pady=(2, 10))
        row = tk.Frame(top, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 12))
        self.connect_button = self.themed_button(
            row,
            "Прочитать ошибки",
            self.start_diagnostics,
            base=RED,
            fg=BG,
            hover="#ff6575",
            pressed="#c92d3d",
        )
        self.connect_button.pack(side="left")
        clear_row = tk.Frame(top, bg=PANEL)
        clear_row.pack(fill="x", padx=16, pady=(0, 12))
        self.clear_selected_button = self.themed_button(
            clear_row,
            "Стереть выбранную",
            lambda: self.remove_demo(False),
            base=LINE,
            hover="#414650",
            pressed="#252932",
        )
        self.clear_selected_button.pack(side="left")
        self.clear_all_button = self.themed_button(
            clear_row,
            "Стереть все",
            lambda: self.remove_demo(True),
            base=LINE,
            hover="#414650",
            pressed="#252932",
        )
        self.clear_all_button.pack(side="left", padx=(8, 0))
        self.clear_note = self.label(clear_row, "", 10, MUTED)
        self.clear_note.pack(side="left", padx=10)
        self.search_button = self.themed_button(
            row,
            "Искать код онлайн",
            self.search_selected_fault,
            base=LINE,
            hover="#414650",
            pressed="#252932",
        )
        self.search_button.pack(side="left", padx=(8, 0))
        self.detail_button = self.action(row, "Карточка", self.details)

        note = self.panel(self.body)
        note.pack(fill="x", pady=(8, 0))
        self.demo_hint = self.label(note, "", 10, MUTED)
        self.demo_hint.pack(side="left", padx=12, pady=8)
        from tkinter import ttk

        self.scenarios = ttk.Combobox(
            note, state="readonly", values=tm.SCENARIOS, width=24
        )
        self.scenarios.bind(
            "<<ComboboxSelected>>", lambda _: self.set_scenario(self.scenarios.get())
        )
        listing = self.panel(self.body)
        listing.pack(fill="both", expand=True, pady=(8, 0))
        self.label(listing, "ОШИБКИ БЛОКА ДВИГАТЕЛЯ", 11, MUTED, True).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        self.fault_list = tk.Listbox(
            listing,
            bg="#111419",
            fg=WHITE,
            selectbackground="#71313a",
            selectforeground=WHITE,
            highlightthickness=0,
            relief="flat",
            font=("Arial", 12),
            height=6,
            exportselection=False,
        )
        self.fault_list.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.fault_list.bind("<Double-Button-1>", lambda _: self.details())
        self.fault_list.bind("<<ListboxSelect>>", self.update_diagnostics_buttons)
        self.fault_detail = self.label(
            listing,
            "Подключись к автомобилю, чтобы прочитать текущие ошибки.",
            11,
            MUTED,
            bg=PANEL,
        )
        self.fault_detail.pack(anchor="w", padx=12, pady=(0, 10))
        self.render_diagnostics_page()

    def render_diagnostics_page(self):
        if (
            not hasattr(self, "diag_status_label")
            or not self.diag_status_label.winfo_exists()
        ):
            return
        self.demo_hint.config(
            text="Учебный сценарий"
            if self.state == "Демо"
            else "Для связи нужны драйвер K+DCAN и EDIABAS. Закрой INPA и Tool32."
        )
        if self.state == "Демо":
            self.scenarios.set(self.scenario)
            self.scenarios.pack(side="left", padx=8)
        else:
            self.scenarios.pack_forget()
        self.pdf_button.config(state="normal" if self.diag_report else "disabled")
        self.diag_status_label.config(
            text=self.diag_message, wraplength=570, justify="left"
        )
        self.fault_list.delete(0, tk.END)
        report = self.diag_report or {}
        self.fault_items = []
        for row in report.get("faults", []):
            if not isinstance(row, dict):
                continue
            code = fault_code(row)
            description = (
                row.get("F_ORT_TEXT")
                or row.get("F_ART1_TEXT")
                or row.get("INFO")
                or "Описание недоступно"
            )
            frequency = row.get("F_HFK")
            line = f"{code if code != '' else 'Код не указан'}  •  {description}"
            line += "  •  " + handbook.status(row)
            if frequency is not None:
                line += f"  •  повтор: {frequency}"
            self.fault_items.append(row)
            self.fault_list.insert(tk.END, line)
        if not report:
            self.fault_list.insert(tk.END, "Пока нет данных от автомобиля.")
        elif not self.fault_items:
            self.fault_list.insert(
                tk.END,
                "Для восстановления примеров выйди из демо и включи его снова."
                if self.state == "Демо"
                else "В блоке двигателя ошибок не найдено.",
            )
        if self.state != "Подключено":
            self.fault_detail.config(
                text="Примеры кодов • выбери строку для поиска"
                if self.state == "Демо"
                else "Нет данных ЭБУ"
            )
        self.update_diagnostics_buttons()
        self.redraw_nodes()

    def update_diagnostics_buttons(self, _event=None):
        if (
            not hasattr(self, "clear_selected_button")
            or not self.clear_selected_button.winfo_exists()
        ):
            return
        demo = self.state == "Демо"
        self.clear_note.config(
            text="Только учебный список" if demo else "Стирание в ЭБУ недоступно"
        )
        self.clear_selected_button.config(
            text="Убрать пример" if demo else "Стереть выбранную",
            state="normal" if demo and self.selected_code() else "disabled",
        )
        self.clear_all_button.config(
            text="Убрать все примеры" if demo else "Стереть все",
            state="normal" if demo and self.fault_items else "disabled",
        )
        self.detail_button.config(state="normal" if self.selected_row() else "disabled")
        self.search_button.config(
            state="normal"
            if self.selected_code() and not self.diag_busy
            else "disabled"
        )
        self.connect_button.config(
            state="normal"
            if self.state == "Подключено"
            and not self.diag_busy
            and not self.scan_event
            and self.pending_frame is None
            else "disabled"
        )

    def remove_demo(self, all_rows):
        if self.state != "Демо" or self.controls:
            return
        if self.opened("details"):
            self.windows["details"].destroy()
        if all_rows:
            self.diag_report["faults"].clear()
        elif self.selected_code():
            self.diag_report["faults"].pop(self.fault_list.curselection()[0])
        self.render_diagnostics_page()

    def selected_code(self):
        selection = self.fault_list.curselection()
        if selection and selection[0] < len(self.fault_items):
            return fault_code(self.fault_items[selection[0]])
        return ""

    def search_selected_fault(self):
        self.search_fault(self.selected_code())

    def search_fault(self, code):
        if not code or self.diag_busy:
            return
        query = quote_plus(f"BMW E90 {code}")
        webbrowser.open_new_tab(f"https://www.google.com/search?q={query}")


def monitor(commands, events):
    error = ""
    try:
        with client.engine_session() as link:
            first = True
            live = False
            next_ident = 0
            next_sample = 0
            while True:
                now = time.monotonic()
                if now >= next_ident:
                    ident = client.identify(link)
                    identity = client.vehicle_identity(link, ident) if first else None
                    first = False
                    events.put(("reply", identity))
                    next_ident = time.monotonic() + 3
                if live and time.monotonic() >= next_sample:
                    events.put(("sample", tm.sample(link)))
                    next_sample = time.monotonic() + 1
                due = min(next_sample, next_ident) if live else next_ident
                try:
                    action = commands.get(timeout=max(0, due - time.monotonic()))
                except queue.Empty:
                    continue
                if action == "stop":
                    break
                if action == "lights":
                    try:
                        snapshot = lighting.probe(link[0])
                    except Exception:
                        snapshot = None
                    events.put(("lights", snapshot))
                if action == "live":
                    live = True
                if action == "pause":
                    live = False
                if action == "read":
                    try:
                        report = client.read_engine_diagnostics(link, ident)
                    except Exception as exc:
                        events.put(("read_error", client.explain_error(exc)))
                    else:
                        events.put(("report", report))
                if isinstance(action, tuple):
                    kind, arg = action
                    if kind == "frame":
                        try:
                            data = tm.freeze(link, arg)
                        except Exception:
                            data = {}
                        events.put(("frame", data))
                    elif kind == "scan":
                        for name in tm.MODULES:
                            if arg.is_set():
                                break
                            try:
                                node = tm.scan_module(link, name)
                            except Exception:
                                node = None
                            events.put(("node", (arg, name, node)))
                            if arg.is_set():
                                break
                            ident = client.identify(link)
                            events.put(("reply", None))
                        events.put(("scan_end", arg))
    except Exception as exc:
        error = client.explain_error(exc)
    finally:
        events.put(("end", error))


def place_on_right(root):
    """Use the rightmost work area when explicitly requested by the launcher."""
    if sys.platform != 'win32' or '--right-screen' not in sys.argv:
        return
    import ctypes
    from ctypes import wintypes as w
    class Info(ctypes.Structure):
        _fields_=[('size',w.DWORD),('screen',w.RECT),('work',w.RECT),('flags',w.DWORD)]
    areas=[]
    user=ctypes.windll.user32
    @ctypes.WINFUNCTYPE(w.BOOL,w.HANDLE,w.HDC,ctypes.POINTER(w.RECT),w.LPARAM)
    def visit(handle,dc,rect,param):
        info=Info()
        info.size=ctypes.sizeof(info)
        if user.GetMonitorInfoW(w.HANDLE(handle),ctypes.byref(info)):
            r=info.work
            areas.append((r.left,r.top,r.right-r.left,r.bottom-r.top))
        return True
    user.EnumDisplayMonitors(None,None,visit,0)
    if len(areas)<2:return
    x,y,width,height=max(areas)
    if x<0 or y<0:return
    a,b=min(1280,width-60),min(850,height-90)
    root.geometry(f'{a}x{b}+{x+(width-a)//2}+{y+(height-b)//2-15}')

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    if "--studio" in sys.argv:
        app.open_lights()
        for lamp in ("AL_LINKS", "AL_RECHTS", "BEGRL_LINKS", "BEGRL_RECHTS"):
            app.toggle_lamp(lamp)
    if "--self-test" in sys.argv and "--web-test" in sys.argv:
        from native_winter import NativeWinter

        app.native = NativeWinter(app, asset_path("assets"))
        app.demo()

        def verify_web():
            if getattr(app.native, "view", None) == 0:
                app.native.web.evaluateJavaScript_completionHandler_(
                    "go(4);send('lamp','AL_LINKS')", None
                )
            elif getattr(app.native, "view", None) == 4 and getattr(
                app, "manual", None
            ) == {"AL_LINKS"}:
                root.quit()
                return
            root.after(200, verify_web)

        root.after(200, verify_web)
        root.after(35000, root.quit)
        root.mainloop()
        assert getattr(app, "manual", None) == {"AL_LINKS"} and app.controls is None
        root.destroy()
    elif "--self-test" in sys.argv:
        import importlib.util

        try:
            root.update_idletasks()
            assert app.icon is not None
            if sys.platform == "win32":
                assert sys.maxsize < 2**32 and importlib.util.find_spec("pydiabas")
            assert app.controls is None
            assert len(app.cars) == 10
            from tempfile import TemporaryDirectory
            from pathlib import Path
            from garage import Garage

            with TemporaryDirectory() as test_dir:
                app.garage.path = Path(test_dir) / "garage.json"
                assert app.current_page == "overview" and not app.winter.readings()
                for old in (True, False):
                    app.preferences()
                    root.update()
                    app.old_switch.invoke()
                    app.apply_settings.event_generate("<ButtonRelease-1>", x=2, y=2)
                    root.update()
                    assert Garage(app.garage.path).data["legacy"] == old
                    assert app.plan is app.plans[int(not old)]
                    assert app.controls is None
                app.preferences()
                root.update_idletasks()
                for name, palette in PALETTES.items():
                    app.theme_switch.set(name)
                    app.theme_switch.event_generate("<<ComboboxSelected>>")
                    root.update()
                    assert root.cget("bg") == palette[0]
                    assert Garage(app.garage.path).data["theme"] == name
                app.apply_settings.event_generate("<ButtonRelease-1>", x=2, y=2)
                root.update()
                assert not app.opened("preferences")
                assert Garage(app.garage.path).data["theme"] == "Светлая"
            app.overview()
            app.show_page("body")
            app.state = "Подключено"
            app.vehicle = ("WBA12345678901234", "", "")
            from types import SimpleNamespace

            app.light_snapshot = SimpleNamespace(paint_code="A35")
            app.update_car()
            assert app.car.cget("image") == str(app.cars["Синий"])
            app.reset("Не подключено", "")
            assert app.car.cget("image") == str(app.cars[None])
            app.show_journal()
            assert "Не подключено" in app.journal_text()
            app.journal_window.destroy()
            app.demo()
            assert app.state == "Демо" and len(app.fault_items) == 6
            app.fault_list.selection_set(0)
            app.details()
            app.guide()
            app.open_lights()
            app.toggle_lamp("AL_LINKS")
            assert app.manual == {"AL_LINKS"} and app.controls is None
            app.run_preview()
            assert app.effect_step == 0 and app.controls is None
            app.stop_preview()
            app.map_window()
            app.dashboard()
            app.start_map()
            assert app.start_button.cget("state") == "disabled"
            app.stop_map()
            root.after(450, root.quit)
            root.mainloop()
            assert app.start_button.cget("state") == "normal"
            app.begin_live()
            app.stop_live()
            assert app.points and app.trip_source == "demo"
            app.preferences()
            app.garage_page()
            app.report_dialog()
            from tempfile import TemporaryDirectory

            from report_pdf import save_report

            with TemporaryDirectory() as folder:
                save_report(
                    os.path.join(folder, "demo.pdf"),
                    app.fault_items,
                    app.report_time,
                    True,
                )
            for theme in PALETTES:
                app.settings["theme"] = theme
                app.paint()
            app.settings["theme"] = "Красная"
            root.update_idletasks()
            app.remove_demo(False)
            assert len(app.fault_items) == 5
            app.remove_demo(True)
            assert not app.fault_items
            app.demo()
            assert app.clear_all_button.cget("state") == "disabled"
            assert not app.fault_items and app.controls is None
        finally:
            root.destroy()
    else:
        root.mainloop()
