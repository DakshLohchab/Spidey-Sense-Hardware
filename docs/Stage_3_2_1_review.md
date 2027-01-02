# Phase 3.2.1 | Power margin and battery compatibility

**Decision — retain one protected 1S pack and one assembled converter for digital review. Keep purchase, fabrication, power, charging and wearable use on HOLD.** Use TP13 relative to TP14 only for future input measurements. Leave R24 and R26 open. Five ERC errors remain.

The critical example is a 747.136 mA allowance on 3.3 V. With an assumed 3.2 V resting pack, 205 mΩ total loop and 85% efficiency, U4 sees 3.001916 V. **1.916 mV of margin is insufficient** to cover unknown resistance, efficiency, auxiliary currents, temperature or a load step. At 1 A the same model falls 71.799 mV below the provisional screen. Neither result establishes an operating limit.

No physical board, cell, scope trace or measured current was available. Pack identity, cutoff and hot/cold impedance, the converter's sustained and transient limits, DevKit input and injection behavior, fitted capacitors, actuator waveforms, return paths, temperature and landed cost all remain unresolved. No runtime or firmware cutoff is approved.

[Hub drawing](../reports/Hub.pdf) · [Pod drawing](../reports/Pod.pdf) · [Worksheet](power_budget.md) · [Scenario CSV](power_scenarios.csv) · [Input register](power_inputs.csv) · [Pin audit](module_pin_audit.csv)

## What changed

The starting point was main `647784e70489bf3a899cd412e5ea6eed2a98eb8f`, the merge of `e5ca85c86e00bf1a194891877bc7782fda9b6cb2` with an identical tree. All 169 existing Hub and 38 Pod endpoints retain their net and pin type. The [Hub sheet](../hardware/Hub/Hub.kicad_sch) and local DevKit symbol add nine Hub endpoints and two nets. Pod revision 3.1.1 is unchanged. No pads or footprints were assigned.

| Hub addition | Connections | Population for this revision |
|---|---|---|
| R24 | BAT_SW → 100 kΩ → VIN_DIV | DNP, source disconnected |
| R25 and C7 | VIN_DIV → 100 kΩ and 100 nF in parallel → GND | Fitted in design, defined bleed |
| R26 | VIN_DIV → 0 Ω → ADC_BAT | DNP, ADC disconnected |
| U1 logical pin 16 | GPIO1 input on ADC_BAT | Reserved, leave unused |

The [pin map](pinmap.csv) distinguishes reference DevKit J3.4 from its J1 contacts. Neither denotes the Hub connector with the same reference. Existing audio clocks and loopback, two data pairs, bus, reset, four enables, 48 cable contacts, jumper slots, TP1–14 and each Pod's TP1 remain intact. Keep all four Pod copies, one tap at a time.

## Battery, protection and conversion

