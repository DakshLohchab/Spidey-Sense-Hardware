"""Independent checks on the calculation examples and missing-data policy."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from power_budget import ROOT, loaded, read_inputs, render, scenarios


class PowerBudget(unittest.TestCase):
    def setUp(self):
        self.v = read_inputs()

    def test_fixed_terminal_example(self):
        vin, amps = loaded(3.0, 3.3, .85, 0)
        self.assertAlmostEqual(vin, 3.0)
        self.assertAlmostEqual(amps, 1.294117647)
        self.assertAlmostEqual(vin * amps - 3.3, .582352941)

    def test_sag_and_conservation(self):
        vin, amps = loaded(3, 3.3, .85, .205)
        self.assertGreater(vin, 1.5)
        self.assertAlmostEqual(vin + amps * .205, 3)
        self.assertAlmostEqual(3 * amps, 3.3 / .85 + amps**2 * .205)
        self.assertIn("Reject this point", render(self.v | {"cell_demo": .06}))

    def test_reject_impossible(self):
        for args in [(3, 3.3, .85, 1), (0, 1, .8, 0), (3, 1, 0, 0),
                     (3, 1, 1.1, 0), (3, -1, 1, 0), (3, 1, 1, -.01)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                loaded(*args)

    def test_one_active_driver(self):
        # Synthetic supply loads only. Never count the active channel twice.
        rows = list(scenarios(self.v | {"driver_off": 1, "lra": 100, "erm": 200}))
        self.assertAlmostEqual(rows[2][1] - rows[1][1], 99)
        self.assertAlmostEqual(rows[3][1] - rows[1][1], 199)
        self.assertAlmostEqual(rows[1][1] - rows[0][1], 4 * (2.5 - .8))
        self.assertEqual(list(scenarios(self.v)), list(scenarios(self.v | {"esp_cap": 900})))

    def test_no_silent_zeros(self):
        for _, _, pending in scenarios(self.v):
            self.assertIn("devkit", pending)
            self.assertIn("pulls", pending)
        for key in ("lra", "erm", "usable_energy", "cutoff", "efficiency", "module_capacity"):
            self.assertIsNone(self.v[key])
        self.assertIn("lra", list(scenarios(self.v))[2][2])
        self.assertIn("erm", list(scenarios(self.v))[3][2])

    def test_units_and_saved_worksheet(self):
        output = render(self.v)
        for value in ("66.0 mA", "155.1 mA", "3.258 V", "0.095 V", "3.163 V"):
            self.assertIn(value, output)
        self.assertEqual(output, (ROOT / "docs/power_budget.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
