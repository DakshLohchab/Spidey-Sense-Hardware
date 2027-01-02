# Phase 3.2 | Power review

> **Historical revision.** See the [Phase 3.2.1 review](Stage_3_2_1_review.md) for the revised calculator and monitoring option. The [original 9.0.2 exports](../reports/stage-3-2/kicad-9.0.2/) are archived separately. Links below to working reports and tables follow the current revision.

**Digital wiring passes review. Powering and fabrication remain on HOLD.** This is a schematic and calculation exercise for one rear Hub and four identical Pods. No measurements, purchases, battery handling, power-up or charging took place.

## What changes for the builder

The [Hub drawing](../reports/Hub.pdf) now takes one removable protected single-cell pack. **Retire the entire four-contact Hub J1 connection.** The new polarized J1 has only two logical contacts, 1 positive and 2 ground. Verify the actual plug polarity independently. Pod J1 remains the 12-wire solder end. No physical pad numbers have been approved.

Follow the green line along the bottom of the drawing. A fuse protects against faults, a P-channel transistor guards against reversed polarity, and a DC switch disconnects the converter. One assembled buck-boost module supplies the controller, sensors and microphones at a nominal 3.3 V. The four haptic drivers share that source through a fitted low-resistance bridge. A motor transient can still reset the controller or disturb the microphones. Keep one motor active at most.

**The 1 A target is unproven.** One example at low charge leaves only about 6 mV above the chip's 2.7 V input condition. Real loads and losses are unknown. Neither the module listing nor the chip headline establishes safe continuous output in an enclosure. The [calculation sheet](power_budget.md) separates reference currents from missing loads. Price, runtime and peak current remain open.

**USB service requires physical separation.** With power off, unplug the pack, verify discharge, then remove the entire socketed DevKit before connecting USB. Remove USB before returning it. Switching off alone leaves signal backfeed paths. Confirm extraction clearance and socket reliability. The old U1 5V assignment is retired. Never feed 3.3 V into a 5 V contact.

Keep the pack off the wearer during development. No onboard charging or charge-and-run mode. Only a pack whose documentation confirms the proposed conventional 4.2 V maximum chemistry could be considered. Any future charging requires a disconnected pack and separately verified compatible external charger. Do not assume the owned pack or charger qualifies.

**Release gates:** identify every part and return path, verify the DevKit's regulated input, coordinate protection and wiring, then validate on a current-limited bench with dummy loads before considering any battery or motor. The [pin audit](module_pin_audit.csv) retains TBD physical mapping. The [Pod](../reports/Pod.pdf) is intentionally unchanged at revision 3.1.1.

---

## Circuit and component decisions

| Reference | Design intent and evidence needed |
|---|---|
| J1, TP10, F1, TP11 | PACK_POS → F1 → FUSED. Put F1 as close to the source as feasible. A Hub fuse cannot protect the upstream cable. Require documented pack-side protection at the cell, protected leads, keyed insulated contacts, strain relief and a shrouded pre-fuse probe. No exposed metal. F1 cannot replace cell protection. |
| Q1, R22, TP12 | AO3401 candidate, logical G/S/D = 1/2/3. Drain on FUSED, source on PROTECTED, gate to ground through provisional 10 kΩ. Body diode conducts drain to source initially. Positive source drives VGS negative and enhances the channel. With reversed input and discharged load the diode blocks and VGS tends toward zero. Verify orientation on the actual adapter. |
| SW1, TP13, TP14 | Break the positive lead after Q1. BAT_SW feeds U4 VIN. Ground remains common. Input through Q1 can remain live with SW1 open. TP14 is the local return. |
| U4 | Assembled 7Semi TPS631000 TIFDC0072 candidate. Logical VIN, GND_IN, VOUT_3V3, GND_OUT. Verify continuity, actual return count, EN, MODE, feedback setting and other controls on the assembly. No control pads or bare IC network guessed. |
| U1, U2, U3, TP7 | U1.14 now means regulated **3V3**. Check exact N16R8 board regulator reverse current, rail routing, USB bridge, boot sequencing and socket order. U2 mux, U3 IMU and cable pin 6 use 3V3_L. Check breakout regulators and VLOGIC. |
| R23, TP8 | Fit a current-rated 0 Ω part or short insulated wire bridge to 3V3_H for pin 10. Keep it fitted. Separate net labels allow characterization, with no electrical isolation. Consider a ferrite only after measuring impedance under DC bias, DCR, heating, resonances, load-step droop, converter stability and EMI. |

