# Phase 3.1.1 • Compatibility and interface review

> Historical record. Phase 3.2 retires the four-pin Hub J1 and U1 5V mapping. See the [current review](Stage_3_2_review.md). For the original evidence use [the archived tree](https://github.com/DakshLohchab/Spidey-Sense-Hardware/tree/db322989599e4025bca1646134e800fc625a64ad).

**Digital review — PASS for the logical wiring only.** One hub and four copies of one pod. **Powering and fabrication — HOLD.** Six real ERC findings remain. No board was measured, powered or ordered. No pad assignment, routing or supply design was made.

## Evidence and reproduction

Current main at branch creation was [394bd63c81840514dd93a0f8314a6caac55353f1](https://github.com/DakshLohchab/Spidey-Sense-Hardware/tree/394bd63c81840514dd93a0f8314a6caac55353f1). Its tree matched Stage 3.1 commit db3685d exactly. The worktree was clean. I copied the reports to a temporary directory before generating any new ones. Retrieve originals with `git show 394bd63:reports/Pod.xml` or substitute another report path.

Debian 13, Bash 5.2.37, Python 3.12.14. KiCad CLI 9.0.2 was installed. KiCad CLI 10.0.9 was run separately from a locally extracted, checksum-verified Debian backports package. The reported 10.0.8 build was unavailable and was not run.

| Input and test revision | Passed | Failed or errored | Skipped |
|---|---:|---:|---:|
| Original suite, saved 9.0.2 | 10 | 0 | 0 |
| Original suite, fresh 9.0.2 | 10 | 0 | 0 |
| Original suite, fresh 10.0.9 | 2 | 8 (1 assertion, 7 errors) | 0 |
| Compatibility fix before schematic edits, each of the above exports | 15 | 0 | 0 |
| Corrected design, fresh 9.0.2 | 18 | 0 | 0 |
| Corrected design, fresh 10.0.9 | 18 | 0 | 0 |
| Pipeline fixtures, each version's corrected exports | 4 | 0 | 0 |

From the repository root, with the chosen CLI on PATH and a writable KiCad profile, run in this order. The first command checks the saved exports. The second regenerates the top-level reports and tests them before replacing prior evidence. The archived 10.0.9 directory is a separate snapshot.

```bash
kicad-cli version
python3 tests/test_wiring.py
bash tests/verify.sh
python3 tests/test_pipeline.py
WIRING_REPORTS=reports/kicad-10.0.9 python3 tests/test_wiring.py
WIRING_REPORTS=reports/kicad-10.0.9 python3 tests/test_pipeline.py
```

The script runs `kicad-cli sch erc`, `kicad-cli sch export netlist --format kicadxml` and `kicad-cli sch export pdf` with separate outputs for both sheets. Each project has its own `${KIPRJMOD}/Signals.kicad_sym`. Both versions were checked from separate clean copies with fresh settings. KiCad 9 expands the XML library URI to the local absolute path. KiCad 10 retains the variable. The project tables are relative in both cases. Neither XML was edited.

| Board | 9.0.2 | 10.0.9 | Exact power_pin_not_driven findings, both versions |
|---|---|---|---|
| Hub | [PDF](../reports/Hub.pdf) · [ERC](../reports/Hub.rpt) · [XML](../reports/Hub.xml) | [PDF](../reports/kicad-10.0.9/Hub.pdf) · [ERC](../reports/kicad-10.0.9/Hub.rpt) · [XML](../reports/kicad-10.0.9/Hub.xml) | U1.14 5V_SW, U1.15 GND, U2.7 3V3_L |
| Pod | [PDF](../reports/Pod.pdf) · [ERC](../reports/Pod.rpt) · [XML](../reports/Pod.xml) | [PDF](../reports/kicad-10.0.9/Pod.pdf) · [ERC](../reports/kicad-10.0.9/Pod.rpt) · [XML](../reports/kicad-10.0.9/Pod.xml) | U1.5 3V3_L, U1.6 GND, U2.5 3V3_H |

Each sheet has **3 errors and 0 warnings**, unchanged from baseline. Passive power boundaries supply no modeled power drivers. Hub 3V3_H has no local power consumer. KiCad 10 lists default ignored checks after its summary, also present before edits. No project rule changes, flags or exclusions were made. I inspected both versions of each PDF at 96 dpi, checking notes, TP1, contact order, DNP marks and title margins. No clipping, overlaps or logical reversals were visible. Physical orientation is unknown.

### What changed and what the tests prove

- The [baseline map](../tests/stage_3_1_endpoints.csv) comes from the saved 9.0.2 XML. Comparison keys are board, reference and pin, with net and electrical type as values. Order is irrelevant. Before edits all three sets matched at 139 hub and 37 pod endpoints. After edits the hub remains identical. The pod has 38, adding only passive TP1.1 on EN, one probe per pod. No existing connection changed.
- The original parser treated 10.0.9's suffix as part of the module function. Each exact expected function takes precedence. Only that same name plus underscore and its own decimal pin number is accepted otherwise. Four compatibility tests within the 18 use in-memory XML fixtures, including reversed order, genuine numeric names, embedded underscores, wrong and repeated suffixes, wrong or missing functions and duplicate or missing endpoints. They supplement actual CLI runs.
- The ten original checks remain, including rejection of SDA/SCL swap, duplicate slot and rail short. Added checks cover the exact endpoint delta, hybrid terminations, the EN path and deliberate probe misplacement. Pipeline tests replay exports through a temporary command substitute. A valid run succeeds. An extra ERC finding even with unchanged totals, wrong pin, missing report and nonzero exporter all fail without replacing earlier evidence.
- Hub GPIO4/5 loop to input GPIO10/11 before eight separate 33 Ω branches. GPIO8/9 are upstream SDA/SCL and GPIO14 controls mux reset. In wearer F/R/B/L order the ports are J2/J3/J4/J5, data GPIO6/7/6/7, mux channels 0/1/2/3 and EN GPIO12/13/15/16. Fit exactly one JP1 bridge per pod, 1–2 for F/R first slot, 2–3 for B/L second. Preserve the [GPIO](pinmap.csv) and [48-contact](cable.csv) contracts. Bench timing and sample alignment remain open as in the [original review](Stage_3_1_review.md).

## EN shutdown review

Pod J1.11 → EN → U2.3, TP1 (TP_EN) and R2.1. R2.2 returns to common ground. Each probe follows only its own enable. Keep R2 at 10 kΩ provisional until the breakout is identified. The reported SmartElex I²C PU jumper does not identify EN bias. Check unpowered EN resistance to both rails, jumper routing, the 100 nF VDD bypass and 1 µF REG capacitor. Require grounded unused IN/TRIG for this I²C-only interface. Reject an incompatible board. OUT+ and OUT− go only to J2.1 and J2.2 for a floating motor.

With MCU high impedance, ideal external divider voltage is VDD × Rdown / (Rup + Rdown). These are **calculations at 3.3 V**, excluding leakage and weak internal bias. LOW requires ≤0.5 V and HIGH ≥1.3 V with a valid supply.

| Onboard to VDD | R2 10 kΩ | Hypothetical 1 kΩ | Consequence |
|---|---:|---:|---|
| Absent | 0 V | 0 V | Verify leakage and boot pulls |
| 10 kΩ | 1.650 V | 0.300 V | Nominal R2 gives HIGH |
| 4.7 kΩ | 2.245 V | 0.579 V | HIGH with R2, indeterminate even at 1 kΩ |
| Hard-high | 3.300 V | 3.300 V | Reject. Never drive against VCC |

For 4.7 kΩ up, the ideal nominal maximum Rdown for LOW is 0.5 × 4700 / (3.3 − 0.5) ≈ 839 Ω before any margin. This is not a recommended replacement. At 3.3 V the GPIO sources about 0.33 mA into 10 kΩ or 3.3 mA into 1 kΩ, plus input and board loads. The reviewed TI specification lists a weak 2 MΩ EN pull-down and 1 µA low-level input current limit at its stated 5.2 V test condition. Do not generalize this to the assembled module. Each 1 µA of positive leakage into 10 kΩ with no pull-up adds 10 mV. Actual supply and resistor tolerances are TBD. Check worst-case high supply, minimum pull-up, maximum pull-down and source leakage for LOW. Check minimum GPIO VOH under maximum load, current limits and leakage for HIGH. Prefer removing a documented conflicting pull-up or selecting another board.

**Future acceptance only, after power review.** Begin with motors disconnected. Scope all four TP1s and driver VDD through boot, reset, faults, timeout and intentional enable. Require ≤0.5 V at boot, reset and after timeout, ≥1.3 V only when asserted with valid supply, and safe transitions throughout. Test watchdog and disconnect timeout with controlled fault simulation, no live cable changes. Prove at most one active motor, separately verifying actual stop with rated loads later. Stop playback and deassert EN before mux changes. Mux deselection or its reset cannot stop an already playing driver.

## Power states and remaining risks

Hub J1 retains legacy provisional 5V_SW, 3V3_L, 3V3_H and GND. U1 models 5V and GND. **Never apply regulated 3.3 V as a substitute on U1's 5V pin.** Do not combine USB with external power or make live cable changes. Every state below is an analysis case. No powered state is approved.

R12/R13 are DNP upstream to 3V3_L. R14–R21 are DNP downstream to 3V3_H on SC0/SD0 through SC3/SD3. R11 biases reset to logic if needed. Verify onboard pulls on both sides, including disconnected branches. DNP removes only that resistor. An open mux leaves local pull-ups live. A selected pass switch couples bus levels and pull currents. Reject 5 V pulls and measure VOL and rise time at 100 kHz before populating. Check each EN_F/R/B/L and every driver SDA/SCL against **local VDD + 0.3 V absolute maximum**, including ramps. Keep margin below this stress limit. The microphone digital input ceiling is the lesser of VDD + 0.3 V and 3.63 V.

| State | Possible unintended current and required response |
|---|---|
| Off | Stored charge or a powered debugger can feed EN, SDA/SCL or clocks. Disconnect sources and confirm discharge before handling. |
| USB only | DevKit outputs and pulls may drive all four ENs, mux pins or BCLK/WS into dead loads. Isolate peripherals before any later standalone flashing. |
| Normal | Verify both domains, common return and all local pulls. Enable clocks only with mic VDD valid. Select one channel after STOP or zero for idle. Keep all other ENs low. |
| Logic only | MCU highs or selected logic pulls can feed unpowered drivers through EN and SDA/SCL. Local mux-board pulls may reach disconnected segments. Hold EN low in hardware and block bus paths. |
| Haptic only | Driver EN pull-ups can feed an unpowered MCU. Downstream pulls can bias the unpowered mux even if previously deselected. Check isolation in reverse. No valid mic clocks. |
| Startup | Unknown rail order and GPIO reset bias precede firmware. Gate EN and bus paths in hardware as needed. Block BCLK/WS until mic power is valid. |
| Reset | Pulls remain live. Check each floating EN and retained playback. Assert mux reset when appropriate and verify clocks cannot feed a collapsing mic rail. |
| Brownout | Haptic droop reduces allowable EN/SDA/SCL voltage. Logic droop risks reverse current from branch pulls and mic SD into MCU. Evaluate hardware supervision and isolation both ways. |
| Shutdown | Stop, disable all four, deselect and quiesce clocks before rails fall. Residual pulls and uneven decay can still back-feed. Require hardware-safe decay on abrupt loss too. |

Firmware cannot guarantee pre-boot or supply-loss safety. Review power-good sequencing, fail-safe buffers or isolation for all ENs, upstream and downstream buses, and clock/data paths before choosing hardware.

**Future candidate only.** Protected single-cell LiPo → assembled 7Semi TPS631000 TIFDC0072 3.3 V buck-boost → proposed verified ESP32 3V3 input and filtered haptic branch. One shared source with filtering provides no independent regulation. Preserve distinct downstream nets. Review exact boards, cell protection, USB isolation, regulator reverse current, low-cell current capability, transient droop, motor noise, grounding and heat. No module output rating is assumed. The owned LM2596HVS is a buck converter and cannot boost a depleted single cell to regulated 3.3 V.

## Harness and physical review

Hub J2–J5 retain provisional removable keyed 2 × 6 connectors. Pod J1 is now a separate local Solder12 symbol with numbered solder ends. Draw the **hub plug mating face** and **pod solder side** independently from confirmed parts, marking key, stripe and wire 1 at both ends. Views can mirror. Keep electrical numbers 1→1 through 12→12. Plan cable exit away from the acoustic port and moving band. Anchor the jacket or ribbon before the joints, provide a service loop and flex relief, and verify bend clearance. No hole sizes or orientation approved.

A soldered pod saves a mating pair and bulk per pod but replacement requires rework. Detachable ends simplify swaps at extra cost, height and contact risk. Perfboard fallback uses the same 12 individually identified wires and an insulated, mechanically anchored termination. Before assembly test every isolated harness for continuity and adjacent shorts. Check all 48 paths including four separate ground wires per cable (1/3/9/12) before commoning. Keep 5 audio distinct from 8 SDA and 6 logic distinct from 10 haptic.

The [module audit](module_pin_audit.csv) lists logical pins and separate future converter entries. Every physical pad and viewing side remains TBD. Reference J1 positions are evidence for the Espressif reference alone.

### Tuesday checklist

1. Photograph both sides of each candidate beside a ruler. Record exact revisions, N16R8 marking, physical order, pitch, spacing, orientation, solder access and mic port clearance.
2. Trace EN bias, jumper and pull-up rails, REG/VDD capacitors, selectable L/R, SD bias, mux reset and IMU voltage path. Reject hard-high EN and 5 V pulls.
3. Confirm connector fit, wire marking, strain relief, TP1 access, motor model and ratings. Check stock and delivered quotes with tax for one hub, four pods and four harnesses against ₹4,500. No purchase approval.

### Sources and limits

All seven task URLs returned HTTP 403 through the network proxy. I checked the previously pinned documents linked in the [Stage 3.1 source review](Stage_3_1_review.md) for the first four. These include Espressif's source guide and archived manufacturer PDF copies. They establish reference and chip requirements only.

- [TI DRV2605L](https://www.ti.com/lit/ds/symlink/drv2605l.pdf) — SLOS854C pin functions, §§6.1–6.5, 8.3.11 and 9.2.2.2.
- [TI TCA9548A](https://www.ti.com/lit/ds/symlink/tca9548a.pdf) — SCPS207G pass switches, external pulls, reset and control register.
- [Espressif DevKitC-1 v1.1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) — J1 and mutually exclusive power options.
- [TDK INMP441](https://product.tdk.com/system/files/dam/doc/product/sw_piezo/mic/mems-mic/data_sheet/inmp441.pdf) — DS-INMP441-00 rev 1.1 digital limits, slot selection and SD bias.
- [TI TPS631000](https://www.ti.com/lit/ds/symlink/tps631000.pdf), [SmartElex photo](https://robocraze.com/products/smartelex-drv2605l-haptic-motor-driver) and [7Semi TIFDC0072](https://robocraze.com/products/7semi-tps631000-dc-dc-buck-boost-converter-1-6v-5-5v-in-3-3v-1-5a-out) remain unverified. Candidate identities come from the task brief. No photo, jumper function, stock, price or module performance was inferred.
