"""Generate a screening worksheet. Unknown currents are never treated as zero."""
import argparse
import csv
import io
from itertools import product
from math import isfinite, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


UNITS = {
    "V": "logic chip_vin vin_demo oc_demo cell_range cutoff screen",
    "A": "chip_output target step_demo fault module_capacity other_demo",
    "mA": ("esp_cap mic_sleep mic_run imu mux driver_off esp_idle esp_stream devkit breakouts "
           "pulls lra erm startup aux devkit_stream_total wifi_rx wifi_ht wifi_b tap_demo cpu_demo "
           "boards_demo control_demo boards_tx control_tx mic_typ off_typ mux_demo erm_start stall "
           "overdrive calibration"),
    "ohm": ("q1 cell_demo leads_demo protection_demo pod_loop_demo link_demo esr_demo "
            "input_resistance pod_loop common_demo"),
    "fraction": "eta_demo efficiency tx_duty tap_duty",
    "uF": "cout_demo cin_demo installed_c bulk_demo", "ms": "ramp_demo", "us": "duration_demo",
    "INR": "ceiling listing actual_price", "Wh": "usable_energy",
}
EXPECTED = {k: unit for unit, keys in UNITS.items() for k in keys.split()}


def read_inputs(path=ROOT / "docs/power_inputs.csv"):
    values = {}
    with path.open() as stream:
        for row in csv.DictReader(stream):
            k, status = row["key"], row["status"]
            if k not in EXPECTED or row["unit"] != EXPECTED[k]:
                raise ValueError(f"Invalid key or unit for {k}")
            if k in values or status not in {"unknown", "assumed", "documented", "measured"}:
                raise ValueError(k)
            if (status == "unknown") != (row["value"] == ""):
                raise ValueError(f"Missing or fabricated value for {k}")
            value = None if status == "unknown" else float(row["value"])
            if value is not None and (not isfinite(value) or value < 0):
                raise ValueError(k)
            if value is not None:
                if row["unit"] == "fraction" and value > 1:
                    raise ValueError(k)
                if k in {"eta_demo", "efficiency", "cout_demo", "ramp_demo", "logic", "target"} and not value:
                    raise ValueError(k)
            values[k] = value
    if missing := EXPECTED.keys() - values.keys():
        raise ValueError(f"Missing inputs {missing}")
    return values


def loaded(voc, pout, eta, resistance):
    """High-voltage branch of Vin = Voc - R * Pout / (eta * Vin)."""
    if not all(map(isfinite, (voc, pout, eta, resistance))):
        raise ValueError("Nonfinite operating point")
    if not (voc > 0 and pout >= 0 and 0 < eta <= 1 and resistance >= 0):
        raise ValueError("Invalid operating point")
    pin = pout / eta
    disc = voc**2 - 4 * resistance * pin
    if not isfinite(disc) or disc <= 0:
        raise ValueError("No stable constant-power solution")
    vin = (voc + sqrt(disc)) / 2
    return vin, pin / vin


def stream_terms(v):
    if v["devkit_stream_total"] is None:
        return "esp_stream", {"devkit": 1}
    if v["esp_stream"] is not None or v["devkit"] is not None:
        raise ValueError("Choose either whole DevKit or separate stream and overhead inputs")
    return "devkit_stream_total", {}


def streaming(v):
    controller, overhead = stream_terms(v)
    return controller, {"mic_run": 4, "imu": 1, "mux": 1, "driver_off": 4,
                        "breakouts": 1, "pulls": 1, **overhead}


def subtotal(v, terms):
    pending = [k for k in terms if v[k] is None]
    return sum(v[k] * n for k, n in terms.items() if v[k] is not None), pending


def allocation(v):
    controller, terms = streaming(v)
    other, pending = subtotal(v, terms)
    reserve = v["esp_cap"]
    if v[controller] is None:
        pending.append(controller)
    else:
        reserve = max(reserve, v[controller])
    return 1000 * v["target"] - reserve - other, reserve, pending


def scenarios(v):
    controller, base = streaming(v)
    regular = {**base, controller: 1}
    # Idle and startup do not inherit a whole-board streaming measurement.
    peripherals = {**base, "devkit": 1}
    idle = {k: count for k, count in peripherals.items() if k != "mic_run"}
    yield "Idle", *subtotal(v, {**idle, "mic_sleep": 4, "esp_idle": 1})
    yield "Wi-Fi stream", *subtotal(v, regular)
    for driver in ("lra", "erm"):
        yield "Stream + " + driver.upper(), *subtotal(v, {**regular, "driver_off": 3, driver: 1})
    yield "Startup reference", *subtotal(v, {**peripherals, "startup": 1})


