# Bill of Materials (BOM) — Autonomous 2-Axis SAM Turret (v1)

> Reference BOM for Stage 0 planning and Stage 1–2 hardware bring-up. Update exact part numbers, vendors, and measured currents as hardware is finalized.

---

## 1. Compute & Sensing
| Subsystem | Component | Qty | Key Specs / Notes |
| :--- | :--- | :---: | :--- |
| Dual-Brain Compute | **Arduino UNO Q** | 1 | Qualcomm Debian Linux MPU + STM32U585 real-time MCU (3.3V GPIO, 20 mA max/pin) |
| Vision Sensor | USB Webcam / Camera Module | 1 | ≥ 30 FPS at 640×480 or 1280×720; manual exposure/auto-focus disable preferred for low motion blur |
| Audio Feedback | **Arduino Modulino Buzzer** | 1 | Qwiic I2C (`Wire1` / `I2C4`, 3.3V) |
| Qwiic Cable | 4-pin JST-SH Qwiic Cable | 1 | Connects UNO Q Qwiic port to Modulino Buzzer |

## 2. Actuation & Mechanical
| Subsystem | Component | Qty | Key Specs / Notes |
| :--- | :--- | :---: | :--- |
| Pan / Tilt Actuators | Standard 5V Hobby Servos (Metal Gear Recommended) | 2 | **50 Hz PWM** (`1000–2000 µs`); powered strictly from external 5V rail |
| Pan / Tilt Gimbal | 2-Axis Pan/Tilt Bracket Kit | 1 | Rigid mount for camera + laser pointer bore-sighting |
| Base & Mounting | Project Enclosure / Weighted Base Plate | 1 | Prevents turret recoil/tipping during rapid step inputs |
| Cable Management | Braided Cable Sleeve, Zip Ties, Adhesive Cable Anchors | 1 set | Strain relief across moving pan & tilt axes |

## 3. Power Rail & Protection
| Subsystem | Component | Qty | Key Specs / Notes |
| :--- | :--- | :---: | :--- |
| External Servo/Laser PSU | 5V DC Regulated Power Supply (≥ 5A) | 1 | Dedicated rail isolated from UNO Q 5V pin |
| Overcurrent Protection | Inline Fuse Holder + **5A Fuse** | 1 | Placed on `+5V_EXT` immediately at supply input |
| Power Distribution | **Wago 221** Lever-Nut Connectors (3-way / 5-way) | 2–4 | Clean bus distribution for `+5V_EXT` and `GND_COMMON` |
| Bulk Decoupling | **1000 µF** Electrolytic Capacitor (16V or 25V rated) | 1 | Placed across `+5V_EXT` and `GND_COMMON` near servo taps |
| HF Decoupling | **0.1 µF (100 nF)** Ceramic Capacitor (50V) | 1–2 | Placed in parallel with 1000 µF cap |
| Wiring | 18–20 AWG Silicone Hookup Wire (Power) + 22–24 AWG (Signals) | 1 set | Red (`+5V_EXT`), Black (`GND_COMMON`), distinct signal colors |

## 4. Safety Interlock & Visual Lock-On Effector (v1)
| Subsystem | Component | Qty | Key Specs / Notes |
| :--- | :--- | :---: | :--- |
| Visual Lock-On Laser | **5 mW 650 nm Red Laser Diode Module (5V)** | 1 | Visual lock-on only — **no projectile launcher in v1** |
| Low-Side Switch | **2N7000** N-Channel MOSFET (TO-92) | 1 | Switches laser cathode to `GND_COMMON` from `D7` (3.3V gate) |
| Gate Current Limiter | **220 Ω** 1/4W Resistor | 1 | Series between `D7` and 2N7000 gate |
| Reset-Safe Pull-Down | **10 kΩ** 1/4W Resistor | 1 | Between 2N7000 gate and `GND_COMMON` |
| Physical Arming Switch | **DPDT Missile-Cover Toggle Switch** | 1 | Pole 1: hardware cut on laser `+5V_EXT`; Pole 2: `D8` (`INPUT_PULLUP`) to GND |
| Prototyping | Mini Solderless Breadboard / Perfboard | 1 | Houses 2N7000 + 220 Ω + 10 kΩ + decoupling caps cleanly |

## 5. Bench Bring-Up & Verification Tools
- Digital Multimeter (continuity + DC voltage check prior to power-on)
- Oscilloscope or Logic Analyzer (mandatory in Stage 2 to verify **50 Hz** PWM on `D5`/`D6`)
- Printed Matte ArUco Fiducial Target (`scripts/generate_aruco_target.py`)
- Class 3R Laser Safety Glasses (650 nm rated, recommended for extended bench testing)
