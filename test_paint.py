import unittest
import paint


class PaintTest(unittest.TestCase):
    def test_isolation(self):
        vin = "WBA12345678901234"
        settings = {"paint_by_vin": {paint.key(vin): "Красный"}}
        self.assertNotIn(vin, str(settings))
        self.assertEqual(paint.resolve(settings, vin, "A35"), "Красный")
        for other in ("WBA22345678901234", "…8901234 (7 знаков)", ""):
            self.assertEqual(paint.resolve(settings, other, "A35"), "Синий")
            self.assertIsNone(paint.resolve(settings, other, "ZZZ"))

    def test_missing_and_conflicting(self):
        for value in ("", "%0A35%0300", "%0A351"):
            self.assertFalse(
                paint.order_code(
                    [dict(FAHRZEUGAUFTRAG=value, SPEICHER_STATUS="BELEGT")]
                )
            )
        self.assertFalse(
            paint.order_code(
                [dict(FAHRZEUGAUFTRAG="%0A35", SPEICHER_STATUS="UNBELEGT")]
            )
        )

    def test_per_vin_engine_profiles(self):
        from garage import Garage
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as d:
            g = Garage(Path(d) / "garage.json")
            a, b = map(paint.key, ("WBA12345678901234", "WBA22345678901234"))
            paint.save_spec(g.data, a, False, "BMW 325i", "2.5", "218", "Бензин")
            paint.save_spec(g.data, b, False, "320d", "2,0", "177", "Дизель")
            paint.save_spec(g.data, "", True, "330i", "3", "", "Бензин")
            g.save()
            saved = Garage(g.path).data
            self.assertEqual(
                paint.spec_labels(paint.vehicle_spec(saved, a)),
                ("BMW 325i", "2,5 л · 218 л. с. · Бензин"),
            )
            self.assertEqual(paint.vehicle_spec(saved, b)["fuel"], "Дизель")
            self.assertEqual(paint.vehicle_spec(saved, ""), {})
            self.assertEqual(paint.vehicle_spec(saved, "", True)["model"], "330i")
            self.assertNotIn("WBA", g.path.read_text(encoding="utf-8"))

    def test_no_vehicle_assumptions(self):
        settings = {}
        paint.save_spec(settings, "", False, "325i", "2,5", "", "Бензин")
        self.assertEqual(settings, {})
        with self.assertRaises(ValueError):
            paint.save_spec(settings, "x", False, "320d", "2,0", "-1", "Дизель")
        self.assertEqual(paint.spec_labels({}), ("BMW E90", ""))

    def test_palette(self):
        from PIL import Image

        silver = Image.new("RGB", (10, 10), (160, 177, 200))
        red = Image.new("RGB", (10, 10), (115, 15, 32))
        self.assertEqual(
            len(
                {
                    paint.render_scene(silver, red, name).getpixel((7, 6))
                    for name in paint.NAMES
                }
            ),
            9,
        )
        self.assertIs(paint.render_scene(silver, red, None), silver)
