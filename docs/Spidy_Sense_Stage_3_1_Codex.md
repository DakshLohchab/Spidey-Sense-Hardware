# Spidy Sense | Stage 3.1 • Hub and pod wiring

**Codex task** — Implement and verify the signal interfaces below in two editable KiCad projects. Stop for review before power design, footprints, PCB layout or fabrication. Work locally in the selected repository. Do not publish, merge, order or change repository settings.

## What the team needs

One ESP32-S3 hub receives four microphones. Four identical pods connect to the hub using identical straight-through cables. Each carries an INMP441 breakout and a DRV2605L breakout. The motor sits off the PCB in the cap band. A uses a rated LRA. B uses a compatible ERM with different firmware configuration and calibration. Both share the same connector. Keep the ₹4,500 delivered ceiling in mind. No motor or connector has purchase approval.

## 1 • Hub GPIO contract

Use Espressif DevKitC-1 v1.1 as a **reference only** for the N16R8 board. The numbers in the third column refer to the manufacturer's J1 header, independent of our PCB references. Check the actual board before assigning pads. Label unused or omitted contacts clearly. Keep USB, boot and memory pins free.

| GPIO | Function at ESP32 | Reference J1 pin |
|---|---|---|
| 4 | I2S0 BCLK output | 4 |
| 5 | I2S0 WS output | 5 |
| 6 | I2S0 DATA_FB input | 6 |
| 7 | I2S1 DATA_RL input | 7 |
| 8 | upstream SDA open drain | 12 |
| 9 | upstream SCL open drain | 15 |
| 10 | I2S1 BCLK input wired to GPIO4 | 16 |
| 11 | I2S1 WS input wired to GPIO5 | 17 |
| 12 | EN_F output | 18 |
| 13 | EN_R output | 19 |
| 14 | TCA_RESET_N active low | 20 |
| 15 | EN_B output | 8 |
| 16 | EN_L output | 9 |

Make the two clock loopbacks short hub connections before the branch resistors. GPIO10/11 must remain inputs. Drive four BCLK branches and four WS branches with one provisional 33 Ω resistor per branch at the source. Do not join branches after the resistors. Verify edges with actual cables later. Add a single 100 kΩ pull-down per shared data line on the hub and a provisional 33 Ω series resistor at each mic SD output. Check for existing breakout resistors. Expose test pads on both data lines, clocks, upstream bus, both rails and ground.

## 2 • Cable contract

Propose a keyed 2 × 6 connector. Pin numbers are electrical contacts. Check mating view, stripe, pitch and strain relief before committing a footprint. All cables must map 1 to 1 through 12 to 12. Use common ground. Never short the two 3.3 V rails together.

| Pin | Hub to pod function | Pin | Hub to pod function |
|---|---|---|---|
| 1 | GND | 2 | branch BCLK |
| 3 | GND | 4 | branch WS |
| 5 | SD back to assigned pair | 6 | 3V3_L logic to mic |
| 7 | mux SCn to driver SCL | 8 | mux SDn to driver SDA |
| 9 | GND | 10 | 3V3_H to driver |
| 11 | dedicated active-high EN | 12 | GND |

Pin 5 is audio data. Pin 8 is I²C data. Use distinct net labels. Name the hub ports J2–J5 and the pod cable J1. Pod J2 is the two-pin motor connector.

| Hub | Wearer's direction | GPIO input | JP1 strap | Mux channel / mask | Enable GPIO |
|---|---|---|---|---|---|
| J2 | Front | 6 | 1–2 low | 0 / 0x01 | 12 |
| J3 | Right | 7 | 1–2 low | 1 / 0x02 | 13 |
| J4 | Back | 6 | 2–3 high | 2 / 0x04 | 15 |
| J5 | Left | 7 | 2–3 high | 3 / 0x08 | 16 |

JP1 pins are 1 GND, 2 mic L/R, 3 logic 3.3 V. Fit exactly one bridge per pod. Low means the first audio slot, high means the second. Opposite slots let two microphones share one wire. A wrong strap can put two outputs on the same slot. Verify any onboard strap first. Add local 100 nF at mic VDD. Keep its acoustic hole clear.