**Q1 check.** AOS AO3401 rev 6 specifies −30 V VDS, ±12 V VGS absolute limits and 85 mΩ maximum at −2.5 V gate drive, −2 A and 25 °C. These are device test conditions. For a valid conducting path with VIN at U4 ≥2.7 V, Q1 source should be at least that high. A 100 nA gate leakage example through 10 kΩ shifts bias by 1 mV (specified at ±12 V). VGS is approximately −2.7 to −4.2 V for this conditional operating window. Check the actual minimum including startup, body-diode drop, transients, leakage and deep discharge. Below 2.5 V magnitude the cited resistance bound is unavailable. Threshold voltage cannot establish full enhancement.

The example 1.435 A through 85 mΩ drops 122 mV and dissipates 175 mW. Gate bias is passive. Verify hot resistance, pulse SOA and junction temperature below the 150 °C absolute limit with design margin on the actual copper or adapter. The datasheet thermal test board cannot establish perfboard performance. An energized load or stored charge can turn Q1 on and drive current back toward the pack. TI also describes VOUT-to-VIN reverse operation. Evaluate reverse blocking before release, especially if the pack protector prohibits returned energy. Never test reverse connection with a cell.

**Fault coordination.** Compare minimum and maximum cell fault currents using documented cell impedance, protector delay, harness loop and fault location. An input estimate is Voc/Rloop before nonlinear limiting. Do not apply this to a regulated output short. A current-limited U4 can leave a downstream fault below F1's trip level. Require each branch to tolerate the sustained limit or add separately reviewed branch protection. A one-shot fuse needs a hot continuous rating above worst sustained demand, pulse withstand above repeated inrush, and clearing time and let-through I²t below the weakest conductor or device limits. A resettable PTC instead needs hot hold, cold trip, time curves and residual current checks and can restart unexpectedly. Prefer a non-resetting DC fuse pending data. Require DC voltage and interrupt capacity above maximum credible stress. Compare J1, SW1 and cable continuous, make/break, capacitive surge, contact temperature and IR drop with allowance for aging. No curves, pack fault data or qualified DC parts are available, so selection remains HOLD.

### Capacitor inventory and assembly

All existing breakout populations are **unknown**. Check markings, circuit and effective capacitance at bias, temperature, tolerance and age. Measure ESR and loop inductance. Power options on Hub are all DNP (do not populate).

| Location | What to verify before fitting |
|---|---|
| U4 input C1/C2, output C3/C4, haptic takeoff C5/C6 | Optional 100 nF for local high-frequency bypass and 10 µF for short load edges per pair. They are tuning options only. TI SLVSFH3C §5.3 gives ≥4.2 µF effective input and 10.4–330 µF output at 3.3 V. Use the table conservatively despite the application text's no-upper-limit statement. Audit the assembled regulator first. Count the fitted bridge's distributed output load and check local placement separately. |
| DevKit U1 | Verify actual 3V3 decoupling and reverse leakage. Espressif suggests at least 10 µF and ESD protection at the supply entrance. No claim that optional remote capacitance meets that requirement. |
| Hub U2 and U3 | Inventory mux VCC bypass and MPU board supply, VLOGIC, REGOUT and charge-pump capacitors against the exact board circuits. |
| Four Pod U1s | Keep the schematic C1 100 nF at each microphone per INMP441 guidance. Check onboard duplication and acoustic opening. |
| Four Pod U2s | Verify 100 nF at VDD, 1 µF REG to ground and unused IN/TRIG grounded per TI. REG capacitance is internal-regulator loading, not output bulk. |

For a custom PCB keep short power loops, continuous ground and high-current returns away from audio. For perfboard use the same fuse, removable socket, assembled regulator, verified G/S/D breakout adapter, insulated low-resistance power wiring and secured bridge. Check adapter copper and wire heating. Avoid long daisy-chained returns. Neither approach has approved pads, track widths or wire gauge. Preserve the keyed Hub to soldered Pod hybrid harness, strain relief and four independent ground wires per isolated cable. No hot plugging.

