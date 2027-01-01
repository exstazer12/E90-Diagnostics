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
