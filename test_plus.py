import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_winter as ui


class GearTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "drive.csv"
        self.gear = ui.Gear19()
        self.gear.start("demo")
        self.gear.set(marks=[22])
        with patch.object(ui.filedialog,"asksaveasfilename",return_value=self.path):
            self.gear.export(None)

    def test_roundtrip(self):
        d=ui.load_gear_csv(self.path)
        self.assertEqual(d["rows"],self.gear.data["rows"])
        self.assertEqual(d["events"],[20,65])
        self.assertEqual(d["marks"],[22])
        self.assertIn("Учебный пример",ui.gear_report(d))
        self.assertIn("2 → 3",ui.gear_report(d))

    def test_bad_rows_do_not_replace_session(self):
        original=self.path.read_text("utf-8-sig").splitlines()
        for col,val in [(1,"nan"),(2,"9"),(3,"-300"),(4,"inf"),(5,"=1+1"),(6,"-5"),(8,"3"),(0,"GS19 · автомобиль")]:
            fields=original[2].split(";")
            fields[col]=val
            self.path.write_text("\n".join(original[:2]+[";".join(fields)]),"utf8")
            with patch.object(ui.filedialog,"askopenfilename",return_value=self.path):
                ui.gear_file_action(self.gear,None,"import")
            self.assertEqual(len(self.gear.data["rows"]),90)
            self.assertIn("отменена",self.gear.data["status"])

    def test_missing_data_and_time_gaps(self):
        self.assertEqual(ui.events19([[0,2],[4,3],[5,2],[6,None],[7,3]]),[])
        self.assertIsNone(ui.get19([{"STAT_GETRIEBETEMPERATUR_WERT":50,"STAT_GETRIEBETEMPERATUR_EINH":"F"}],ui.G19[1]))

    def test_failed_connection_preserves_log(self):
        previous=self.gear.data["rows"]
        with patch.object(ui.th19.Thread,"start",lambda thread:thread.run()),patch("ediabas_client._prepare_api_path",side_effect=RuntimeError("test")):
            self.gear.start("log")
        self.assertIs(self.gear.data["rows"],previous)
        self.assertFalse(self.gear.data["busy"])
        self.assertEqual(self.gear.data["source"],"Учебный пример")

    def test_compare_separate_controllers(self):
        history={}
        ui.compare20("GS19",[dict(F_CODE="4F82")],history)
        self.assertIn("пропущено",ui.compare20("GS19",[{}],history))
        self.assertIn("Первое",ui.compare20("MASK60",[dict(F_ANZ=0)],history))
        self.assertIn("Не встретились: 4F82",ui.compare20("GS19",[dict(F_ANZ=0)],history))

    def test_forward_changes(self):
        rows=[[0,1],[1,2],[2,3],[3,2],[4,7],[5,1],[8,2],[9,None],[10,4]]
        self.assertEqual(ui.shifts19(rows),[1,2,3])
        self.assertEqual(ui.events19(rows),[2])

    def test_adaptations_roundtrip(self):
        raw=[[1,"10 FF 00"],[2,"Нет данных"]]
        self.gear.set(rows=[],raw=raw,source="GS19 · автомобиль")
        with patch.object(ui.filedialog,"asksaveasfilename",return_value=self.path):
            self.gear.export(None)
        data=ui.load_gear_csv(self.path)
        self.assertEqual(data["raw"],raw)
        self.assertEqual(data["rows"],[])
        self.assertIn("10 FF 00",ui.gear_report(data))

    def test_reject_invalid_adaptations(self):
        for v in ("1;FF 0","1;=1+1","2;01","1;AA;BB","1;AA\nGS19 · автомобиль;1;FF"):
            self.path.write_text("Источник;Группа;HEX\nGS19 · автомобиль;"+v,"utf8")
            with self.assertRaises(ValueError):
                ui.load_gear_csv(self.path)

    def test_service_report(self):
        d=ui.load_gear_csv(self.path)
        report=ui.gear_report(d)
        self.assertIn("3 → 2",report)
        self.assertIn("Δ мотора",report)
        self.assertIn("2 → 3",report)

    def test_six_gear_demo(self):
        self.gear.start("cycle")
        d=self.gear.data
        self.assertEqual([d["rows"][i][1] for i in [0]+d["shifts"]],[1,2,3,4,5,6,5,4,3,2,1])
        self.assertEqual(d["events"],[24])
        with patch.object(ui.filedialog,"asksaveasfilename",return_value=self.path):
            self.gear.export(None)
        self.assertEqual(ui.load_gear_csv(self.path)["rows"],d["rows"])