If the actual DevKit forbids 3V3 injection, stop. A separate variant would need an approved regulated 5 V source and input route, a qualified 3.3 V supply for peripherals, revised current, regulator dissipation, isolation and fault tests. The LM2596HVS buck cannot boost a depleted cell. A power bank is a separate variant and must never be applied to J1 based on chip range alone.

## Budget and limits

The [input register](power_inputs.csv) tags documented test points, scenario assumptions and unknowns. No values are measured. The [calculator](../tools/power_budget.py) uses the high-voltage solution for a constant-power converter, rejects voltage collapse and flags loss of the chip's conditional margin. At fixed 3.0 V input, 3.3 W out and assumed 85% efficiency, input is 1.294 A before ancillary loads and conversion loss is 0.582 W. At 3.0 V **open circuit** with the illustrative 205 mΩ loop, VIN falls to 2.706 V. Another 10 mΩ fails the 2.7 V screen. Use measured hot and cold limits and the most restrictive pack and board voltage floor. No approved battery range exists yet.

The 500 mA guidance is a source-capability reservation. Determine real peaks from simultaneous Wi-Fi, sensor, motor-start and calibration captures. Measure driver supply current separately for LRA and ERM, never substitute motor RMS or stall current for pack current. Include pull currents from every installed resistor, summing duty × (Vpull − VOL)/R per line. Keep upstream R12–13 and downstream R14–21 absent until onboard pulls and rise times are known. Check the 100 kHz standard-mode rise time ≤1 µs and sink limits with selected and deselected segments. Reject 5 V pulls.

**Cost HOLD.** Remove the obsolete power placeholder, any direct LM2596 path, parallel supply and onboard charger from the working estimate. The delivered limit is ₹4,500. Obtain landed quotes for protected pack, compatible external charger if needed, protection and switch, adapter, U4, DevKit, IMU, mux, four mics, four drivers, rated actuators, passives, socket, Hub and Pod designs (one plus four copies or perfboard substitute), four harnesses, mounts, insulation, GST, freight and contingency. The historical ₹338 U4 listing has no verified current price, tax treatment or stock. No total or saving is established.

## Sequencing and fault review

All powered cases remain HOLD. Check voltages at each local ground including return bounce. For every DRV2605L EN, SDA and SCL stay inside −0.3 V to VDD + 0.3 V with margin, never using the stress boundary as a target. For mic digital inputs respect −0.3 V to min(VDD + 0.3 V, 3.63 V). Also check reverse injection through mic SD to unpowered ESP pins against the actual SoC limits. The 33 Ω resistors do not isolate. A low EN cannot isolate I²C. A deselected channel still has its own pull-ups.

| Condition | Path and required response |
|---|---|
| Off | Unplug pack and all external tools. Check TP10–14 and TP7/8 for stored charge before handling. GPIO, SDA/SCL and clocks must not energize dead rails. |
| USB service | Remove U1 entirely. Even with SW1 off, USB could otherwise drive logic, pass switch and EN paths. Verify no remaining connections. |
| Normal | Require R23 fitted, both rails valid, common returns and all EN low before selection. Select a single channel after STOP or zero. Explicitly stop playback and disable before switching. |
| Logic only or missing R23 | Live EN or selected bus pulls can inject into unpowered drivers. Mux-board pulls may feed isolated branches. Block operation, evaluate fail-safe isolation. |
| Haptic only | External drive or slower decay can return via R23, EN pulls and SDA/SCL through unpowered mux or ESP. Measure reverse paths and isolate if necessary. |
| Startup | Unequal ramp and GPIO defaults precede firmware. Consider hardware power-good gating of all ENs, bus buffers and clocks. Prevent mic SD driving a dead receiver. |
| Reset | R2 10 kΩ remains provisional. Check EN pull-up independently of I²C PU. Equal 10 kΩ pulls give 1.65 V, a HIGH. Reject hard-high. Mux reset alone cannot enforce shutdown. |
| Brownout | Local droop reduces pin tolerance while other branches stay high. Check both directions, voltage supervisors and an independent hardware inhibit. |
| Abrupt shutdown | Verify decay with no software assistance, including residual SD, clock, EN, pull-up and converter reverse paths. Controlled stop should disable, deselect and quiesce first. |
| Cable break or partial seating | Open pin 6 or 10 leaves powered signals feeding a dead load. Lost grounds can redirect return current through signal clamps. Open EN can leave bias high. Require keyed retention, continuity, fault cutoff and reviewed isolation before use. |

