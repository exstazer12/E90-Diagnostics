"""Mac WebKit presentation. Only named local UI actions enter the Tk event queue."""

import json, base64, io
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, filedialog
import sys
import handbook, lighting, telemetry as tm, paint
from ediabas_client import fault_code


if sys.platform == "darwin":
    import AppKit, WebKit

    class WinterHandler(AppKit.NSObject):
        def userContentController_didReceiveScriptMessage_(self, controller, msg):
            if (
                not msg.frameInfo().isMainFrame()
                or not msg.frameInfo().request().URL().isFileURL()
            ):
                return
            payload = json.loads(str(msg.body()))
            self.bridge.pending.append(payload)


class NativeWinter:
    def __init__(self, a, assets):
        self.app = a
        self.pending = []
        self.photos = {}
        self.last = None
        self.visible = False
        self.assets = Path(assets).resolve()
        a.root.update_idletasks()
        if sys.platform == "win32":
            from windows_web import Surface

            self.web = Surface(self)
            self.refresh()
            self.poll()
            return
        self.window = next(
            w
            for w in AppKit.NSApplication.sharedApplication().windows()
            if w.title() == a.root.title()
        )
        view = self.window.contentView()
        config = WebKit.WKWebViewConfiguration.alloc().init()
        self.handler = WinterHandler.alloc().init()
        self.handler.bridge = self
        config.userContentController().addScriptMessageHandler_name_(
            self.handler, "winter"
        )
        web = self.web = WebKit.WKWebView.alloc().initWithFrame_configuration_(
            view.bounds(), config
        )
        web.setAutoresizingMask_(18)
        view.addSubview_(web)
        url = AppKit.NSURL.fileURLWithPath_(str(self.assets / "winter.html"))
        web.loadFileURL_allowingReadAccessToURL_(
            url, url.URLByDeletingLastPathComponent()
        )
        self.refresh()
        self.poll()

    def refresh(self):
        self.visible = not self.app.settings.get("legacy")
        self.web.setHidden_(not self.visible)
        self.last = None
        if sys.platform == "win32":
            if self.visible:
                self.app.current_page = "web"
            return
        if self.visible:
            self.window.makeFirstResponder_(self.web)
            self.app.current_page = "web"
        else:
            self.window.makeFirstResponder_(self.window.contentView())

    def state(self):
        a = self.app
        s = a.settings
        demo = a.state == "Демо"
        private = s["private"]
        vals = a.winter.readings() if hasattr(a, "winter") else []
        if a.playback or (a.points and not a.live and getattr(self, "view", 0) == 2):
            vals = [list(p[1:]) for p in list(a.points)[-61:]]
        lamps = []
        if a.opened("lights"):
            if a.manual is not None:
                lamps = list(a.manual)
            elif a.effect_step is not None:
                lamps = list(lighting.preview(a.effect.get(), a.effect_step))
            elif a.light_snapshot:
                lamps = [k for k, v in a.light_snapshot.outputs.items() if v]
        color = (
            s.get("demo_paint", "Серебристый")
            if demo
            else paint.resolve(
                s,
                a.vehicle[0] if a.vehicle else "",
                getattr(a.light_snapshot, "paint_code", ""),
            )
            if a.state == "Подключено"
            else s.get("preview_paint")
        )
        spec = paint.vehicle_spec(s, a.car_key(), demo)
        model, engine = paint.spec_labels(spec)
        return dict(
            windows=sys.platform == "win32",
            online=a.state == "Подключено",
            linked=a.controls is not None,
            linkDisabled=a.link_button.cget("state") == "disabled",
            readDisabled=a.connect_button.cget("state") == "disabled",
            fullVin=bool(a.car_key()),
            frm=a.light_snapshot.generation if a.light_snapshot else "",
            lampState=a.light_snapshot.outputs if a.light_snapshot else {},
            spec=spec,
            model=model,
            engine=engine,
            paint=color,
            demo=demo,
            state=a.state,
            usb=a.usb.cget("text"),
            cable=a.cable_present,
            identity=a.identity.cget("text"),
            message=a.diag_message,
            report=a.diag_report is not None,
            faults=[
                [fault_code(row), str(handbook.description(row)), handbook.detail(row)]
                for row in a.fault_items
            ],
            scenario=a.scenario,
            scenarios=tm.SCENARIOS,
            nodes=[
                (
                    label,
                    "Нет ответа"
                    if a.nodes[k] is None
                    else "Ответил"
                    if a.nodes[k][1] is None
                    else ", ".join(a.nodes[k][1]) or "Ошибок нет",
                )
                if k in a.nodes
                else (label, "Нет проверки")
                for k, label in tm.MODULES.items()
            ],
            count=len(a.nodes),
            scanning=bool(a.scan_event),
            live=a.live,
            replay=bool(a.playback),
            points=vals,
            source=a.trip_source,
            recorded=len(a.points),
            lamps=lamps,
            effects=lighting.EFFECTS,
            groups=[
                [v, *[p.format(side) for side in lighting.SIDES]]
                for p, v in lighting.OUTPUTS.items()
            ],
            private=private,
            large=s["large"],
            snow=s.get("snow", True),
            dark=s["theme"] not in ("Зимняя", "Светлая"),
            colors=paint.NAMES,
            color=s.get("demo_paint", "Серебристый"),
            cars={}
            if private
            else {
                k: dict(km=v.get("km", ""), history=v.get("history", []))
                for k, v in s["cars"].items()
            },
            active="" if private else s["active"],
            update=a.update_label.cget("text"),
            button=a.update_button.cget("text"),
        )

    def poll(self):
        a = self.app
        a.root.after(100, self.poll)
        while self.pending:
            self.dispatch(*self.pending.pop(0))
        if not self.visible or self.web.isLoading():
            return
        data = json.dumps(self.state(), allow_nan=False)
        if data != self.last:
            self.web.evaluateJavaScript_completionHandler_(
                "window.receive && receive(" + data + ")", None
            )
            self.last = data

    def dispatch(self, cmd, value=None):
        a = self.app
        s = a.settings
        if not self.visible and cmd not in ("ready", "photos"):
            return
        if cmd == "photos":
            if not self.photos:
                for name in paint.NAMES:
                    im = paint.render_scene(a.silver, a.crimson, name)
                    out = io.BytesIO()
                    im.save(out, format="JPEG", quality=92)
                    self.photos[name] = (
                        "data:image/jpeg;base64,"
                        + base64.b64encode(out.getvalue()).decode()
                    )
            self.web.evaluateJavaScript_completionHandler_(
                "loadPhotos(" + json.dumps(self.photos) + ")", None
            )
            return
        if cmd == "ready":
            self.last = None
            return
        if cmd == "page":
            self.view = value
            if value == 2:
                a.dashboard()
            if value == 3:
                a.map_window()
            if value == 4:
                a.open_lights()
        elif cmd == "classic":
            a.set_style(True)
            return
        elif cmd == "demo":
            a.demo()
        elif cmd == "scenario" and value in tm.SCENARIOS and a.state == "Демо":
            a.set_scenario(value)
        elif cmd == "check":
            if a.scan_event:
                a.stop_map()
            elif a.state in ("Демо", "Подключено") and not a.live:
                a.map_window()
                a.start_map()
        elif (
            cmd == "connect"
            and sys.platform == "win32"
            and a.link_button.cget("state") == "normal"
        ):
            a.connection()
        elif cmd == "read" and a.connect_button.cget("state") == "normal":
            a.start_diagnostics()
        elif cmd == "frm" and a.state == "Подключено":
            a.request_lights()
        elif (
            cmd == "details"
            and a.state == "Подключено"
            and 0 <= value < len(a.fault_items)
        ):
            a.fault_list.selection_clear(0, "end")
            a.fault_list.selection_set(value)
            a.details()
        elif (
            cmd == "archive"
            and not s["private"]
            and a.state == "Подключено"
            and a.diag_report
            and s.get("active")
        ):
            a.garage.remember(
                a.report_time, [fault_code(r) or "?" for r in a.fault_items]
            )
        elif cmd == "usb":
            a.scan()
        elif cmd == "journal":
            a.show_journal()
        elif cmd == "update":
            a.update_action()
        elif cmd == "pdf":
            a.report_dialog()
        elif cmd == "remove" and a.state == "Демо" and a.diag_report:
            if value == -1:
                a.remove_demo(True)
            elif 0 <= value < len(a.fault_items):
                a.fault_list.selection_clear(0, "end")
                a.fault_list.selection_set(value)
                a.remove_demo(False)
        elif cmd == "search" and 0 <= value < len(a.fault_items):
            a.search_fault(fault_code(a.fault_items[value]))
        elif cmd == "guide":
            self.web.evaluateJavaScript_completionHandler_(
                "dictionary(" + json.dumps(handbook.CODES) + ")", None
            )
        elif cmd in ("record", "stop", "csv", "play"):
            a.dashboard()
            {
                "record": a.begin_live,
                "stop": a.stop_live,
                "csv": a.export_trip,
                "play": a.replay,
            }[cmd]()
        elif cmd in ("scene", "lamp", "clear"):
            a.open_lights()
            if cmd == "clear":
                a.stop_preview()
            elif cmd == "scene" and value in lighting.EFFECTS:
                a.play_scene(value)
            elif cmd == "lamp" and value in [
                p.format(side) for p in lighting.OUTPUTS for side in lighting.SIDES
            ]:
                a.toggle_lamp(value)
        elif cmd == "spec" and (a.state == "Демо" or a.car_key()):
            try:
                paint.save_spec(s, a.car_key(), a.state == "Демо", *value)
                a.garage.save()
            except ValueError as exc:
                messagebox.showerror("Профиль", str(exc), parent=a.root)
        elif cmd in ("snow", "private", "large", "dark", "color"):
            if cmd == "dark":
                s["theme"] = s["winter_theme"] = "Синяя" if value else "Зимняя"
            elif cmd == "color" and value in (*paint.NAMES, "Авто"):
                if a.car_key():
                    saved = s.setdefault("paint_by_vin", {})
                    if value == "Авто":
                        saved.pop(a.car_key(), None)
                    else:
                        saved[a.car_key()] = value
                elif a.state == "Демо" and value in paint.NAMES:
                    s["demo_paint"] = value
                else:
                    s["preview_paint"] = value
            elif cmd != "color":
                s[cmd] = bool(value)
            if cmd == "private" and value:
                for key in ("garage", "pdf", "details"):
                    if a.opened(key):
                        a.windows[key].destroy()
                if "/dev/" in a.usb.cget("text"):
                    a.usb.config(text="USB • последовательный порт найден")
            a.garage.save()
            a.display_identity()
            a.update_car()
            a.layout()
        elif cmd == "save" and not s["private"]:
            name, km, photo = value
            path = s["cars"].get(name, {}).get("photo", "")
            if photo:
                path = filedialog.askopenfilename(
                    parent=a.root, filetypes=[("Фото", "*.png *.jpg *.jpeg")]
                )
                if not path:
                    return
            try:
                a.garage.store(name, km, path)
            except (ValueError, OSError) as exc:
                messagebox.showerror("Гараж", str(exc), parent=a.root)
        a.current_page = "web"
        self.last = None
