"""Embedded Windows UI using an x86 WebView2 child surface and private pipes."""

import json
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path


class Surface:
    def __init__(self, bridge):
        self.bridge = bridge
        root = bridge.app.root
        self.frame = tk.Frame(root, bg="#edf3fc")
        self.frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        root.update_idletasks()
        self.outbox = queue.Queue()
        self.waiting = True
        self.deadline = time.monotonic() + 25
        self.failed = False
        folder = (
            Path(sys.executable).parent
            if getattr(sys, "frozen", False)
            else bridge.assets.parent / "dist"
        )
        host = folder / "webview" / "WinterHost.exe"
        try:
            self.child = subprocess.Popen(
                [
                    str(host),
                    str(self.frame.winfo_id()),
                    str(bridge.assets / "winter.html"),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                encoding="utf-8",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except OSError:
            self.child = None
            self.failed = True
            return
        self.frame.bind("<Destroy>", lambda _: self.shutdown())
        for fn in (self.read, self.write):
            threading.Thread(target=fn, daemon=True).start()

    def shutdown(self):
        self.outbox.put(None)
        if self.child and self.child.poll() is None:
            try:
                self.child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.child.terminate()

    def read(self):
        for line in self.child.stdout:
            try:
                payload = json.loads(line)
                if isinstance(payload, list) and len(payload) == 2:
                    if payload[0] == "ready":
                        self.waiting = False
                    self.bridge.pending.append(payload)
            except ValueError:
                continue

    def write(self):
        try:
            for script in iter(self.outbox.get, None):
                self.child.stdin.write(script + "\n")
                self.child.stdin.flush()
        except OSError:
            pass
        finally:
            self.child.stdin.close()

    def setHidden_(self, hidden):
        if hidden:
            self.frame.place_forget()
        else:
            self.frame.place(x=0, y=0, relwidth=1, relheight=1)
            self.frame.lift()

    def isLoading(self):
        if (
            self.failed
            or self.child.poll() is not None
            or (self.waiting and time.monotonic() > self.deadline)
        ):
            self.failed = True
            self.setHidden_(True)
            self.bridge.visible = False
            a = self.bridge.app
            a.show_page("body")
            a.update_label.config(
                text="Не удалось открыть Winter Studio. Проверь Microsoft Edge WebView2 Runtime."
            )
            return True
        return self.waiting

    def evaluateJavaScript_completionHandler_(self, script, _callback):
        if not self.failed and not self.waiting:
            self.outbox.put(script)