## Future bench sequence — no physical tests performed

1. **Unpowered.** Identify all revisions, photograph both sides with ruler, check pack proof, protector, connector polarity, source-side protection, Q1 orientation, socket clearance and returns. Verify all 48 isolated contacts and absence of shorts. Resolve fuse, switch and safe current limits before energizing.
2. **No battery, motors or sensitive modules.** Use a current-limited laboratory supply with documented safe limits, first checking the protection path separately. Verify polarity, off leakage, switch operation and discharge. Check unloaded U4 voltage and possible backfeed before adding dummy loads. Never connect a second source.
3. **Dummy loads.** Sweep the approved input range and step toward 1 A only within verified ratings. Scope TP10–14, TP7/8 and far cable contacts. Log startup surge, droop, ripple, recovery and temperatures to steady state. Maintain ≥2.7 V loaded input for the cited chip criterion and the higher actual safe floor. Respect every installed device range including MPU6050 VDD 2.375–3.46 V and DRV2605L 2–5.2 V. Require the intersection with actual DevKit and breakout operating limits at all times. Establish ripple, surface temperature and current thresholds from selected parts before testing. Stop on undocumented limits, cycling or excessive heat.
4. **Logic, then motor-free drivers.** Verify USB separation, repeated resets and shutdown. Measure Pod TP1 ≤0.5 V at boot, reset and timeout shutdown and ≥1.3 V only on intentional assertion with valid supply. Scope every input during ramps. Require no unsolicited enable, reset or loss of alignment. Test faults with controlled fixtures, never by live unplugging.
5. **Only after separate approval.** Validate one rated actuator on the bench supply with appropriate mode, clamp, calibration and timeout. Measure watchdog response and actual stopping. Compare microphone noise, dropped blocks and timing under Wi-Fi and haptic steps. Require zero lost blocks over the previous 60,000-block run and repeat the equidistant impulse check. Agree audio noise limits before sign-off. Review battery operation separately and keep development off the wearer.

## Verification and traceability

Base `db322989599e4025bca1646134e800fc625a64ad` on main matched reviewed `0ea2862` exactly. Original reports were preserved before tests in an isolated checkout. Debian 13, Bash 5.2.37 and Python 3.12.14. Before edits, saved and fresh 9.0.2 wiring passed 18/18, pipeline 4/4, Hub 139 endpoints and Pod 38, three undriven power findings each. The frozen Stage 3.1 map and both wiring CSVs are unchanged.

After edits, each actual CLI run passed 23 wiring, 6 budget and 4 pipeline tests, zero skipped or failed. The pipeline tests replay files with deliberate export and report failures. Name-format and wiring mutations are in-memory fixtures. Both versions were exercised in fresh checkout copies using project-local libraries. Inspected 96 dpi exports, including Q1 orientation, TP access and cable numbering. Moved capacitor values clear of DNP crosses. No remaining visible overlap. The unchanged Pod retains its own revision.

| Actual CLI | Hub | Pod |
|---|---|---|
| 9.0.2 | [PDF](../reports/Hub.pdf) · [XML](../reports/Hub.xml) · [ERC](../reports/Hub.rpt) | [PDF](../reports/Pod.pdf) · [XML](../reports/Pod.xml) · [ERC](../reports/Pod.rpt) |
| 10.0.9 | [PDF](../reports/stage-3-2/kicad-10.0.9/Hub.pdf) · [XML](../reports/stage-3-2/kicad-10.0.9/Hub.xml) · [ERC](../reports/stage-3-2/kicad-10.0.9/Hub.rpt) | [PDF](../reports/stage-3-2/kicad-10.0.9/Pod.pdf) · [XML](../reports/stage-3-2/kicad-10.0.9/Pod.xml) · [ERC](../reports/stage-3-2/kicad-10.0.9/Pod.rpt) |

