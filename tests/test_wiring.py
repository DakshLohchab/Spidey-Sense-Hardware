"""Compare KiCad XML with the Stage 3.1 contract. No KiCad Python bindings needed."""
import csv
import os
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path(os.environ.get("WIRING_REPORTS", ROOT / "reports"))

# Frozen from main 394bd63. Do not derive expectations from the export under test.
BASE = {}
MODULES = {}
with (ROOT / "tests/stage_3_1_endpoints.csv").open() as stream:
    for row in csv.DictReader(stream):
        key = row["board"], row["ref"], int(row["pin"])
        if key in BASE:
            raise ValueError(f"Duplicate baseline endpoint {key}")
        BASE[key] = row["net"], row["type"]
        if row["module_function"]:
            MODULES[key] = row["module_function"]


def canonical(board, ref, pin, raw):
    """Only accept the two observed spellings for this specific logical pin."""
    expected = MODULES.get((board, ref, pin))
    if expected and raw == expected:
        return raw
    if expected and raw == f"{expected}_{pin}":
        return expected
    raise ValueError(f"{board} {ref}.{pin}: expected {expected!r}, got {raw!r}")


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
    def __init__(self, name, xml=None):
        self.name = name
        if xml is None:
            xml = ET.parse(REPORTS / (name + ".xml"))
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
                    fn = ref, canonical(name, ref, number, node.get("pinfunction"))
                    if fn in self.functions:
                        raise ValueError(f"Duplicate module signal {fn}")
                    self.functions[fn] = key

        required = {(ref, pin) for board, ref, pin in MODULES if board == name}
        if missing := required - self.pins.keys():
            raise ValueError(f"Missing module endpoints {missing}")

    def endpoint_map(self):
        return {(self.name, ref, pin): (net, self.types[ref, pin])
                for (ref, pin), net in self.pins.items()}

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

    def test_endpoint_delta(self):
        self.assertEqual(self.h.endpoint_map() | self.p.endpoint_map(),
                         BASE | {("Pod", "TP1", 1): ("EN", "passive")})

    def test_erc_findings(self):
        # KiCad 10 appends its default ignored-check list after the summary.
        for name, pins in [("Hub", [("U1", "14"), ("U1", "15"), ("U2", "7")]),
                           ("Pod", [("U1", "5"), ("U1", "6"), ("U2", "5")])]:
            report = (REPORTS / (name + ".rpt")).read_text(encoding="utf-8")
            summary = re.findall(
                r"ERC messages:\s*(\d+)\s+Errors:?\s*(\d+)\s+Warnings:?\s*(\d+)", report)
            self.assertEqual(summary, [("3", "3", "0")], name)
            blocks = re.split(r"(?m)^\s*(?=\[\w+\]:)", report)[1:]
            actual = []
            for block in blocks:
                self.assertTrue(block.startswith("[power_pin_not_driven]:"), block)
                self.assertEqual(re.findall(r"(?m)^\s*;\s*(\w+)", block), ["error"])
                matches = re.findall(r"Symbol\s+(\S+)\s+Pin\s+(\d+)\b", block)
                self.assertEqual(len(matches), 1, block)
                actual.extend(matches)
            self.assertCountEqual(actual, pins, name)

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

    def check_enable(self):
        self.assertEqual(self.p.pins["TP1", 1], "EN", "probe net")
        self.assertEqual(self.p.endpoints("EN"),
                         {("TP1", 1), ("J1", 11), ("R2", 1), self.p.functions["U2", "EN"]})
        self.part(self.p, "R2", "10k", "EN", GROUND)
        self.assertEqual(self.p.parts["TP1"].findtext("value"), "TP_EN")
        self.assertIsNone(self.p.parts["TP1"].find("property[@name='dnp']"))

    def test_enable_probe(self):
        self.check_enable()

    def test_reject_misplaced_probe(self):
        self.p.pins["TP1", 1] = GROUND
        with self.assertRaisesRegex(AssertionError, "probe net"):
            self.check_enable()

    def test_hybrid_terminations(self):
        self.assertEqual(self.p.parts["J1"].find("libsource").get("part"), "Solder12")
        for _, jack, *_ in PORTS:
            self.assertEqual(self.h.parts[jack].find("libsource").get("part"), "Link")

    def test_floating_motor(self):
        for pin, fn in [(1, "OUT+"), (2, "OUT-")]:
            net = self.p.signal("U2", fn)
            self.assertEqual(self.p.endpoints(net), {self.p.functions["U2", fn], ("J2", pin)})

    def assembly(self):
        # Map each pod's private nets to hub nets through actual cable contacts.
        # Never merge separate instances by local label alone.
        self.assertEqual(len(self.cables), 48)
        slots = set()
        enables = set()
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
            probe = connections[pod.pins["TP1", 1]]
            self.assertEqual(probe, self.h.signal("U1", f"GPIO{en}"))
            self.assertNotIn(probe, enables)
            enables.add(probe)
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


class ExportCompatibility(unittest.TestCase):
    def test_names_and_order(self):
        for name in ("Hub", "Pod"):
            xml = ET.parse(REPORTS / f"{name}.xml")
            for node in xml.findall("nets/net/node"):
                ref, pin = node.get("ref"), int(node.get("pin"))
                if ref.startswith("U"):
                    node.set("pinfunction", MODULES[name, ref, pin])
            plain = Board(name, xml)
            nets = xml.find("nets")
            nets[:] = reversed(nets)
            for net in nets:
                net[:] = reversed(net)
                for node in net:
                    if node.get("ref").startswith("U"):
                        node.set("pinfunction", node.get("pinfunction") + "_" + node.get("pin"))
            suffixed = Board(name, xml)
            self.assertEqual(plain.endpoint_map(), suffixed.endpoint_map())
            self.assertEqual(plain.functions, suffixed.functions)
            self.assertEqual(plain.functions, Board(name).functions)

    def test_meaningful_endings(self):
        for ref, pin, fn in [("U1", 7, "GPIO10"), ("U2", 3, "RESET_N"),
                             ("U2", 9, "SC0"), ("U2", 10, "SD0")]:
            self.assertEqual(canonical("Hub", ref, pin, fn), fn)
            self.assertEqual(canonical("Hub", ref, pin, f"{fn}_{pin}"), fn)
        self.assertEqual(canonical("Pod", "U2", 4, "IN/TRIG_4"), "IN/TRIG")

    def test_invalid_module_names(self):
        for bad in ("SCK_2", "SCK_1_1", "SCK_01", "SDA", "WS", "", None):
            with self.subTest(raw=bad), self.assertRaises(ValueError):
                xml = ET.parse(REPORTS / "Pod.xml")
                node = xml.find("nets/net/node[@ref='U1'][@pin='1']")
                if bad is None:
                    del node.attrib["pinfunction"]
                else:
                    node.set("pinfunction", bad)
                Board("Pod", xml)

    def test_missing_or_duplicate_endpoint(self):
        xml = ET.parse(REPORTS / "Pod.xml")
        node = xml.find("nets/net/node[@ref='U1'][@pin='6']")
        parent = next(net for net in xml.findall("nets/net") if node in net)
        parent.remove(node)
        with self.assertRaisesRegex(ValueError, "Missing module"):
            Board("Pod", xml)
        parent.extend([node, node])
        with self.assertRaisesRegex(ValueError, "Duplicate XML"):
            Board("Pod", xml)


if __name__ == "__main__":
    unittest.main(verbosity=2)
