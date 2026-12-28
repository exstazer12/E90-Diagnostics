import json
import os
import tempfile
from pathlib import Path


class Garage:
    def __init__(self, path=None):
        self.path = path or Path.home() / ".e90-diagnostics" / "garage.json"
        self.data = {
            "cars": {},
            "active": "",
            "theme": "Красная",
            "large": False,
            "private": False,
        }
        if self.path.is_file():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded.get("cars"), dict):
                    self.data.update(loaded)
            except (OSError, ValueError, AttributeError):
                self.path = self.path.with_name("garage-recovered.json")

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", dir=self.path.parent, encoding="utf-8", delete=False
        ) as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(f.name, self.path)

    def store(self, name, km, photo):
        name = name.strip()
        if not name or len(name) > 48 or (km and not km.isdecimal()):
            raise ValueError(
                "Укажи название до 48 знаков и пробег в километрах цифрами."
            )
        entry = self.data["cars"].setdefault(name, {"history": []})
        entry.update(km=km, photo=photo)
        self.data["active"] = name
        self.save()

    def remember(self, stamp, codes):
        name = self.data["active"]
        if not name:
            return
        entry = self.data["cars"][name]
        entry["history"].insert(0, [stamp, entry["km"], list(codes)])
        del entry["history"][100:]
        self.save()
