import queue
import tempfile
import threading
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import handbook
import main
import telemetry as tm
from garage import Garage


class FeatureTests(unittest.TestCase):
    def result(self, row):
        r = Mock(jobstatus="OKAY")
        r.as_dicts.return_value = [{}, row]
        return r

    def test_dictionary(self):
        self.assertEqual(handbook.search("p0301")[0][0], "P0301")
        self.assertEqual(len(handbook.search("бедная смесь")), 2)
        self.assertFalse(handbook.search("2A82"))
        for row in tm.demo_rows(tm.SCENARIOS[0])["faults"]:
            self.assertTrue(handbook.frame(row))
            self.assertIn(handbook.generic(row), handbook.CODES)
        self.assertEqual(handbook.status({}), "Нет данных")
        self.assertFalse(handbook.frame({}))
        self.assertIsNone(tm.demo_rows(tm.SCENARIOS[3]))
        self.assertEqual(tm.demo_rows(tm.SCENARIOS[1])["faults"], [])

    def test_frame(self):
        ecu = Mock()
        key = "FS_LESEN_FREEZE_FRAME"
        link = (None, ecu, {key: key})
        row = {"F_ORT_NR": 43}
        ecu.job.return_value = self.result({"F_ORT_NR": 44, "F_FF1_WERT": 15})
        self.assertFalse(tm.freeze(link, row))
        ecu.job.return_value = self.result(
            {"F_ORT_NR": 43, "F_FF1_WERT": 0, "F_FF1_TEXT": "rpm", "VIN": "private"}
        )
        data = tm.freeze(link, row)
        self.assertNotIn("VIN", data)
        self.assertEqual(handbook.frame(data), ["rpm  0"])
        self.assertEqual(tm.freeze(link, {"F_CODE": "P0300"}), {})

    def test_series(self):
        ecu = Mock()
        jobs = {x[0]: x[0] for x in tm.SENSORS.values()}
        ecu.job.side_effect = [
            self.result({"STAT_MOTORDREHZAHL_WERT": 0}),
            self.result({"STAT_MOTORTEMPERATUR_WERT": 2000}),
            self.result({"STAT_UBATT_WERT": 12.5}),
        ]
        self.assertEqual(tm.sample((None, ecu, jobs)), (0, None, 12.5) + (None,) * 20)
        self.assertEqual(tm.sample((None, ecu, {})), (None,) * 23)

    def test_scan_cancel(self):
        commands = queue.Queue()
        token = threading.Event()
        commands.put(("scan", token))
        commands.put("stop")
        events = queue.Queue()
        with (
            patch.object(
                main.client,
                "engine_session",
                return_value=nullcontext((None, None, {})),
            ),
            patch.object(main.client, "identify", return_value=[]),
            patch.object(tm, "scan_module", side_effect=lambda *_: token.set()) as poll,
        ):
            main.monitor(commands, events)
            poll.assert_called_once()
            self.assertIn(("scan_end", token), list(events.queue))

    def test_garage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cars.json"
            g = Garage(path)
            g.store("A", "23", "photo.png")
            g.remember("today", ["P0301"])
            g.store("B", "99", "")
            data = Garage(path).data
            self.assertEqual(data["cars"]["A"]["history"][0][-1], ["P0301"])
            self.assertFalse(data["cars"]["B"]["history"])

    def test_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trip.csv"
            rows = [(0, 0, None, 12), (1, 900, 60, 14.4)]
            tm.save_trip(path, rows, "demo")
            self.assertEqual(tm.load_trip(path), (rows, "demo"))
            for bad in ([(0, 1, 1, float("nan"))], [(2, 0, 1, 1), (1, 0, 1, 1)]):
                tm.save_trip(path, bad, "ecu")
                with self.assertRaises(ValueError):
                    tm.load_trip(path)

    def test_report(self):
        from report_pdf import save_report

        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "test.pdf"
            save_report(
                file,
                tm.demo_rows(tm.SCENARIOS[0])["faults"],
                "today",
                True,
                "Проверка отчёта",
            )
            self.assertTrue(file.read_bytes().startswith(b"%PDF"))
