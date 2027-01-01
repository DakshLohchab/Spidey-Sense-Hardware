"""Compare KiCad XML with the Stage 3.1 contract. No KiCad Python bindings needed."""
import csv
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# position, header, RX GPIO, enable GPIO, mux channel, JP1
PORTS = [
    ("F", "J2", 6, 12, 0, "1-2"),
    ("R", "J3", 7, 13, 1, "1-2"),
    ("B", "J4", 6, 15, 2, "2-3"),
    ("L", "J5", 7, 16, 3, "2-3"),
]
LOGIC, HAPTIC, GROUND = "3V3_L", "3V3_H", "GND"


def rows(filename):
    with (ROOT / "docs" / filename).open() as stream:
        return list(csv.DictReader(stream))


class Board:
    def __init__(self, name):
        xml = ET.parse(ROOT / "reports" / (name + ".xml"))
        self.parts = {c.get("ref"): c for c in xml.findall("components/comp")}
        self.pins = {}
        self.types = {}
        self.functions = {}
        for net in xml.findall("nets/net"):
            for node in net.findall("node"):
                ref, number = node.get("ref"), int(node.get("pin"))
                key = ref, number
                if key in self.pins:
                    raise ValueError(f"Duplicate XML endpoint {key}")
                self.pins[key] = net.get("name").removeprefix("/")
                self.types[key] = node.get("pintype")
                if ref.startswith("U"):
                    fn = ref, node.get("pinfunction")
                    if fn in self.functions:
                        raise ValueError(f"Duplicate module signal {fn}")
                    self.functions[fn] = key

    def signal(self, ref, function):
        return self.pins[self.functions[ref, function]]

    def endpoints(self, net):
        return {pin for pin, name in self.pins.items() if name == net}