def example_loads(v):
    """Illustrative output mA only. Sweep axes are assumptions, never observations."""
    average = (v["wifi_rx"] * (1 - v["tx_duty"]) + v["wifi_ht"] * v["tx_duty"]
               + v["cpu_demo"] + v["boards_demo"] + v["control_demo"] + 4 * v["mic_typ"]
               + v["imu"] + v["mux_demo"] + 4 * v["off_typ"]
               + (v["tap_demo"] - v["off_typ"]) * v["tap_duty"])
    yield "average", None, average
    fixed = (v["boards_tx"] + 4 * v["mic_run"] + v["imu"] + v["mux"]
             + 3 * v["driver_off"] + v["control_tx"])
    for case, key in (("TX", "wifi_b"), ("allowance", "esp_cap")):
        for active in (50, 100, 200, 350):
            yield case, active, v[key] + fixed + active
    yield "stress", None, 1000 * v["target"]


def sweep(v):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["calculation_only", "active_mA", "out_mA", "Voc_V", "loop_mohm", "eta",
                     "U4_V", "pack_A_before_aux", "loop_W", "U4_loss_W", "screen_mV",
                     "TI_condition_mV", "screen", "pack_approval"])
    for case, active, ma in example_loads(v):
        watts = ma * v["logic"] / 1000
        for oc, mohms, eta in product((3, 3.2, 3.3, 3.7, 4.2), (120, 205, 255), (.8, .85, .9)):
            r = mohms / 1000
            vin, amps = loaded(oc, watts, eta, r)
            margins = [1000 * (vin - v[k]) for k in ("screen", "chip_vin")]
            writer.writerow([case, active, f"{ma:.5f}", oc, mohms, eta, f"{vin:.6f}",
                             f"{amps:.6f}", f"{amps**2*r:.6f}", f"{watts*(1/eta-1):.6f}",
                             *(f"{margin:.3f}" for margin in margins),
                             "below" if margins[0] < 0 else "at_or_above", "HOLD"])
    return stream.getvalue()


