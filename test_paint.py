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
