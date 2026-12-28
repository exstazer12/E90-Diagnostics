import unittest
from unittest.mock import Mock, patch

import lighting as lights


class TestLights(unittest.TestCase):
    def test_generations(self):
        for profile, part, variant, expected in [
            ("frm_87.prg", "", "", "FRM1"),
            ("FRM_70", "9166709", "", "FRM2"),
            ("FRM_70", "61356827064", "", "FRM3"),
            ("FRM_70", "", "FRM III E90", "FRM3"),
            ("FRM_70", "", "", "FRM2 или FRM3"),
            ("FRM_87", "9166709", "", "Данные расходятся"),
            ("FRM_70", "9166709", "FRM3", "Данные расходятся"),
            ("OTHER", "", "", "Не определён"),
        ]:
            self.assertEqual(lights.classify(profile, part, variant), expected)

    def test_status(self):
        key = "STAT_AUSGANG_AL_LINKS_EIN"
        self.assertEqual(lights.decode([{key: 0}]), {"AL_LINKS": False})
        self.assertEqual(lights.decode([{key: "1"}]), {"AL_LINKS": True})
        self.assertFalse(lights.decode([{key: 2}]))
        self.assertFalse(lights.decode([{key: 0}, {key: 1}]))

    def test_read_only(self):
        ecu = Mock()
        ecu.get_jobs.return_value = list(lights.READS) + [
            "STEUERN_LAMPEN_DIGITAL",
            "RESET",
        ]

        def read(_, job):
            result = Mock(jobstatus="OKAY")
            row = {
                "C_FA_LESEN": {
                    "SPEICHER_STATUS": "BELEGT",
                    "FAHRZEUGAUFTRAG": "E90_#0305&ALB4%0A35*VC31$1CA",
                },
                "IDENT": {"ID_BMW_NR": "9166709"},
                "STATUS_ECU_VARIANTE": {"STAT_VARIANTEN_BEZEICHNUNG": "FRM II"},
                "STATUS_LAMPEN_DIGITAL": {"STAT_AUSGANG_AL_LINKS_EIN": 1},
            }[job]
            result.as_dicts.return_value = [{"VARIANTE": "FRM_70"}, row]
            return result

        ecu.job.side_effect = read
        with patch.dict(
            "sys.modules", {"pydiabas.ecu": Mock(ECU=Mock(return_value=ecu))}
        ):
            snap = lights.probe(None)
        self.assertEqual(snap.generation, "FRM2")
        self.assertEqual(snap.paint_code, "A35")
        self.assertTrue(snap.outputs["AL_LINKS"])
        self.assertEqual(
            [x.args[1] for x in ecu.job.call_args_list],
            ["IDENT", "STATUS_ECU_VARIANTE", "STATUS_LAMPEN_DIGITAL", "C_FA_LESEN"],
        )

    def test_preview(self):
        valid = {
            pattern.format(side) for pattern in lights.OUTPUTS for side in lights.SIDES
        }
        for effect in lights.EFFECTS:
            frames = [lights.preview(effect, n) for n in range(8)]
            self.assertTrue(all(f <= valid for f in frames))
            self.assertTrue(any(frames))
            self.assertNotEqual(frames[0], frames[-1])
