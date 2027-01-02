"""Independent checks on the calculation examples and missing-data policy."""
import csv
import io
import sys
import tempfile
from itertools import product
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from power_budget import ROOT, allocation, example_loads, loaded, read_inputs, render, scenarios, sweep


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

    def test_allocation_does_not_double_count(self):
        for controller, expected in [(None, 486.057), (300, 486.057), (500, 486.057), (650, 336.057)]:
            for overhead in (None, 20):
                with self.subTest(controller=controller, overhead=overhead):
                    v = self.v | {"esp_stream": controller, "devkit": overhead}
                    remaining, reserve, missing = allocation(v)
                    self.assertAlmostEqual(remaining, expected - (overhead or 0))
                    self.assertEqual(reserve, 650 if controller == 650 else 500)
                    self.assertEqual("esp_stream" in missing, controller is None)
                    self.assertEqual("devkit" in missing, overhead is None)
                    self.assertIn(f"{remaining:.3f} mA remains", render(v))
                    _, actual, pending = list(scenarios(v))[1]
                    self.assertAlmostEqual(actual, 13.943 + (controller or 0) + (overhead or 0))
                    self.assertCountEqual(missing, pending)

    def test_whole_board_alternative(self):
        v = self.v | {"devkit_stream_total": 550, "pulls": 2, "breakouts": 3}
        rows = list(scenarios(v))
        self.assertAlmostEqual(rows[1][1], 568.943)
        self.assertFalse(rows[1][2])
        self.assertAlmostEqual(allocation(v)[0], 431.057)
        self.assertIn("devkit", rows[0][2])
        self.assertIn("devkit", rows[4][2])
        for key in ("devkit", "esp_stream"):
            with self.assertRaises(ValueError):
                render(v | {key: 1})

    def test_input_validation(self):
        src = (ROOT / "docs/power_inputs.csv").read_text()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "inputs.csv"
            for original, bad in [("500,mA", "500,A"), ("47,uF", "47,mF"),
                                  ("0.085,ohm", "85,mohm"), ("0.85,fraction", "85,fraction"),
                                  ("esp_stream,,mA", "esp_stream,0,mA"),
                                  ("esp_stream,,mA,unknown", "esp_stream,,mA,measured"),
                                  ("500,mA", "nan,mA"), ("500,mA", "-1,mA")]:
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    path.write_text(src.replace(original, bad))
                    read_inputs(path)

    def test_no_invented_runtime_or_peak(self):
        for key in ("startup", "erm_start", "overdrive", "stall", "calibration"):
            self.assertIsNone(self.v[key])
        for v in (self.v, self.v | {"usable_energy": 8, "efficiency": .9}):
            output = render(v)
            self.assertIn("No runtime estimate", output)
            self.assertNotRegex(output, r"(?i)\d\s*(h|hr|hour|min|day)s?\b")
            self.assertEqual(output.count("| TBD |"), 6)

    def test_sag_benchmarks(self):
        for voc, ma, volts in [(3.2, 602.136, 3.042488), (3.2, 747.136, 3.001916),
                               (3.2, 1000, 2.928201), (3.3, 747.136, 3.108721)]:
            vin, amps = loaded(voc, 3.3 * ma / 1000, .85, .205)
            self.assertAlmostEqual(vin, volts, places=6)
            self.assertAlmostEqual(amps, (voc - vin) / .205)
        for args in [(2, 1, 1, 1), (float("inf"), 1, .9, 0), (3, float("nan"), .9, .1)]:
            with self.assertRaises(ValueError):
                loaded(*args)

    def test_independent_load_examples(self):
        loads = list(example_loads(self.v))
        self.assertAlmostEqual(loads[0][2], 190.92192)
        for i, active in enumerate([50, 100, 200, 350], 1):
            self.assertEqual(loads[i][:2], ("TX", active))
            self.assertEqual(loads[i + 4][:2], ("allowance", active))
            self.assertAlmostEqual(loads[i][2], 402.136 + active)
            self.assertAlmostEqual(loads[i+4][2], 547.136 + active)
        self.assertEqual(loads[9], ("stress", None, 1000))
        self.assertEqual(loads, list(example_loads(self.v | {"esp_stream": 650, "erm": 250})))

    def test_sweep_coverage_and_energy(self):
        output = sweep(self.v)
        self.assertEqual(output, (ROOT / "docs/power_scenarios.csv").read_text())
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertEqual(len(rows), 450)
        axes = set()
        for row in rows:
            oc, r, eta, vin, amps, ma, heat, loss = (float(row[k]) for k in
                ("Voc_V", "loop_mohm", "eta", "U4_V", "pack_A_before_aux", "out_mA", "loop_W", "U4_loss_W"))
            axes.add((ma, oc, r, eta))
            self.assertEqual(row["pack_approval"], "HOLD")
            self.assertEqual(row["screen"], "below" if vin < 3 else "at_or_above")
            self.assertAlmostEqual(float(row["screen_mV"]), 1000 * vin - 3000, delta=.001)
            self.assertAlmostEqual(float(row["TI_condition_mV"]), 1000 * vin - 2700, delta=.001)
            self.assertAlmostEqual(oc - vin, amps * r / 1000, delta=1e-6)
            self.assertAlmostEqual(heat, (oc - vin) * amps, delta=2e-6)
            self.assertAlmostEqual(oc * amps, ma * .0033 + heat + loss, delta=4e-6)
            self.assertAlmostEqual(amps * vin * eta, ma * .0033, delta=3e-6)
        self.assertEqual(axes, set(product(
            [190.92192, 452.136, 502.136, 602.136, 752.136, 597.136, 647.136, 747.136, 897.136, 1000],
            [3, 3.2, 3.3, 3.7, 4.2], [120, 205, 255], [.8, .85, .9])))

    def test_output_droop_and_shared_path(self):
        for v in (self.v, self.v | {"oc_demo": 4.2}):
            output = render(v)
            for expected in ("5 mV", "3.158 V", "0.053 V", "3.200 V", "310.2 mA"):
                self.assertIn(expected, output)

    def test_units_and_saved_worksheet(self):
        output = render(self.v)
        for value in ("66.0 mA", "155.1 mA", "3.258 V", "0.095 V", "3.163 V"):
            self.assertIn(value, output)
        self.assertEqual(output, (ROOT / "docs/power_budget.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