Hub 169 endpoints = 139 − 4 legacy contacts + 2 pack + 2 fuse + 3 MOSFET + 2 switch + 4 converter + 4 resistors' terminals + 12 capacitor terminals + 5 probes. U1.14 changes function in place. Pod stays at 38. The tests compare every endpoint and electrical type with independent expectations, check DNP status and reject bypasses, incorrect functions, missing bridge, merged rails, lost ground and contact errors. GPIO4/5 loop to 10/11 before fanout. F/R/B/L remain GPIO6/7/6/7, slots first/first/second/second, mux 0/1/2/3 and EN 12/13/15/16. GPIO8/9 and 14 retain bus and reset. JP1 requires exactly one bridge. Pin 6 logic, 10 haptic, 11 enable and both floating motor terminals remain intact.

Both versions report only **power_pin_not_driven**. Hub has two errors, zero warnings. U4.3 is the real intended converter output, resolving U1.14 and U2.7 on logic. U1.15 still represents common ground and U4.1 is the new passive-path VIN finding. Pod has three errors, zero warnings at U1.5 logic, U1.6 ground and U2.5 haptic because the cable contacts are passive. No fictitious power output, rule change or exclusion. KiCad 10 retains its stock report footer. The older `reports/kicad-10.0.9/` snapshot belongs to Phase 3.1.1.

Run from the root with the selected CLI on PATH. The shell runner requires fresh nonempty outputs, tests them before replacing the top-level reports and also runs the budget tests.

```bash
kicad-cli version
python3 tools/power_budget.py > docs/power_budget.md
bash tests/verify.sh
python3 tests/test_wiring.py
python3 -B tests/test_power.py
python3 tests/test_pipeline.py
WIRING_REPORTS=reports/stage-3-2/kicad-10.0.9 python3 tests/test_wiring.py
```

## Evidence limits

The proxy denied all eight direct URLs (HTTP 403). [7Semi](https://7semi.com/7semi-dc-dc-buck-boost-converter-1-6v-5-5v-in-3-3v-1-5a-out-tps631000/) and [Robocraze](https://robocraze.com/products/7semi-tps631000-dc-dc-buck-boost-converter-1-6v-5-5v-in-3-3v-1-5a-out) remain unverified. The named board is a candidate from the brief. The remaining references were checked using Espressif source and archived manufacturer documents. Verify current revisions before approval.

- [TI TPS631000](https://www.ti.com/lit/ds/symlink/tps631000.pdf) via [SLVSFH3B](https://raw.githubusercontent.com/Xatiyarok/Orion_project/17155dc0ff32fda68227a40fc7e0ec7d80990a3f/Datasheets/tps631000.pdf) and [SLVSFH3C](https://raw.githubusercontent.com/kiu/S32Battery/e2231e39cc0847e66cc50a371f5078a1a46e980a/hardware/datasheets/C5219190_TPS631000_buck-boost-converter.pdf), features and §§5.3, 6.3.5 of C. Both show 1.5 A at VIN ≥2.7 V and 3.3 V output. The 3 A peak switch current is internal.
- [ESP32-S3 DevKit reference](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) via [v1.1 source](https://github.com/espressif/esp-dev-kits/blob/fb42ad1fced7f2457137263c2b7492850f978bce/docs/en/esp32-s3-devkitc-1/user_guide_v1.1.rst). [Supply guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) via [Espressif source](https://github.com/espressif/esp-hardware-design-guidelines/blob/8f537c0ddea4ea32ef544873c09bacf8bb91fe16/docs/en/schematic-checklist.rst).
- [AO3401 rev 6](https://raw.githubusercontent.com/IliyaZak/Retekess-v115-firmware/b07899582edc7638927a03c445881b45c1054411/datasheet%27s/AO3401%5B1%5D.pdf), pp. 1–2. Q1 graphic adapted from KiCad Transistor_FET Q_PMOS_GSD.
- [TI DRV2605L](https://www.ti.com/lit/ds/symlink/drv2605l.pdf), [TI TCA9548A](https://www.ti.com/lit/ds/symlink/tca9548a.pdf) and [TDK INMP441](https://product.tdk.com.cn/system/files/dam/doc/product/sw_piezo/mic/mems-mic/data_sheet/inmp441.pdf) via SLOS854C, SCPS207G and DS-INMP441-00 rev 1.1. Pinned PDF URLs including MPU6050 PS-MPU-6000A-00 rev 3.4 are in the [input register](power_inputs.csv).
