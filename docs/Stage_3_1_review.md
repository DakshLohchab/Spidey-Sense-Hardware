# Stage 3.1 • Signal wiring review

> Historical record. Phase 3.2 retires the four-pin Hub J1 and U1 5V mapping. See the [current review](Stage_3_2_review.md). For the original evidence use [the archived tree](https://github.com/DakshLohchab/Spidey-Sense-Hardware/tree/db322989599e4025bca1646134e800fc625a64ad).

**DRAFT — HOLD before purchasing, powering or assigning footprints.** The two projects model breakout interfaces. U pin numbers are local logical IDs. Use the signal names and [pin map](pinmap.csv) to identify the reference board contacts. No board measurements, supply design, firmware tests or actuator selection are implied.

| Editable project | Drawing | KiCad XML | Raw ERC | Errors | Warnings |
|---|---|---|---|---:|---:|
| [Hub](../hardware/Hub/Hub.kicad_pro) | [A3](../reports/Hub.pdf) | [Hub](../reports/Hub.xml) | [Hub](../reports/Hub.rpt) | 3 | 0 |
| [Pod](../hardware/Pod/Pod.kicad_pro) | [A4](../reports/Pod.pdf) | [Pod](../reports/Pod.xml) | [Pod](../reports/Pod.rpt) | 3 | 0 |

All six errors are **power_pin_not_driven**. Hub U1.14, U1.15 and U2.7 represent 5V_SW, GND and 3V3_L. Pod U1.5, U1.6 and U2.5 represent 3V3_L, GND and 3V3_H. Hub J1 is a passive stage boundary. The haptic rail has no hub power consumer to trigger ERC there. The pod receives power via passive J1. There are no flags, suppressions or invented sources. Re-evaluate every finding when real sources exist.

## Cable and assembly

Proposed family for evaluation only — polarized shrouded 2 × 6 IDC headers with keyed sockets and ribbon strain relief. No part or pitch selected. Each row below pairs two adjacent contacts. The right-hand numbers repeat the left-hand electrical IDs. This diagram specifies continuity, not a mating-face orientation.

```text
 Hub J2/J3/J4/J5       straight ribbon       Pod J1       odd / even
      01  02   ==========================   01  02       GND / branch BCLK
      03  04   ==========================   03  04       GND / branch WS
      05  06   ==========================   05  06       AUDIO return / 3V3_L
      07  08   ==========================   07  08       driver SCL / driver SDA
      09  10   ==========================   09  10       GND / 3V3_H
      11  12   ==========================   11  12       active-high EN / GND
```

Verify all [48 contacts](cable.csv) and isolation on **unplugged** cables. In particular, common ground on the boards can conceal a swapped or open ground conductor. Record connector part numbers, actual mating view, key, pin 1 stripe, pitch and strain relief before layout.

| Wearer | Hub | I²S RX | JP1 bridge / audio slot | Mux / mask | EN |
|---|---|---|---|---|---|
| Front | J2 | GPIO6 | 1–2 / first | 0 / 0x01 | GPIO12 |
| Right | J3 | GPIO7 | 1–2 / first | 1 / 0x02 | GPIO13 |
| Back | J4 | GPIO6 | 2–3 / second | 2 / 0x04 | GPIO15 |
| Left | J5 | GPIO7 | 2–3 / second | 3 / 0x08 | GPIO16 |

JP1 is open in the generic drawing. Fit exactly one bridge on each pod after checking for an onboard strap. Pin 1 is ground, 2 is L/R and 3 is 3V3_L. Both bridges short the rail. Identical slots on one data line cause contention. On all pods J2.1 and J2.2 are floating OUT+ and OUT− to one off-board motor. Never ground either terminal.

## Independent document checks

The [brief](Spidy_Sense_Stage_3_1_Codex.md) links the original vendor sites. These returned HTTP 403 here. The links below pin the Espressif source files and third-party copies of manufacturer PDFs actually checked. Confirm current revisions and actual module schematics before release.

**Controller.** [Espressif DevKitC-1 v1.1, J1 and power options](https://github.com/espressif/esp-dev-kits/blob/fb42ad1fced7f2457137263c2b7492850f978bce/docs/en/esp32-s3-devkitc-1/user_guide_v1.1.rst) matches all 13 reference assignments. Manufacturer J1 is independent of hub J1. Leave remaining contacts unused, especially USB, boot and memory signals. GPIO15/16 also serve an optional 32 kHz crystal, so check the actual board. External 5 V, external 3.3 V and USB power are mutually exclusive options. Disconnect external power before flashing and avoid driving an unpowered pod. The DevKit's onboard logic supply is not tied to the separate 3V3_L boundary. Check voltage compatibility and sequencing across those domains too.

**Clocks and audio.** [ESP-IDF I²S, standard mode](https://github.com/espressif/esp-idf/blob/0f63afa6673fd08e62542a16731fe0f9933075f7/docs/en/api-reference/peripherals/i2s.rst) lists two S3 controllers and Philips one-bit delay. [InvenSense DS-INMP441-00 rev 1.1, tables 2–4, power modes and digital interface](https://github.com/Belal-Elshinnawey/audio_spatial_filter/blob/ea729d62cc6b914c73da9463f79cdebd0b2ddc56/INMP441.pdf) requires 64 clocks per stereo frame. At 16 kHz × 2 × 32 the 1.024 MHz clock is within 0.5–3.2 MHz. Capture 24 valid bits per slot and discard padding. Align WS polarity for low first. GPIO10/11 must stay inputs on the short pre-resistor loops. Avoid a second clock master.

Check CHIPEN high, port clearance, local 100 nF and existing SD resistors on each breakout. The shared 100 kΩ bias suits tri-stated outputs. Reassess parallel onboard pulls. The eight clock and four SD series values of 33 Ω are starting points. Measure loading, return delay, overshoot and edge timing on the real harness including both receivers. Check WS hold ≥20 ns and SCK high/low ≥50 ns at the microphones. Do not clock unpowered microphones.

**Startup trap.** The initial 2¹⁸ SCK cycles take about **256 ms** at this clock, longer than the datasheet's 85 ms example at 3.072 MHz. Exclude startup silence from alignment checks. Arm I²S1 RX before starting I²S0. Repeat an equidistant impulse after restarts and measure inter-pair offsets. Then verify 60,000 consecutive 10 ms blocks (160 samples per channel each) in ten minutes in front/right/back/left order. Counts cannot prove sample alignment.

**Upstream and mux.** [InvenSense PS-MPU-6000A-00 rev 3.4, electrical characteristics](https://github.com/MatthewClar-k/Self-Balancing-Robot/blob/7c032f02e117928658cf9a3f073a1eb8da3fe961/Datasheets/MPU6050.pdf) gives AD0 low → 0x68, VDD 2.375–3.46 V and VLOGIC ≤ VDD. Check module regulator dropout and actual pull-up voltages. [TI SCPS207G, reset and control register](https://github.com/mcauser/micropython-tca9548a/blob/1a80d15bd245028b0ce4657cc1bc3f023aa860cd/docs/tca9548a.pdf) gives 1110 followed by A2:A0, hence 0x70 with all low. GPIO14 drives active-low RESET_N. Fit R11 only if the module lacks the pull-up. Reset clears selection. The chip permits multiple channels, so enforce zero at idle and a single selected bit for 0x5A access. Complete the selection write with STOP. Leave channels 4–7 unused.

**Pull-ups and partial power.** Start at 100 kHz. R12–R21 are DNP options, upstream to logic and downstream to haptic. Verify pulls exist where required when segments are isolated. Reject 5 V pulls. A selected pass switch couples segments. With equal 3.3 V levels, two 4.7 kΩ pulls approximate 2.35 kΩ and 1.23 mA at 0.4 V low. For a lumped 200 pF example, 0.8473 × R × C yields 398 ns (796 ns with one pull), against 1000 ns for standard mode. Measure actual capacitance, VOL and rise times with onboard pulls included. Check sink limits and supply tolerances. Passing the example grants no population approval.

**Driver safety.** [TI SLOS854C, §§6.1, 8.3.11, 8.5 and 9.2.2.2](https://github.com/ssheld/stm32-drv2605l-library/blob/0df957210fdd4cb29c26862da4f544f0959bfc4f/datasheets/drv2605l_datasheet.pdf) specifies 0x5A and a 2–5.2 V supply. EN, SDA and SCL absolute maxima are VDD + 0.3 V. A high EN or connected bus with 3V3_H off can violate this limit. Reverse sequencing can also back-power logic. Prohibit partial power and hot plugging until independently resolved. Separate rail names do not provide isolation.

Confirm 100 nF near VDD, 1 µF REG to ground and unused IN/TRIG grounded on the breakout. Reject hard-high EN. A 10 kΩ onboard pull-up against the proposed 10 kΩ pull-down gives 1.65 V at 3.3 V, above TI's 1.3 V minimum high. Verify low ≤0.5 V during boot, faults and reset. Keep every EN low by default. Permit one motor at most. Stop playback and deassert EN before changing channels. Mux deselection and the driver's I²C protocol watchdog cannot guarantee shutdown. Require firmware timeout, independent watchdog response and measured reset, bus-loss and disconnect behavior under controlled bench conditions.

## Open gates

Photograph both sides against a ruler. Check N16R8 marking, header counts and spacing, four identical selectable mics, four controllable drivers, accessible mux reset and four matched cable sets. Obtain models, quantities and delivered prices including tax against ₹4,500. For A obtain LRA resonant frequency (check 125–300 Hz per reviewed revision) and rated RMS voltage. For B obtain ERM rated voltage and starting current. Verify current and voltage compatibility. Set actuator mode, rated voltage, clamp, feedback and calibration separately for each model. Leave unknown motors unpowered. No purchasing or physical implementation authorized.

## Verification

Run `bash tests/verify.sh` from the repository root with KiCad CLI 9.0.2, English reports and Python 3. The script runs ERC, KiCad XML and PDF exports on both projects and then `python3 tests/test_wiring.py`. Running Python alone checks the saved exports. The ERC regression checks the six known findings and does not clear them.

Ten tests passed, including rejection of three separate in-memory mutations (driver SDA/SCL swap, duplicate front/back slot and shorted Pod rails). The assembly maps four independent copies of pod connections through the CSV to hub nets and checks the expected connections independently. KiCad cannot check actual fitted bridges, harness orientation, firmware, mechanical fit or analog behavior.

Inspected both exported pages at normal reading scale, including contact order, labels, DNP markings and title margins. Moved the Pod notes clear of the title border and rechecked. No remaining visible overlap or electrical numbering reversal found.
