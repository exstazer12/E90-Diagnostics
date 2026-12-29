import unittest
from unittest.mock import Mock, patch
import ediabas_client as client
from main import App


class DiagnosticsTests(unittest.TestCase):
    def test_search_only_code(self):
        app = App.__new__(App)
        app.diag_busy = False
        app.fault_list = Mock()
        app.fault_list.curselection.return_value = (0,)
        app.fault_items = [{"F_CODE": 0x2A82, "F_ORT_TEXT": "private", "VIN": "private"}]
        with patch("webbrowser.open_new_tab") as browser:
            app.search_selected_fault()
            browser.assert_called_once_with("https://www.google.com/search?q=BMW+E90+2A82")
            app.fault_items = [{"F_CODE": "2A82&vin=private"}]
            app.search_selected_fault()
            self.assertEqual(browser.call_count, 1)
            app.fault_items = []
            self.assertFalse(app.selected_code())

    def test_api_path(self):
        with patch.object(client, "find_library", return_value=None) as lookup, \
                patch("os.path.isfile", return_value=True), \
                patch.dict("os.environ", {"PATH": "original"}):
            client._prepare_api_path()
            expected = r"C:\EDIABAS\BIN" + client.os.pathsep + "original"
            self.assertEqual(client.os.environ["PATH"], expected)
            lookup.return_value = "configured"
            client._prepare_api_path()
            self.assertEqual(client.os.environ["PATH"], expected)

    @patch.object(client, "_prepare_api_path")
    def test_read(self, prepare):
        session = Mock()
        ecu = Mock()
        ecu.get_jobs.return_value = dict.fromkeys(["IDENT", "FS_LESEN", "FS_LOESCHEN"])
        result = ecu.job.return_value
        result.jobstatus = ""
        result.as_dicts.return_value = [{"META": 1}, {"JOB_STATUS": "OKAY"}, {"F_CODE": 42}]
        modules = {"pydiabas": Mock(PyDIABAS=Mock(return_value=session)),
                   "pydiabas.ecu": Mock(ECU=Mock(return_value=ecu))}
        session.__enter__ = Mock(return_value=session)
        session.__exit__ = Mock(return_value=False)
        with patch.dict("sys.modules", modules), patch.object(client, "os", name="nt") as platform, patch.object(client, "sys", maxsize=2**31-1):
            platform.name = "nt"
            report = client.read_engine_diagnostics()
            self.assertEqual(report["faults"], [{"F_CODE": 42}])
            self.assertFalse(report["clear_selected_supported"] or report["clear_all_supported"])
            self.assertEqual([c.args[1] for c in ecu.job.call_args_list], ["IDENT", "FS_LESEN"])
            for rows in ([], [{"JOB_STATUS": "ERROR"}], [{"F_ANZ": 2}]):
                result.as_dicts.return_value = [{}, *rows]
                with self.assertRaises(RuntimeError):
                    client.read_engine_diagnostics()
            result.as_dicts.return_value = [{}, {"F_ANZ": 0}]
            self.assertEqual(client.read_engine_diagnostics()["faults"], [])

    def test_no_writes(self):
        for code in (None, 42):
            with self.assertRaises(RuntimeError):
                client.clear_engine_faults(code)

    def test_monitor_disconnect(self):
        import queue
        from contextlib import nullcontext
        from main import monitor
        events = queue.Queue()
        commands = queue.Queue()
        commands.put('stop')
        with patch.object(client, 'engine_session', return_value=nullcontext((None,None,{}))), \
                patch.object(client, 'identify', return_value=[{'TYPE': 'DME'}]) as identify:
            monitor(commands, events)
            self.assertEqual(events.get_nowait()[0], 'reply')
            self.assertEqual(events.get_nowait(), ('end', ''))
            identify.assert_called_once()

    def test_no_reply(self):
        import queue
        from contextlib import nullcontext
        from main import monitor
        events = queue.Queue()
        with patch.object(client, 'engine_session', return_value=nullcontext((None,None,{}))), \
                patch.object(client, 'identify', side_effect=RuntimeError('IFH-0009')):
            monitor(queue.Queue(), events)
            kind, message = events.get_nowait()
            self.assertEqual(kind, 'end')
            self.assertIn('кабель', message)
            self.assertTrue(events.empty())

    def test_ports(self):
        ports = Mock()
        fake = {'serial': Mock(), 'serial.tools': Mock(), 'serial.tools.list_ports': ports}
        with patch.dict('sys.modules', fake), patch.object(client, 'os') as system, \
                patch('configparser.ConfigParser.read', return_value=['OBD.INI']), \
                patch('configparser.ConfigParser.get', return_value='COM4'):
            system.name = 'nt'
            system.environ = {}
            ports.comports.return_value = []
            self.assertEqual(client.cable_status()[1:], (False, False))
            port = Mock(vid=1027, device='COM5')
            ports.comports.return_value = [port]
            self.assertIn('COM4', client.cable_status()[0])
            self.assertEqual(client.cable_status()[1:], (False, True))
            port.device = 'COM4'
            self.assertEqual(client.cable_status()[1:], (True, True))
            system.name = 'posix'
            self.assertEqual(client.cable_status()[1:], (None, True))
            ports.comports.return_value = [Mock(vid=None, hwid='Bluetooth')]
            self.assertFalse(client.cable_status()[2])

    def test_identity(self):
        ecu = Mock()
        jobs = {k:k for k in ('C_FG_LESEN','AIF_LESEN','SERIENNUMMER_LESEN')}
        link = (None, ecu, jobs)
        def result(row):
            value = Mock(jobstatus='OKAY')
            value.as_dicts.return_value = [{},row]
            return value
        ecu.job.side_effect = [result({'FG_NR':'AB12345'}),
                               result({'AIF_FG_NR_LANG':'WBA1234567AB12345','AIF_SERIEN_NR':'TESTER'}),
                               result({'SERIENNUMMER':'00034'})]
        self.assertEqual(client.vehicle_identity(link,[{'ID_BMW_NR':'76543'}]),
                         ('WBA1234567AB12345','00034','76543'))
        ecu.job.side_effect = [result({'FG_NR':'AB12345'}),RuntimeError(),RuntimeError()]
        vin, serial, _ = client.vehicle_identity(link,[{'AIF_SERIEN_NR':'TESTER'}])
        self.assertIn('7 знаков',vin)
        self.assertEqual(serial,'нет данных')
        self.assertEqual(client.vehicle_identity((None,None,{}),[{'VIN':'WBA1234567AB12345','FG_NR':'AB99999'}])[0],
                         'данные расходятся')
