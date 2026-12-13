# Power Isolation & Hardware Safety Interlock Design

This document specifies the electrical safety architecture for the **Autonomous 2-Axis SAM Turret (v1)**. Every rule below is mandatory before applying power in Stage 1 and Stage 2.

---

## 1. Power Rail Separation Architecture

### Why Separate Power Rails Are Mandatory
Pan/tilt hobby servos draw sharp stall/inrush current spikes (`0.8 A – 2.5 A` per servo) during rapid step changes. Drawing this current from the Arduino UNO Q `5V` header pin risks voltage droop, brownout resets on the STM32U585, and unclean shutdowns / filesystem corruption on the Qualcomm Debian Linux MPU.

### External 5V Power Bus Specification
- **Source:** Dedicated regulated external **5V DC** power supply (recommended ≥ 5V / 5A continuous, e.g., bench PSU or dedicated 5V UBEC/adapter).
- **Overcurrent Protection:** Inline **5A fast/medium-blow blade or glass fuse** placed immediately downstream of the external 5V positive terminal, before the distribution block.
- **Distribution:** **Wago 221** lever-nut distribution blocks (one dedicated bus for `+5V_EXT`, one dedicated bus for `GND_COMMON`) for secure, tool-free, strain-relieved wiring.
- **Local Decoupling (Mounted Close to Servo Bus):**
  - **1000 µF (≥10V or 16V rated) electrolytic capacitor** across `+5V_EXT` and `GND_COMMON` to absorb servo start/stall current transients. *(Observe polarity!)*
  - **0.1 µF (100 nF) ceramic capacitor** in parallel across `+5V_EXT` and `GND_COMMON` to shunt high-frequency switching/brush noise.
- **Ground Reference:** Connect **one clean wire** from `GND_COMMON` (Wago 221 GND bus) to an Arduino UNO Q `GND` pin so PWM signals (`D5`, `D6`), MOSFET gate (`D7`), and arming sense (`D8`) share a solid 0V reference.
- **Prohibited Connections:**
  - **NEVER** connect `+5V_EXT` to the UNO Q `5V` pin.
  - **NEVER** power servos or the 5 mW laser diode from the UNO Q `5V` or `3.3V` pins.
  - **NEVER** apply 5V to non-5V-tolerant pins **`A0`, `A1`, `D3`**.

---

## 2. Visual Lock-On Laser & 2N7000 MOSFET Stage

Version 1 uses a **5 mW, 650 nm red laser diode** solely as a visual lock-on indicator (**no projectile launcher in v1**). Because typical 5 mW 5V laser diode modules draw `~25–40 mA`, they exceed the STM32U585's **20 mA per-pin GPIO limit** and must be switched externally.

### Low-Side MOSFET Switching Circuit (`D7`)
```text
           +5V_EXT (via DPDT Pole 1 — Hardware Safety Cut)
                          │
                    [ + Laser Diode Module (5 mW, 650 nm) ]
                          │
                          ├── Drain (D)
  UNO Q D7 ──[ 220 Ω ]────┼── Gate (G)   2N7000 N-Channel MOSFET
                    │     └── Source (S) ──► GND_COMMON
                 [10 kΩ]
                    │
                GND_COMMON
```

### Component Rationale
- **2N7000 N-Channel MOSFET:** Logic-level small-signal MOSFET (`V_GS(th)` typically `~2.1 V`, `I_D` continuous `200 mA`), comfortably switches a `~30 mA` laser diode from a `3.3 V` STM32 GPIO.
  - *Stage 2 Bring-Up Note:* Measure `V_DS` across the 2N7000 when `D7 = 3.3V` under laser load to verify low voltage drop and full brightness; if a particular 2N7000 lot has a high `V_GS(th)` near `3.0 V`, substitute a lower-threshold logic-level N-MOSFET (e.g., `BSS138` or `IRLML2502`).
- **220 Ω Gate Series Resistor:** Limits peak gate charge inrush current (`3.3 V / 220 Ω ≈ 15 mA < 20 mA` pin limit) and damps parasitic ringing.
- **10 kΩ Gate-to-GND Pull-Down Resistor:** Guarantees `V_GS = 0 V` (laser strictly OFF) during STM32 power-up, reset, flashing, or faulted high-Z pin states.

---

## 3. DPDT Missile-Cover Hardware Interlock

A **DPDT (Double-Pole, Double-Throw) missile-cover toggle switch** enforces two-layer safety:

| Pole | Circuit Function | Cover CLOSED (SAFE) | Cover OPEN + Toggle UP (ARMED) |
| :--- | :--- | :--- | :--- |
| **Pole 1 (Power Cut)** | Series break in `+5V_EXT` feed to laser diode anode | **OPEN CIRCUIT** (laser physically unpowered) | **CLOSED** (laser rail energized; still gated by 2N7000 + MCU `LOCKED` state) |
| **Pole 2 (Logic Sense)** | Connects UNO Q `D8` (`INPUT_PULLUP`) to `GND_COMMON` | **OPEN** (`D8` pulled `HIGH` = 3.3V → `SAFE`) | **CLOSED to GND** (`D8` reads `LOW` → `ARMED`) |

### Fail-Safe Behavior
- If the wire to `D8` breaks or disconnects, `INPUT_PULLUP` pulls `D8` `HIGH`, forcing the FSM into `SAFE`.
- Even if firmware were completely frozen with `D7` stuck `HIGH`, flipping the missile cover down physically severs laser power on Pole 1.

---

## 4. Laser & Bench Safety Rules (v1)

1. Treat the 5 mW 650 nm laser diode as a **Class 3R** optical hazard: never look directly into the beam or point at people, pets, mirrors, or glossy surfaces.
2. Perform all Stage 2–4 bench tests against a matte, non-reflective backstop (e.g., printed matte ArUco target on cardboard/foamcore).
3. Keep the missile cover **CLOSED (SAFE)** whenever adjusting wiring, mounting brackets, or flashing firmware.
4. Keep the **Modulino Buzzer (`Wire1` / `I2C4`)** enabled during armed tests so `LOCKED` and watchdog faults are immediately audible.