- **J1** accepts a removable, polarized, protected 1S pack. A documented conventional 4.2 V maximum LiPo pouch or cylindrical Li-ion pack could qualify. Require at least 2 A continuous provisionally and prefer 2,000–2,500 mAh. Check exact chemistry, continuous and pulse limits versus temperature, aging, lead gauge, key and pin polarity, BMS trip, delay, recovery, permitted discharge floor, return current, insulation, strain relief and enclosure protection. A pouch needs swelling and puncture clearance. Secure a cylindrical pack against motion. WATTNINE WNN322 is a reference candidate only. The listing and protection data could not be verified. No 2S or user-built parallel pack. No charging through the Hub. Only consider a separately approved matched external charger with pack disconnected. The owned charger is unverified.
- **Protection stays in circuit.** PACK_POS → F1 → FUSED → Q1 drain to source → PROTECTED → SW1 → BAT_SW. Put F1 near the source and protect the upstream leads at the pack. Verify cold fault interruption, hot hold current, inrush and clearing energy against the weakest wire, contact and semiconductor. A limited downstream short might never clear F1. Require safe sustained branch currents or further protection. Verify DC make/break and surge ratings. R22 (10 kΩ) holds Q1 gate low. The AO3401 body diode starts forward conduction. Check G/S/D, hot resistance, startup SOA and reverse current through an enhanced channel. SW1 leaves the upstream circuit live. See the [fault review](Stage_3_2_review.md#circuit-and-component-decisions).
- **One U4** is the assembled 7Semi TPS631000 TIFDC0072 candidate. Verify exact output setting, input and return pins, EN, mode, inductor saturation and thermal curves. Feed only a verified regulated DevKit 3V3 input, IMU, mux and four microphones on 3V3_L. R23 is a required current-rated 0 Ω bridge to 3V3_H for four DRV2605Ls. Its rating and joints need validation. Common ground and a fitted bridge provide neither filtering nor isolation. No second supply, live connector changes or operation with R23 missing.
- **Two assembly methods.** For a PCB keep conversion loops short over continuous ground. For perfboard use the same protection chain, insulated low-resistance wiring, secured modules, socket and verified Q1 adapter with adequate copper. In both, separate high-current routes from audio returns, preserve the four grounds per keyed-to-soldered cable and check heating and contact drop. The separate F1/Q1-free perfboard concept is exclusively an off-body, current-limited laboratory supply fixture with no cell. Its losses cannot qualify the wearable path. No unfused battery configuration exists.

### Capacity and loss findings

TI SLVSFH3C quotes 1.5 A at 3.3 V out with VIN ≥2.7 V and 2 A with VIN ≥3 V. Its typical 3 A peak switch limit is internal. The assembled module's continuous output in this enclosure is unknown. A 1 A stress point would leave 0.5 A against the first chip figure only while its input condition holds. Measure the minimum delivered rail and current limit over voltage, load, ambient and warm-up. No board margin can be claimed. TI §6.3.5 allows reverse transfer toward VIN. Check stored energy, prebias and pack protection compatibility.

The 3.0 V loaded input screen is provisional. TI's 2.7 V condition applies to the specific output claim. Pack voltage, BMS, U4 board and conductor limits must each be enforced at their own terminals. Derive any translation to TP13 using measured path drops. The chip's low-input capability cannot authorize cell discharge.

AO3401 rev 6 specifies 85 mΩ maximum at −2.5 V gate drive, −2 A and 25 °C. Using it only as a proxy, 0.966 A drops 82 mV and heats Q1 by 79 mW. The 205 mΩ example includes this once with 50 mΩ cell, 40 mΩ leads/contacts/switch and 30 mΩ protection/fuse. At the same 3.2 V and 85%, **120 mΩ total** would give 3.087253 V for the allowance. That sensitivity case assumes an improved entire path. It does not justify bypassing Q1 or F1. For the 1 A screen, R must be ≤(3.2 − 3.0) × 3.0 × 0.85 / 3.3 = 155 mΩ before any guard band or auxiliary load. If measured losses demand it, evaluate a lower-resistance reverse-polarity stage specified at the available gate bias, hot, with surge and reverse-current checks. Keep F1.

## Calculator and sensitivity

The old allocation subtracted a measured controller current as well as the capability reservation. The correction uses

`remaining_mA = 1000 × target_A − max(esp_cap, known esp_stream) − known non-controller streaming terms`.

Missing controller data retain the 500 mA reservation and an explicit unknown. Consumption uses only actual stream input. A whole DevKit reading in `devkit_stream_total` replaces both controller and board terms for streaming. Overlapping inputs are rejected. Record separate overhead if sizing the chip and overhead individually. Never use a stream value to close idle or startup. The [register](power_inputs.csv) distinguishes documented, assumed, measured and unknown data. There are no measured entries.

| Controller input (mA) | Remaining after 13.943 mA (mA) | With another 20 mA known overhead (mA) |
|---|---:|---:|
| Unknown | 486.057 | 466.057 |
| 300 | 486.057 | 466.057 |
| 500 | 486.057 | 466.057 |
| 650 | 336.057 | 316.057 |

The [450 calculations](power_scenarios.csv) use these illustrative 3.3 V loads.

- Average in mA is 95 × 0.8 + 286 × 0.2 + 25 processing + 15 boards + 1 controls + 8.8 microphones + 3.9 IMU + 0.006 mux + 0.016 shutdown + (200 − 0.004) × 0.02 = **190.92192**. WROOM-1 table 6-4 lists peak points at 3.3 V and 25 °C. HT20 RX has idle CPU and disabled peripherals. HT20 MCS7 TX at 17.5 dBm uses 100% duty. Mixing these with speculative duty and processing can misestimate real consumption. Runtime needs measured time-weighted pack power, auxiliaries and usable Wh through actual cutoff.
- TX uses 802.11b at 1 Mbps and 20.5 dBm. In mA, 355 + 30 overhead + 10 microphones + 3.9 IMU + 0.015 mux + 0.021 three disabled drivers + 3.2 controls + 200 active = **602.136**. Substituting the 500 mA reservation gives **747.136**. Both vary one active driver's total supply load over 50, 100, 200 and 350 mA. Coil current cannot stand in for supply current. The final case is 1 A stress only. These examples set no upper bound.
- Resolve cold boot plus inrush, ERM starting surge, limited stall and timeout, LRA overdrive/braking and calibration as distinct waveforms. Obtain rated actuator parameters, clamp and duty limits first. The single-driver assumption requires a fail-safe inhibit and verification including reset.

Each example spans open-circuit Voc of 3.0, 3.2, 3.3, 3.7 and 4.2 V, total R of 120, 205 and 255 mΩ, and η of 80%, 85% and 90%. R covers cell, BMS, both wire directions, contacts, fuse, Q1 and switch once. Positive stable branch only, with Pout in W and R in Ω.

```text
V_U4 = (Voc + sqrt(Voc² − 4 R Pout / η)) / 2
Ipack before auxiliaries = Pout / (η V_U4)
Path heat = Ipack² R       Converter loss = Pout (1/η − 1)
```

The solver rejects invalid parameters and a nonpositive discriminant. It assumes steady regulation and constant efficiency. Recalculate with actual auxiliaries and their separate paths. Collapse, current limiting, cell dynamics and BMS trips require other models.

| Voc (V) | Output (mA) | U4 (V) | Pack (A) | Loop / U4 heat (W) | Margin to 3.0 V (mV) | Margin to 2.7 V (mV) |
|---:|---:|---:|---:|---:|---:|---:|
| 3.2 | 602.136 | 3.042488 | 0.768 | 0.121 / 0.351 | +42.488 | +342.488 |
| 3.2 | 747.136 | 3.001916 | 0.966 | 0.191 / 0.435 | +1.916 | +301.916 |
| 3.2 | 1000 | 2.928201 | 1.326 | 0.360 / 0.582 | −71.799 | +228.201 |
| 3.3 | 747.136 | 3.108721 | 0.933 | 0.178 / 0.435 | +108.721 | +408.721 |

These rows use 205 mΩ and 85%. Across the grid, 119 points fall below 3 V and seven below 2.7 V. At 3 V open, 255 mΩ and 80%, the 1 A stress case computes 2.594589 V, 1.590 A before auxiliaries, 0.645 W path heat and 0.825 W conversion loss. Even the 2 A pack criterion cannot qualify that point. All rows are calculation only, including positive margins. No pack envelope is approved.

## Output transients, capacitance and cost

Calculate the regulated output separately. Do not subtract input sag from 3.3 V. For the worksheet's isolated 0.2 A step, 20 µs response interval, 47 µF effective and 50 mΩ ESR, ΔI × (Δt/Ceff + ESR) ≈ 95 mV. The assumed 10 mΩ bridge and 200 mΩ far loop lose another 42 mV. Another 100 mA using 50 mΩ already inside that loop adds only 5 mV of bounce. This gives about 3.158 V locally. Shared grounds can also shift audio and logic thresholds. These lumped estimates ignore inductance, changing ESR, regulator response and overshoot. Check both local rails with a scope.

| Location | Audit and disposition |
|---|---|
| BAT_SW, C1/C2 | 100 nF and 10 µF DNP. Verify local module input ≥4.2 µF effective per TI §5.3, lead resonance, connector surge, switch bounce and damping. A hypothetical 22 µF to 3 V in 1 ms draws 66 mA. Real contact closure can be much faster. |
| 3V3_L, C3/C4 | 100 nF and 10 µF DNP. Verify local U4 output and total distributed effective capacitance with R23 fitted. Use TI §5.3's 10.4–330 µF range at 3.3 V pending clarification of the application text's conflicting no-upper-limit statement. Check startup, stability and transient response for the assembled board. |
| 3V3_H, C5/C6 | 100 nF and 10 µF DNP. Consider **47 µF effective** at the haptic takeoff as a future substitution after inventory. The drawn 10 µF cannot supply that value. If another 47 µF is fully effective beside an assumed 47 µF, constant ESR gives 53 mV dip and about 3.200 V far. Output ramp current to 3.3 V in 1 ms rises from 155.1 to 310.2 mA. Check R23 pulse current and slower decay. No automatic population. |
| Boards | Inventory U1 entrance and local bypass, mux VCC, IMU VDD/VLOGIC, regulator and charge pump. Confirm each Pod mic C1 100 nF and any duplicate bypass. Check driver VDD 100 nF and REG 1 µF locally. REG and the monitor C7 do not count as rail bulk. Remote capacitance cannot guarantee local bypass. |

No fitted module capacitor inventory is known. Check voltage rating with surge allowance, DC bias derating, tolerance, aging, temperature, ESR and layout inductance. Add output charging current to concurrent **output** loads before converting to input demand. Keep input charging separate. Scope actual inrush and both load edges.

**No second converter.** At equal η, splitting 547.136 and 200 mA across two converters still takes (1.8055488 + 0.660) / 0.85 ≈ 2.901 W from the same loaded input and the same 0.966 A before auxiliaries at the marginal example. The pack, BMS, fuse and common return still sag. Different efficiencies require summing each Pout/η plus auxiliary loads. Separate outputs would require redesigning R23 and sequencing. Demand measured evidence first.

The historical unverified ₹338 module reference leaves ₹4,162 of the **₹4,500 full landed ceiling** after one module alone. Two would cost ₹676 at that price, leaving ₹3,824 before extra passives and wiring. Obtain current delivered quotes for all electronics, rated actuators, protected pack and matching charger if needed, switch, fuse, protection, sockets, adapters, PCB or perfboard, four harnesses, hardware, insulation, GST, shipping and contingency. Actual total and remaining headroom are unknown.

## Monitoring feasibility and control policy

The ESP32-S3-DevKitC-1 v1.1 reference exposes GPIO1 / ADC1_CH0 on J3 contact 4. WROOM-1 pad 39 is a different numbering system. GPIO1 conflicts with none of the assigned GPIO4–16 functions. Inspect the actual N16R8 variant, header orientation, onboard loads and reset behavior before relying on it. The reference permits 3V3 and ground as one exclusive supply option. Verify the real regulator, USB bridge, flash and reverse paths.

**Default off.** Only TP13 against TP14 would observe loaded U4 input. It includes upstream losses and cannot establish precise state of charge. R24 alone would feed the divider with U1 isolated. R26 alone would connect only the bleed and filter. Both together would enable monitoring. Do not populate either until safe power-off isolation is proven. No direct battery-to-GPIO connection is permitted.

- With both options, 100 kΩ over 100 kΩ yields 1.50 V at 3 V and 2.10 V at 4.2 V, drawing 15–21 µA on the input side. Illustrative independent ±1% resistors yield ratios 0.495–0.505, or 2.079–2.121 V at 4.2 V. Include temperature drift, ground offset, contamination and capacitor, switch and ADC leakage. A hypothetical 1 µA error through 50 kΩ Thévenin resistance shifts the pin by 50 mV, equivalent to 100 mV input error. Powered digital leakage specifications cannot bound ADC acquisition or unpowered injection.
- Put C7 near GPIO1 and its quiet return, on the divider side of the short link. Nominal τ = 50 kΩ × 100 nF = 5 ms. Five time constants take 25 ms and 0.1% settling takes about 34.5 ms. Recalculate at capacitance and resistance extremes. A 20 µs rectangular input dip registers only about 0.4% of its divided amplitude by its end. Validate sampling interval, ADC charge kickback, noise, settling and source impedance. Consider a suitably isolated buffer if necessary.
- With the source open, R25 discharges C7 with nominal τ = 10 ms. From 2.1 V to an illustrative 0.3 V takes about 19.5 ms. A driven-low source through R24 would shorten this. Residual BAT_SW charge, a stalled U4 or differing rail decays could sustain injection while U1 is dead. Even a hypothetical clamp at 0.3 V could see (4.2 − 0.3)/100 kΩ − 0.3/100 kΩ = 36 µA steady, plus C7 discharge directly through the link. No permitted off-state current is established. Evaluate fail-open isolation with power-off protection and controlled discharge under startup, brownout, shutdown and single faults, including open R25. An open bleed could leave near-full input on a high-impedance pin.
- Provisional ADC1 attenuation setting 3 (12 dB in current ESP-IDF naming) covers the nominal divided range. Espressif's calibrated S3 guidance gives 0–2.9 V with ±50 mV at that setting. At 2:1 this alone corresponds to ±100 mV input. Combining it with the example ratio error at 4.2 V gives up to 142 mV before leakage, noise and offsets. Verify eFuse and ESP-IDF curve fitting for the selected unit, attenuation and resolution. Compare multiple settled readings with TP13/14 across load and temperature. Treat unsupported calibration, stale readings or disagreement as invalid. The ADC cannot protect a 1.916 mV margin or guarantee shutdown.

**Future state policy only.** Establish a safe loaded floor at U4 from measured load limits and translated pack constraints. Add worst positive measurement error, temperature allowance and fall during detection, filtering and stop latency for the stop threshold. Above it, reserve worst measured Wi-Fi plus tap drop and inhibit latency before permitting a tap. Warn earlier with enough measured time for user response. No resting-voltage example is a firmware threshold.

1. Start inhibited. Require valid supply, calibration and stable readings before normal operation. Keep haptics disabled on missing or stale sensing unless another approved safeguard exists.
2. Warn on sustained low margin. Inhibit on further loss or an invalid sample, cancel playback, drive all EN low and refuse new taps. Avoid filtering away critical faults.
3. Recover only above a higher re-arm threshold for a verified dwell. Size hysteresis above noise, rebound and the restart drop. Require intentional restart after a stop or repeated fault.
4. Stop while enough energy remains. Disable drivers, deselect mux, quiesce clocks, radio and outputs, then sleep and request manual switch-off. Sleep still draws current. Software cannot open SW1. A separate hardware undervoltage disconnect may be required. Pack protection is the last safety layer.

## Sequencing findings and future bench plan

**No energized checks were performed.** Common supply does not guarantee simultaneous local rails. Keep the [earlier fault matrix](Stage_3_2_review.md#sequencing-and-fault-review) in force.

- Verify stable 3V3 before CHIP_PU rises, with Espressif's ≥50 µs stabilization and ≥50 µs reset-low timing. Check slow ramp and rapid restart. Consider a supervisor if the board reset circuit cannot guarantee this. MPU6050 §7.4 needs monotonic VDD and VLOGIC with VLOGIC never above or starting before VDD. Their 10–90% rise limits are 100 and 3 ms respectively, so a tied rail must satisfy 3 ms. TCA9548A table 3 gives 0.1–100 ms rise, 1–100 ms fall and ≥40 µs before re-ramp under its stated reset conditions at 25 °C. Check POR, reset and all channels off even after partial collapse.
- Hold every EN low before firmware and during faults. DRV2605L low ≤0.5 V and high ≥1.3 V make an equal 10 kΩ board pull-up and Pod pull-down near 1.65 V unsafe. Audit EN separately from bus pulls. Reject hard-high EN. Require hardware inhibition if needed. Wait at least 250 µs after driver power-up before I²C commands. Select only one mux channel, enable its driver before register access, verify state and calibration, then permit one rated effect. EN low may still ACK and retains registers. Explicitly stop and disable before changing channels. Deselecting a channel cannot stop playback.
- Check every local EN/SDA/SCL against DRV stress boundaries −0.3 to VDD + 0.3 V and mic inputs against −0.3 to min(VDD + 0.3, 3.63) V with margin. Check ESP inputs, mic SD, bus pulls, clocks and mux paths in both directions on reset, R23 open, partial cable loss, early logic or haptic decay and abrupt disconnect. Missing grounds can redirect current through clamps. Require fail-safe isolation where limits cannot be proven. Check effective pull-ups, rise time and sink current at 100 kHz for selected and deselected channels. Keep optional pulls DNP pending inventory.
- For USB service turn off, disconnect pack and tools, verify discharge and **remove the socketed DevKit completely** before attaching USB. Disconnect USB before reinstalling. SW1 alone cannot isolate signal or regulator paths. Never hot-plug Pods.

### Future tests in order, only after separate approval

1. Identify hardware and safe limits first. Inspect adapters, connector orientation, all 48 contacts and returns, Q1, insulation, shrouded TP10, F1 coordination, R23 rating and both monitor opens. Verify actual board schematics, continuity, capacitor inventory and safe current, thermal and shutdown limits. Stop where evidence is missing.
2. Off-body, no pack, motors or sensitive loads. Use a current-limited supply and dummy loads first. Check protected path drop and off leakage, then unloaded voltage, controlled ramps, bounded load steps and thermal soak within confirmed ratings. Never parallel sources. Use suitable differential probes to avoid shorting returns. Capture TP13 against TP14, TP7 and TP8 against TP9, DevKit 3V3 against its own ground and both far Pod rails against local ground as assemblies are added. Compare TP10–13 for individual losses. Record synchronized current, input minimum, output min/max, ripple, inrush, recovery and reverse flow.
3. Add verified modules with actuators absent. Check cold boot, reset, brownout, shutdown, safe simulated disconnect and restart. Scope EN at every Pod TP1, I²C, BCLK, WS and data versus local supplies. Confirm no injection, false enables or latch-up. For every operating mode require all loads within validated limits including ripple and transient extrema.

| Load | Reference operating supply in V | Outstanding gate |
|---|---|---|
| ESP32-S3-WROOM-1 | 3.0–3.6 | DevKit-specific feed, flash, reset and reverse path |
| MPU6050 | 2.375–3.46 | Board regulator, VLOGIC and ramp |
| TCA9548A | 1.65–5.5 through 85 °C, 3.6 upper above 85 to 125 °C | Actual board, pull-ups and temperature rating |
| INMP441 | 1.62–3.63 | Actual mic board and input timing at local ground |
| DRV2605L | 2–5.2 | Breakout, rated actuator voltage, clamp, duty and current |

4. Only after further approval, repeat with Wi-Fi plus one rated tap on the bench supply. Validate hardware inhibit, timeout, stop, reset, startup and abrupt loss. Require no unintended taps, no unexpected resets, safe temperatures at steady state, zero lost blocks over 60,000 audio blocks and the equidistant impulse check. Compare noise and timing against the no-tap baseline. Missing board, pack, ripple, noise, actuator, conductor and touch-temperature limits block release. Battery, charger and wearable validation remain separate.

## Source record

All seven requested direct URLs returned HTTP 403 here. Archived manufacturer documents and Espressif sources support the conditional checks below. Confirm revisions and the actual assembly before release.

- [TI TPS631000](https://www.ti.com/lit/ds/symlink/tps631000.pdf) via [SLVSFH3C](https://raw.githubusercontent.com/kiu/S32Battery/e2231e39cc0847e66cc50a371f5078a1a46e980a/hardware/datasheets/C5219190_TPS631000_buck-boost-converter.pdf), features, §§5.3, 6.3 and capacitor selection. [TI DRV2605L](https://www.ti.com/lit/ds/symlink/drv2605l.pdf) via SLOS854C §§6, 8.4.1.3 and 9.3.1. [Pinned sources](power_inputs.csv) also cover AO3401 rev 6, TCA9548A SCPS207G, MPU6050 rev 3.4 and INMP441 rev 1.1.
- [Espressif WROOM-1](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) via [v1.8 copy](https://raw.githubusercontent.com/vdubyna/beatroot-work/db6414efc8c216cc459fdf15471f2ebfd0d3e2b1/docs/reference/datasheets/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf), pin definitions and §6. [DevKitC-1 v1.1](https://github.com/espressif/esp-dev-kits/blob/fb42ad1fced7f2457137263c2b7492850f978bce/docs/en/esp32-s3-devkitc-1/user_guide_v1.1.rst) power options and J3.
- [ESP32-S3 checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) via [source](https://github.com/espressif/esp-hardware-design-guidelines/blob/8f537c0ddea4ea32ef544873c09bacf8bb91fe16/docs/en/schematic-checklist.rst) covering supply, reset and ADC. [ADC calibration](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/adc_calibration.html) via [ESP-IDF v5.4.2](https://github.com/espressif/esp-idf/blob/v5.4.2/docs/en/api-reference/peripherals/adc_calibration.rst).
- [7Semi](https://7semi.com/7semi-dc-dc-buck-boost-converter-1-6v-5-5v-in-3-3v-1-5a-out-tps631000/) and [WATTNINE](https://wattnine.in/product/3-7v-2200mah-lithium-battery-with-wire-and-bms-protection/) unavailable. No independent module or pack qualification, current pricing or stock evidence.

## Verification and reproduction

The isolated main checkout passed 23 wiring, 6 power and 4 pipeline tests on KiCad 9.0.2. [Original 9.0.2 reports](../reports/stage-3-2/kicad-9.0.2/) were saved before running the baseline. [Original 10.0.9 snapshot](../reports/stage-3-2/kicad-10.0.9/) is unchanged.

| Real CLI run | Wiring | Power | Pipeline replay | ERC errors Hub / Pod | Warnings |
|---|---:|---:|---:|---:|---:|
| [Installed KiCad 9.0.2](../reports/) | 25 | 14 | 4 | 2 / 3 | 0 |
| [KiCad 10.0.9 from unpacked package](../reports/stage-3-2-1/kicad-10.0.9/) | 25 | 14 | 4 | 2 / 3 | 0 |

Both CLI versions freshly generated PDF, XML and ERC. The pipeline tests replay fixtures, including deliberately missing exports and changed ERC findings. Replays do not establish CLI compatibility by themselves. XML comparison showed 178 Hub and 38 Pod endpoints identical between versions. The tests constrain the original map plus explicit deltas, the sole power output U4.3, all cables and jumper choices, divider values, bleed, DNP and optional paths. Visual inspection of both versions found readable U1 and monitor labels, distinct DNP crosses, intact protection chain, four ports, Pod jumper and floating motor connections without clipping. Pod renders matched the previous revision for each CLI.

**ERC remains open.** All five are `power_pin_not_driven`. [Hub](../reports/Hub.rpt) U1.15 GND and U4.1 BAT_SW lack a declared driver through the passive source interface. [Pod](../reports/Pod.rpt) U1.5 3V3_L, U1.6 GND and U2.5 3V3_H arrive via a separate cable. The XML harness checks connectivity only. Verify delivered power and return paths and review how the complete assembly models the source before closing these errors. No added power flags, exclusions or severity changes. Regression success requires this exact error set.

Run from repository root with Bash, Python 3 and KiCad CLI on PATH. Use separate clean copies per CLI to preserve snapshots. The shell script runs ERC, XML and PDF export into temporary storage, tests wiring and power, then publishes to the local reports directory only on success.

```bash
python3 tools/power_budget.py > docs/power_budget.md
python3 tools/power_budget.py --sweep > docs/power_scenarios.csv
bash tests/verify.sh
python3 tests/test_pipeline.py
pdftoppm -r 80 -singlefile -png reports/Hub.pdf /tmp/h321
pdftoppm -r 96 -singlefile -png reports/Pod.pdf /tmp/p321
```

To check the saved 10.0.9 exports independently of a live KiCad installation, run the following fixture checks.

```bash
WIRING_REPORTS=reports/stage-3-2-1/kicad-10.0.9 python3 tests/test_wiring.py
WIRING_REPORTS=reports/stage-3-2-1/kicad-10.0.9 python3 tests/test_pipeline.py
python3 -B tests/test_power.py
```