def render(v):
    rail, target = v["logic"], v["target"]
    out = ["# Phase 3.2.1 • Calculated screening cases", "",
           "Generated by `python3 tools/power_budget.py` from [inputs](power_inputs.csv). "
           "All hardware decisions remain HOLD. Chip reference values mix test conditions and "
           "typical and maximum values. Subtotals are neither bounds nor measured peaks.", "",
           "| Case | Reference subtotal (mA) | Unresolved additive terms | Total |",
           "|---|---:|---|---|"]
    for name, subtotal, pending in scenarios(v):
        extra = " + output inrush" if name.startswith("Startup") else ""
        total = "TBD" if pending or extra else f"{subtotal:.3f} mA"
        out.append(f"| {name} | {subtotal:.3f} | {', '.join(pending)}{extra} | {total} |")
    out.extend(["| Fault | — | fault, path impedance, pack trip and U4 limiting | TBD |", "",
                "Idle assumes stopped clocks. Streaming uses four running mics and four disabled "
                "drivers. One active driver replaces one shutdown current. Startup uses the running "
                "peripheral reference with motors disabled. Determine actual concurrent peaks on a scope. "
                "A short is outside the regulated constant-power model.", ""])
    remaining, reserve, pending = allocation(v)
    out.append(f"Stress target {target:g} A at {rail:g} V. Reserve {reserve:g} mA "
               "using the greater of source guidance and known controller stream current. "
               "A whole DevKit stream replaces both chip and board overhead. "
               f"After known non-controller streaming terms, {remaining:.3f} mA remains "
               f"conditionally. Unknown sizing terms — {', '.join(pending) or 'none'}. "
               "Actual peaks, heat and continuous module capacity remain unverified.")
    out += ["", "## Scenario sweep", "",
            "Generate [calculations only](power_scenarios.csv) with "
            "`python3 tools/power_budget.py --sweep > docs/power_scenarios.csv`. "
            "The active column is one driver supply current. All points remain HOLD.", "",
            "| Example | Active driver (mA) | Total (mA) |", "|---|---:|---:|"]
    for case, active, ma in example_loads(v):
        out.append(f"| {case} | {active or '—'} | {ma:.5f} |")
    eta = v["eta_demo"]
    pout = target * rail
    vin, amps = loaded(v["vin_demo"], pout, eta, 0)
    out += ["", "## Illustrations only", "",
            f"At fixed U4 VIN {vin:.2f} V and assumed η {eta:.0%}, Pout = {pout:.3f} W. "
            f"Iin = Pout / (η × VIN) = {amps:.3f} A before auxiliaries. "
            f"U4 loss = Pout × (1/η − 1) = {pout*(1/eta-1):.3f} W.", ""]
    path = ["cell_demo", "leads_demo", "protection_demo", "q1"]
    r = sum(v[k] for k in path)
    oc = v["oc_demo"]
    out.append(f"Separate example with open circuit {oc:.2f} V and loop {r:.3f} Ω. "
               "Solve VIN² − Voc × VIN + R × Pout/η = 0 using the higher root. "
               "No auxiliaries included. Q1 uses a cold datasheet point as a proxy only.")
    try:
        vin, amps = loaded(oc, pout, eta, r)
    except ValueError:
        out.append("Infeasible operating point. Reject.")
    else:
        margin = vin - v["chip_vin"]
        out += ["", f"Loaded VIN {vin:.3f} V, input {amps:.3f} A. Margin {margin:+.3f} V "
                f"to the {v['chip_vin']:g} V condition for {v['chip_output']:g} A chip output. "
                + ("Reject this point for that criterion." if margin < 0 else "No module approval inferred."),
                "Actual minimum must also respect the pack, protector and verified module limits.",
                "", "| Input element | IR drop (V) | I²R (W) |", "|---|---:|---:|"]
        for key in path:
            out.append(f"| {key} | {amps*v[key]:.4f} | {amps**2*v[key]:.4f} |")
    step = v["step_demo"]
    droop = step * (v["duration_demo"]/v["cout_demo"] + v["esr_demo"])
    far = rail - step * (v["pod_loop_demo"] + v["link_demo"])
    combined = v["cout_demo"] + v["bulk_demo"]
    improved = step * (v["duration_demo"]/combined + v["esr_demo"])
    bounce = v["other_demo"] * v["common_demo"]
    out += ["", f"Far pod, isolated {step:g} A example with no other return current. "
            f"Vfar = Vout − I × (Rlink + Rloop) = {far:.3f} V. "
            f"ΔV ≈ ΔI × (Δt/Ceff + ESR) = {droop:.3f} V for {v['duration_demo']:g} µs, "
            f"{v['cout_demo']:g} µF and {v['esr_demo']:g} Ω. Combined estimate {far-droop:.3f} V. "
            "Include shared return bounce, other loads, inductance and regulator response in measurement.",
            "", f"With another {v['other_demo']:g} A on {v['common_demo']:g} Ω of that return, "
            f"subtract only the incremental {bounce*1000:g} mV. Far estimate {far-droop-bounce:.3f} V. "
            f"Adding {v['bulk_demo']:g} µF effective near R23 gives {combined:g} µF lumped "
            f"at unchanged assumed ESR, dip {improved:.3f} V and far estimate {far-improved-bounce:.3f} V. "
            f"Combined output ramp current {combined*rail/v['ramp_demo']:.1f} mA for the ramp below.",
            "", f"Linear ramp {v['ramp_demo']:g} ms, I = Ceff × ΔV / Δt. "
            f"Input capacitor {v['cin_demo']:g} µF to {oc:g} V adds "
            f"{v['cin_demo']*oc/v['ramp_demo']:.1f} mA at the input. "
            f"Output {v['cout_demo']:g} µF to {rail:g} V adds "
            f"{v['cout_demo']*rail/v['ramp_demo']:.1f} mA at the output. "
            "Do not add across domains. Direct switch closure may be much faster.",
            "", "Runtime in hours = usable Wh divided by average pack watts over the chosen duty cycle. "
            "Weight each mode by time and include input losses and auxiliary loads. "
            "No runtime estimate without measured duty, efficiency and usable energy.", "",
            f"Delivered cap ₹{v['ceiling']:g}. Subtracting only the historical ₹{v['listing']:g} listing "
            f"leaves ₹{v['ceiling']-v['listing']:g} arithmetically. Landed total and headroom TBD.", "",
            "Unresolved inputs: " + ", ".join(k for k, n in v.items() if n is None) + "."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sweep", action="store_true", help="emit the illustrative sensitivity CSV")
    generate = sweep if parser.parse_args().sweep else render
    print(generate(read_inputs()), end="")