## 3 • Control and power boundaries

- Put the MPU6050 upstream with AD0 low (0x68). Verify board regulator and bus levels before connection. TCA9548A A0–A2 low (0x70), RESET_N pulled to 3V3_L with 10 kΩ if absent. Start at 100 kHz. Select exactly one channel for an active DRV2605L (0x5A), or zero for idle. Deselecting a channel alone does not stop playback.
- Provide optional 4.7 kΩ SDA/SCL pull-up pairs on the upstream and each downstream segment. Inspect existing resistors, check powered rail sequencing and calculate combined resistance and rise time before populating. Reject any 5 V pull-up. Flag possible back-power when only one rail is live.
- Each EN has a provisional local 10 kΩ pull-down. Confirm no conflicting onboard pull-up or hard tie. Keep all EN low during boot and on faults. Require firmware timeout, watchdog and measured reset and disconnect tests. Only one motor at once. Check breakout VDD bypass, REG capacitor and IN/TRIG wiring against TI. Connect OUT+ and OUT− only to the floating motor pair. Leave actuator settings unresolved until the model is known.
- Show switched 5 V, logic 3.3 V, haptic 3.3 V and common ground as explicit stage 3.2 boundaries. No battery or charger. Do not imply the supplies are verified. Keep external power separate from USB flashing. Do not invent header positions, regulator margins or protection circuits to clear ERC.

## 4 • Deliver and test

1. Record KiCad version. Create hardware/Hub and hardware/Pod with matching .kicad_pro and .kicad_sch files, portable project symbol libraries and readable pin names. Use a clear DRAFT title. Give logical module symbols no physical footprints until measured. Include a numbered cable drawing and assembly table.
2. Save docs/pinmap.csv and docs/cable.csv. Export both schematic PDFs and inspect at normal zoom for overlaps, reversed connectors and legibility.
3. Run kicad-cli sch erc and kicad-cli sch export netlist --format kicadxml on both. Preserve raw reports. If unavailable, report exactly what was skipped. No blanket exclusions or fictitious power drivers.
4. Write a repeatable test using the exported XML and an independent expected mapping from this brief. Check all 48 cable contacts, GPIO assignments, clocks through their resistors, separate supplies, common ground, individual enables, mux channels, motor terminals, and opposite straps in a four-instance assembly model. Require failing tests for a swapped SDA/SCL pair, a duplicate slot and a short between rails in temporary test fixtures. Leave the real designs intact.
5. Return changed paths, commands, test counts, ERC counts and unresolved questions. Separate verified logical wiring from physical assumptions. Stop at HOLD for review. A clean ERC does not prove timing, motor shutdown or board fit.

## Tuesday • Before buying or powering

Photograph both sides of the candidate boards beside a ruler. Confirm N16R8 marking, header count and row spacing, four identical mics with selectable L/R, four drivers with controllable EN, accessible mux reset and four matched cable sets. Record connector part numbers and mating orientation. Require motor model, ratings, quantity and price including tax. For LRA get resonant frequency and rated RMS voltage. For ERM get rated voltage and starting current. Leave unknown motors unpowered.

Bench target after parts arrive — 16 kHz, two 32-bit slots per bus, 1.024 MHz BCLK. Arm I2S1 before starting I2S0. Check a common equidistant acoustic impulse over repeated restarts for pair offsets. Then check 60,000 consecutive 10 ms blocks in ten minutes with front/right/back/left order. Block counts alone cannot prove sample alignment.

## Primary references

- [DevKitC-1 v1.1 header tables](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)
- [ESP32-S3 I²S](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/i2s.html)
- [TDK INMP441](https://product.tdk.com/system/files/dam/doc/product/sw_piezo/mic/mems-mic/data_sheet/inmp441.pdf)
- [TI TCA9548A](https://www.ti.com/lit/ds/symlink/tca9548a.pdf)
- [TI DRV2605L](https://www.ti.com/lit/ds/symlink/drv2605l.pdf)
- [TDK MPU6050](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Datasheet.pdf)