class Wiring(unittest.TestCase):
    def setUp(self):
        self.h = Board("Hub")
        self.p = Board("Pod")
        self.cables = rows("cable.csv")

    def part(self, board, ref, value, left, right, optional=False):
        comp = board.parts[ref]
        self.assertEqual(comp.findtext("value"), value, ref)
        self.assertEqual(comp.find("property[@name='dnp']") is not None, optional, ref)
        self.assertEqual((board.pins[ref, 1], board.pins[ref, 2]), (left, right), ref)

    def test_erc_findings(self):
        # Compare with the reviewed findings. The raw reports still contain errors.
        for name, pins in [("Hub", [("U1", "14"), ("U1", "15"), ("U2", "7")]),
                           ("Pod", [("U1", "5"), ("U1", "6"), ("U2", "5")])]:
            report = (ROOT / "reports" / (name + ".rpt")).read_text()
            self.assertIn("Errors 3  Warnings 0", report)
            self.assertEqual(report.count("[power_pin_not_driven]"), 3)
            self.assertCountEqual(re.findall(r"Symbol (U[0-9]+) Pin ([0-9]+)", report), pins)

    def test_controller_and_reference_header(self):
        contract = {
            4: (4, "BCLK", "OUT"), 5: (5, "WS", "OUT"),
            6: (6, "DATA_FB", "IN"), 7: (7, "DATA_RL", "IN"),
            8: (12, "SDA", "OD"), 9: (15, "SCL", "OD"),
            10: (16, "BCLK", "IN"), 11: (17, "WS", "IN"),
            12: (18, "EN_F", "OUT"), 13: (19, "EN_R", "OUT"),
            14: (20, "RESET_N", "OUT"), 15: (8, "EN_B", "OUT"),
            16: (9, "EN_L", "OUT"),
        }
        modes = {"IN": "input", "OUT": "output", "OD": "open_collector"}
        mapping = rows("pinmap.csv")
        self.assertEqual(len(mapping), len(contract))
        self.assertEqual({int(r["GPIO"]): (int(r["reference_J1_only"]), r["net"], r["mode"])
                          for r in mapping}, contract)
        self.assertEqual({fn for ref, fn in self.h.functions if ref == "U1"},
                         {"5V", "GND"} | {f"GPIO{i}" for i in contract})
        for gpio, (_, net, mode) in contract.items():
            pin = self.h.functions["U1", f"GPIO{gpio}"]
            self.assertEqual(self.h.pins[pin], net)
            self.assertEqual(self.h.types[pin], modes[mode])

    def test_clock_fanout_and_audio(self):
        for pos, jack, _, _, ch, _ in PORTS:
            for offset, (source, contact) in enumerate([("BCLK", 2), ("WS", 4)]):
                resistor = f"R{2*ch + 1 + offset}"
                branch = f"{source}_{pos}"
                self.part(self.h, resistor, "33", source, branch)
                self.assertEqual(self.h.endpoints(branch), {(resistor, 2), (jack, contact)})
        self.part(self.h, "R9", "100k", "DATA_FB", GROUND)
        self.part(self.h, "R10", "100k", "DATA_RL", GROUND)
        self.part(self.p, "R1", "33", "MIC_SD", "AUDIO")
        self.assertEqual(self.p.endpoints("MIC_SD"), {("R1", 1), self.p.functions["U1", "SD"]})
        self.assertEqual(self.p.types[self.p.functions["U1", "SD"]], "tri_state")
        self.part(self.p, "C1", "100n", LOGIC, GROUND)

    def test_control_and_bias(self):
        for ref, straps in [("U2", ["A0", "A1", "A2"]), ("U3", ["AD0"])]:
            for signal in straps:
                self.assertEqual(self.h.signal(ref, signal), GROUND)
            for signal in ["SDA", "SCL"]:
                self.assertEqual(self.h.signal(ref, signal), signal)
        self.assertEqual(self.h.signal("U2", "RESET_N"), "RESET_N")
        self.part(self.h, "R11", "10k", "RESET_N", LOGIC)
        self.part(self.p, "R2", "10k", "EN", GROUND)
        self.assertEqual(self.p.signal("U2", "IN/TRIG"), GROUND)
        for i, bus in enumerate("SDA SCL SC0 SD0 SC1 SD1 SC2 SD2 SC3 SD3".split()):
            self.part(self.h, f"R{12+i}", "4k7", bus, LOGIC if i < 2 else HAPTIC, True)
        self.assertEqual({r for r in self.h.parts if r.startswith("R")},
                         {f"R{i}" for i in range(1, 22)})
        self.assertEqual({r for r in self.p.parts if r.startswith("R")}, {"R1", "R2"})

    def test_boundaries_and_probes(self):
        for i, net in enumerate(["5V_SW", LOGIC, HAPTIC, GROUND], 1):
            self.assertEqual(self.h.pins["J1", i], net)
        for ref in ["U1", "U2", "U3"]:
            self.assertEqual(self.h.signal(ref, "GND"), GROUND)
            self.assertEqual(self.h.signal(ref, "5V" if ref == "U1" else "VCC"),
                             "5V_SW" if ref == "U1" else LOGIC)
        self.assertEqual({self.h.pins[f"TP{i}", 1] for i in range(1, 10)},
                         {"BCLK", "WS", "DATA_FB", "DATA_RL", "SCL", "SDA", LOGIC, HAPTIC, GROUND})

    def test_floating_motor(self):
        for pin, fn in [(1, "OUT+"), (2, "OUT-")]:
            net = self.p.signal("U2", fn)
            self.assertEqual(self.p.endpoints(net), {self.p.functions["U2", fn], ("J2", pin)})

    def assembly(self):
        # Map each pod's private nets to hub nets through actual cable contacts.
        # Never merge separate instances by local label alone.
        self.assertEqual(len(self.cables), 48)
        slots = set()
        for pos, jack, rx, en, channel, expected_bridge in PORTS:
            pod = self.p
            connections = {}
            contacts = [row for row in self.cables if row["hub"] == jack]
            self.assertEqual(sorted(int(r["hub_pin"]) for r in contacts), list(range(1, 13)))
            expected = ["GND", f"BCLK_{pos}", "GND", f"WS_{pos}",
                        "DATA_FB" if rx == 6 else "DATA_RL", LOGIC,
                        f"SC{channel}", f"SD{channel}", "GND", HAPTIC, f"EN_{pos}", "GND"]
            local = "GND BCLK GND WS AUDIO 3V3_L SCL SDA GND 3V3_H EN GND".split()
            for row in contacts:
                n = int(row["hub_pin"])
                self.assertEqual((row["position"], row["pod"], int(row["pod_pin"])), (pos, "J1", n))
                wire = self.h.pins[jack, n]
                terminal = pod.pins["J1", n]
                self.assertEqual(wire, expected[n-1], f"{jack}.{n} hub contact")
                self.assertEqual(terminal, local[n-1], f"{pos}.{n} pod contact")
                self.assertEqual((row["hub_net"], row["pod_net"]), (wire, terminal))
                self.assertEqual(connections.setdefault(terminal, wire), wire, "cable short")

            for fn, target in [("SCK", expected[1]), ("WS", expected[3]),
                               ("VDD", LOGIC), ("GND", GROUND)]:
                self.assertEqual(connections[pod.signal("U1", fn)], target)
            for fn, target in [("SCL", self.h.signal("U2", f"SC{channel}")),
                               ("SDA", self.h.signal("U2", f"SD{channel}")),
                               ("EN", self.h.signal("U1", f"GPIO{en}")),
                               ("VDD", HAPTIC), ("GND", GROUND)]:
                self.assertEqual(connections[pod.signal("U2", fn)], target, f"{pos} {fn}")
            line = connections[pod.pins["R1", 2]]
            self.assertEqual(line, self.h.signal("U1", f"GPIO{rx}"))
            bridges = {r["JP1"] for r in contacts}
            self.assertEqual(len(bridges), 1)
            bridge = bridges.pop()
            self.assertIn(bridge, ("1-2", "2-3"))
            self.assertEqual(pod.pins["JP1", 2], pod.signal("U1", "L/R"))
            self.assertEqual(pod.endpoints(pod.pins["JP1", 2]),
                             {("JP1", 2), pod.functions["U1", "L/R"]})
            slot = connections[pod.pins["JP1", 1 if bridge == "1-2" else 3]]
            self.assertNotIn((line, slot), slots, "duplicate slot")
            slots.add((line, slot))
            self.assertEqual(bridge, expected_bridge)
            self.assertEqual(slot, GROUND if pos in "FR" else LOGIC)

    def test_four_pods(self):
        self.assembly()

    # Fresh in-memory fixtures on every test. Require the intended failure reason.
    def test_reject_swapped_bus(self):
        a, b = self.p.functions["U2", "SDA"], self.p.functions["U2", "SCL"]
        self.p.pins[a], self.p.pins[b] = self.p.pins[b], self.p.pins[a]
        with self.assertRaisesRegex(AssertionError, "F SCL"):
            self.assembly()

    def test_reject_duplicate_slot(self):
        for row in self.cables:
            if row["position"] == "B":
                row["JP1"] = "1-2"
        with self.assertRaisesRegex(AssertionError, "duplicate slot"):
            self.assembly()

    def test_reject_rail_short(self):
        for pin in self.p.endpoints(HAPTIC):
            self.p.pins[pin] = LOGIC
        with self.assertRaisesRegex(AssertionError, "F.10 pod contact"):
            self.assembly()


if __name__ == "__main__":
    unittest.main(verbosity=2)
