"""Compare KiCad XML with the Phase 3.2.1 contract. No KiCad Python bindings needed."""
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


# Design intent, independent of the XML under test. J1 is replaced in full.
MODULES["Hub", "U1", 14] = "3V3"
MODULES["Hub", "U1", 16] = "GPIO1"
POWER_FUNCTIONS = {
    "J1": ("PACK_POS", "GND"), "F1": ("IN", "OUT"), "Q1": ("G", "S", "D"),
    "SW1": ("IN", "OUT"), "U4": ("VIN", "GND_IN", "VOUT_3V3", "GND_OUT"),
}
for ref, names in POWER_FUNCTIONS.items():
    for pin, name in enumerate(names, 1):
        MODULES["Hub", ref, pin] = name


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
                if ref.startswith("U") or (name == "Hub" and ref in POWER_FUNCTIONS):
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

    def fitted(self, ref):
        return self.parts[ref].find("property[@name='dnp']") is None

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
        expected = {k: v for k, v in BASE.items() if k[:2] != ("Hub", "J1")}
        expected["Pod", "TP1", 1] = ("EN", "passive")
        expected["Hub", "U1", 14] = (LOGIC, "power_in")
        expected["Hub", "U1", 16] = ("ADC_BAT", "input")
        new = {
            "R24": ("BAT_SW", "VIN_DIV"), "R25": ("VIN_DIV", GROUND),
            "C7": ("VIN_DIV", GROUND), "R26": ("VIN_DIV", "ADC_BAT"),
            "J1": ("PACK_POS", GROUND), "F1": ("PACK_POS", "FUSED"),
            "Q1": ("Q_GATE", "PROTECTED", "FUSED"), "R22": ("Q_GATE", GROUND),
            "SW1": ("PROTECTED", "BAT_SW"), "U4": ("BAT_SW", GROUND, LOGIC, GROUND),
            "R23": (LOGIC, HAPTIC), "TP10": ("PACK_POS",), "TP11": ("FUSED",),
            "TP12": ("PROTECTED",), "TP13": ("BAT_SW",), "TP14": (GROUND,),
        }
        for i, rail in enumerate(["BAT_SW", LOGIC, HAPTIC]):
            for j in (1, 2):
                new[f"C{2*i+j}"] = (rail, GROUND)
        types = {("Q1", 1): "input", ("U4", 1): "power_in", ("U4", 2): "power_in",
                 ("U4", 3): "power_out", ("U4", 4): "power_in"}
        for ref, nets in new.items():
            for pin, net in enumerate(nets, 1):
                expected["Hub", ref, pin] = net, types.get((ref, pin), "passive")
        self.assertEqual(self.h.endpoint_map() | self.p.endpoint_map(), expected)

    def check_power(self, h):
        # Fitted topology only. U4 is a conversion boundary, R23 a conductive edge.
        dnp = {f"R{i}" for i in range(12, 22)} | {f"C{i}" for i in range(1, 7)}
        dnp.update({"R24", "R26"})
        fitted = {ref for ref in h.parts if h.fitted(ref)}
        self.assertEqual(set(h.parts) - fitted, dnp)
        self.assertTrue(all(self.p.fitted(ref) for ref in self.p.parts))
        for ref, kind in {"F1": "Fuse", "Q1": "Q_PMOS_GSD", "SW1": "Disconnect",
                          "U4": "BuckBoost", "R23": "R", "J1": "Pack"}.items():
            self.assertIn(ref, fitted)
            self.assertEqual(h.parts[ref].find("libsource").get("part"), kind)
        def pair(ref, a, b):
            return h.signal(ref, a), h.signal(ref, b)
        self.assertEqual(pair("J1", "PACK_POS", "GND"), ("PACK_POS", GROUND))
        self.assertEqual(pair("F1", "IN", "OUT"), ("PACK_POS", "FUSED"))
        self.assertEqual(pair("Q1", "D", "S"), ("FUSED", "PROTECTED"))
        self.assertEqual(h.signal("Q1", "G"), "Q_GATE")
        self.part(h, "R22", "10k", "Q_GATE", GROUND)
        self.assertEqual(pair("SW1", "IN", "OUT"), ("PROTECTED", "BAT_SW"))
        self.assertEqual(pair("U4", "VIN", "VOUT_3V3"), ("BAT_SW", LOGIC))
        self.assertEqual(pair("U4", "GND_IN", "GND_OUT"), (GROUND, GROUND))
        self.assertEqual(h.signal("U1", "3V3"), LOGIC)
        self.part(h, "R23", "0R", LOGIC, HAPTIC)
        for jack in ["J2", "J3", "J4", "J5"]:
            self.assertEqual((h.pins[jack, 6], h.pins[jack, 10]), (LOGIC, HAPTIC))
        for pin in ("PACK_POS", "FUSED", "PROTECTED", "BAT_SW"):
            active = {ref for ref, _ in h.endpoints(pin) if ref in fitted}
            self.assertEqual(active, {
                "PACK_POS": {"J1", "F1", "TP10"}, "FUSED": {"F1", "Q1", "TP11"},
                "PROTECTED": {"Q1", "SW1", "TP12"}, "BAT_SW": {"SW1", "U4", "TP13"},
            }[pin])

    def test_pin_audit(self):
        audit = {}
        for row in rows("module_pin_audit.csv"):
            key = row["board"], row["reference"], int(row["logical_pin"])
            self.assertNotIn(key, audit)
            audit[key] = row["signal"].split(" / ")[-1]
        expected = {}
        for board in (self.h, self.p):
            for (ref, pin), net in board.pins.items():
                if (ref.startswith(("U", "J")) or (board is self.p and ref == "TP1")
                        or (board is self.h and (ref in POWER_FUNCTIONS or ref.startswith("C")
                            or ref in {"R22", "R23", "R24", "R25", "R26",
                                        "TP10", "TP11", "TP12", "TP13", "TP14"}))):
                    expected[board.name, ref, pin] = net
        self.assertEqual(audit, expected)

    def test_reject_changed_pod_contact(self):
        self.p.pins["J1", 6] = HAPTIC
        with self.assertRaisesRegex(AssertionError, "F.6 pod contact"):
            self.assembly()

    def test_power_path(self):
        self.check_power(self.h)
        for i, rail in enumerate(["BAT_SW", LOGIC, HAPTIC]):
            self.part(self.h, f"C{2*i+1}", "100n", rail, GROUND, True)
            self.part(self.h, f"C{2*i+2}", "10u", rail, GROUND, True)

    def check_monitor(self, h):
        self.assertEqual(h.signal("U1", "GPIO1"), "ADC_BAT")
        self.assertEqual(h.types["U1", 16], "input")
        self.part(h, "R24", "100k", "BAT_SW", "VIN_DIV", True)
        self.part(h, "R25", "100k", "VIN_DIV", GROUND)
        self.part(h, "C7", "100n", "VIN_DIV", GROUND)
        self.part(h, "R26", "0R", "VIN_DIV", "ADC_BAT", True)
        self.assertEqual(h.endpoints("ADC_BAT"), {("U1", 16), ("R26", 2)})
        self.assertEqual(h.endpoints("VIN_DIV"), {("R24", 2), ("R25", 1), ("C7", 1), ("R26", 1)})
        # Populate either or both options in memory. Only R24 may feed the divider.
        for options in (set(), {"R24"}, {"R26"}, {"R24", "R26"}):
            connected = {"ADC_BAT"}
            if "R26" in options:
                connected.update(h.pins["R26", i] for i in (1, 2))
            self.assertTrue(connected.isdisjoint({"PACK_POS", "FUSED", "PROTECTED", "BAT_SW"}))
            loads = {pin for net in connected for pin in h.endpoints(net)
                     if h.fitted(pin[0]) or pin[0] in options}
            self.assertEqual(("R24", 2) in loads, len(options) == 2)
            self.assertEqual(("R25", 1) in loads, "R26" in options)

    def test_monitor_and_sources(self):
        self.check_monitor(self.h)
        self.assertEqual({(board.name, ref, pin) for board in (self.h, self.p)
                          for (ref, pin), kind in board.types.items() if kind == "power_out"},
                         {("Hub", "U4", 3)})

    def test_reject_monitor_faults(self):
        for ref in ("R24", "R26", "R25", "C7"):
            h = Board("Hub")
            part = h.parts[ref]
            if h.fitted(ref):
                ET.SubElement(part, "property", name="dnp")
            else:
                part.remove(part.find("property[@name='dnp']"))
            with self.subTest(ref=ref), self.assertRaises(AssertionError):
                self.check_monitor(h)
        for key in [("U1", 16), ("R26", 1), ("R25", 2)]:
            h = Board("Hub")
            h.pins[key] = "BAT_SW"
            with self.subTest(key=key), self.assertRaises(AssertionError):
                self.check_monitor(h)
        self.h.parts["R24"].find("value").text = "0R"
        with self.assertRaises(AssertionError):
            self.check_monitor(self.h)

    def test_reject_power_faults(self):
        for ref, pin, net in [("F1", 2, "PACK_POS"), ("SW1", 1, "FUSED"),
                              ("SW1", 2, "PROTECTED"), ("U1", 14, "5V_SW"),
                              ("U1", 14, "PACK_POS"), ("U4", 4, "NC"), ("J2", 10, LOGIC)]:
            with self.subTest(ref=ref, pin=pin, net=net), self.assertRaises(AssertionError):
                h = Board("Hub")
                h.pins[ref, pin] = net
                self.check_power(h)
        h = Board("Hub")
        for pin in h.endpoints(HAPTIC):
            h.pins[pin] = LOGIC
        with self.assertRaises(AssertionError):
            self.check_power(h)
        for ref in ("R23", "Q1", "R22"):
            h = Board("Hub")
            ET.SubElement(h.parts[ref], "property", name="dnp")
            with self.subTest(missing=ref), self.assertRaises(AssertionError):
                self.check_power(h)

    def test_reject_wrong_power_functions(self):
        for ref, pin, wrong in [("U1", "14", "5V"), ("U4", "1", "VOUT_3V3"),
                                ("Q1", "3", "S_3")]:
            xml = ET.parse(REPORTS / "Hub.xml")
            xml.find(f"nets/net/node[@ref='{ref}'][@pin='{pin}']").set("pinfunction", wrong)
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                Board("Hub", xml)

    def test_erc_findings(self):
        # KiCad 10 appends its default ignored-check list after the summary.
        for name, pins in [("Hub", [("U1", "15"), ("U4", "1")]),
                           ("Pod", [("U1", "5"), ("U1", "6"), ("U2", "5")])]:
            report = (REPORTS / (name + ".rpt")).read_text(encoding="utf-8")
            summary = re.findall(
                r"ERC messages:\s*(\d+)\s+Errors:?\s*(\d+)\s+Warnings:?\s*(\d+)", report)
            self.assertEqual(summary, [(str(len(pins)), str(len(pins)), "0")], name)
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
        monitor = [r for r in mapping if r["GPIO"] == "1"]
        self.assertEqual(monitor, [dict(GPIO="1", reference_J1_only="", reference_J3_only="4",
                                        net="ADC_BAT", mode="IN", function="ADC1_CH0_optional_DNP")])
        mapping.remove(monitor[0])
        self.assertTrue(all(r["reference_J3_only"] == "" for r in mapping))
        self.assertEqual(len(mapping), len(contract))
        self.assertEqual({int(r["GPIO"]): (int(r["reference_J1_only"]), r["net"], r["mode"])
                          for r in mapping}, contract)
        self.assertEqual({fn for ref, fn in self.h.functions if ref == "U1"},
                         {"3V3", "GND", "GPIO1"} | {f"GPIO{i}" for i in contract})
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
                         {f"R{i}" for i in range(1, 27)})
        self.assertEqual({r for r in self.p.parts if r.startswith("R")}, {"R1", "R2"})

    def test_boundaries_and_probes(self):
        for i, net in enumerate(["PACK_POS", GROUND], 1):
            self.assertEqual(self.h.pins["J1", i], net)
        for ref in ["U1", "U2", "U3"]:
            self.assertEqual(self.h.signal(ref, "GND"), GROUND)
            self.assertEqual(self.h.signal(ref, "3V3" if ref == "U1" else "VCC"),
                             LOGIC)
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
                if ref.startswith("U") or (name == "Hub" and ref in POWER_FUNCTIONS):
                    node.set("pinfunction", MODULES[name, ref, pin])
            plain = Board(name, xml)
            nets = xml.find("nets")
            nets[:] = reversed(nets)
            for net in nets:
                net[:] = reversed(net)
                for node in net:
                    if (name, node.get("ref"), int(node.get("pin"))) in MODULES:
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
