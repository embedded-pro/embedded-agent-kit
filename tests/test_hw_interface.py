"""hw_interface.py: requirement IDs and the pin needs against a board's board.json."""
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "hw-interface"))
import hw_interface as H  # noqa: E402

BOARD = {
    "board": "demo", "revision": "A", "hardware_id": 2,
    "functions": {
        "IMU_SCK": {"pin": "PA5", "pad": "11", "signal": "SPI1_SCK", "peripheral": "SPI1", "interrupt": None,
                    "group": "imu"},
        "BTN": {"pin": "PB5", "pad": "45", "signal": "EXTI5", "peripheral": None, "interrupt": "EXTI5",
                "group": None},
        "LED": {"pin": "PA15", "pad": "42", "signal": "GPIO", "peripheral": None, "interrupt": None, "group": None},
        "SWDIO": {"pin": "PA13", "pad": "37", "signal": "SYS_JTMS-SWDIO", "peripheral": "SYS", "interrupt": None,
                  "group": None},
        "SPARE": {"pin": "PC1", "pad": "9", "signal": "GPIO", "peripheral": None, "interrupt": None, "group": None},
    },
}
NEEDS = "# function signals group\nIMU_SCK SPI{n}_SCK imu\nBTN EXTI\nLED GPIO\nSWDIO PA13\n"


class HwInterface(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())
        (self.dir / "board.json").write_text(json.dumps(BOARD))

    def check(self, needs):
        (self.dir / "pin-needs.txt").write_text(needs)
        return H.check(self.dir / "pin-needs.txt", self.dir / "board.json")[1:]

    def test_needs_met(self):
        errors, warnings = self.check(NEEDS)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("SPARE", warnings[0])

    def test_planted_wrong_pin_fails(self):
        errors, _ = self.check(NEEDS.replace("IMU_SCK SPI{n}_SCK", "IMU_SCK SPI{n}_MISO"))
        self.assertEqual(len(errors), 1)
        self.assertIn("SPI1_SCK", errors[0])
        errors, _ = self.check(NEEDS.replace("SWDIO PA13", "SWDIO PA14"))
        self.assertIn("PA13", errors[0])
        errors, _ = self.check(NEEDS + "MISSING GPIO\n")
        self.assertIn("MISSING is not on the board", errors[0])

    def test_interrupt_need_needs_a_line(self):
        errors, _ = self.check(NEEDS.replace("LED GPIO", "LED EXTI"))
        self.assertIn("LED", errors[0])

    def test_requirement_ids(self):
        (self.dir / "reqs.md").write_text("| ID | Requirement |\n|---|---|\n| REQ-MOTOR-001 | The motor shall stop. |\n"
                                          "| REQ-BLE-002 | Advertise. |\n\nSee REQ-MOTOR-001.\n")
        found, errors = H.ids(self.dir)
        self.assertEqual((found, errors), (["REQ-BLE-002", "REQ-MOTOR-001"], []))
        (self.dir / "more.md").write_text("## REQ-MOTOR-001 again\n\nAlso REQ-12 and REQ-motor-1.\n")
        _, errors = H.ids(self.dir)
        self.assertTrue(any("also defined" in e for e in errors))
        self.assertTrue(any("REQ-12 is not" in e for e in errors))

    def test_cli(self):
        (self.dir / "pin-needs.txt").write_text(NEEDS)
        self.assertEqual(H.main(["check", str(self.dir / "pin-needs.txt"), str(self.dir / "board.json")]), 0)
        self.assertEqual(H.main(["ids", str(self.dir)]), 0)
        self.assertEqual(H.main([]), 2)


if __name__ == "__main__":
    unittest.main()
