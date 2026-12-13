# Wiring Topology & Pre-Power Verification Checklist

## 1. Power & Signal Topology

```text
  [ External 5V PSU (>=5A) ]
       │               │
      (+)             (-)
       │               │
   [ 5A Fuse ]         │
       │               │
  [ Wago 221: +5V_EXT ] ────┬──────────────────────────────┐
       │   │   │            │                              │
       │   │   │      [ 1000 µF Cap ]               [ 0.1 µF Cap ]
       │   │   │      (observe + / -)                      │
       │   │   │            │                              │
       │   │   │            └──────────────┬───────────────┘
       │   │   │                           │
       │   │   ├──► Pan Servo VCC          │
       │   │   ├──► Tilt Servo VCC         │
       │   │   └──► DPDT Pole 1 (IN)       │
       │   │             │                 │
       │   │        DPDT Pole 1 (OUT)      │
       │   │             │                 │
       │   │        [ 5mW Laser (+) ]      │
       │   │        [ 5mW Laser (-) ]      │
       │   │             │                 │
       │   │         Drain (D)             │
       │   │      [ 2N7000 MOSFET ]        │
       │   │         Source (S) ───────────┼──► [ Wago 221: GND_COMMON ]
       │   │                               │        │    │    │    │
       │   │                               │        │    │    │    └──► UNO Q GND
       │   │                               │        │    │    └───────► Pan Servo GND
       │   │                               │        │    └────────────► Tilt Servo GND
       │   │                               │        └─────────────────► DPDT Pole 2 (COM)

  [ Arduino UNO Q (Powered Separately via USB-C / Dedicated Compute Supply) ]
       ├── D5 (50 Hz HW PWM) ──────────────────────► Pan Servo Signal
       ├── D6 (50 Hz HW PWM) ──────────────────────► Tilt Servo Signal
       ├── D7 ──[ 220 Ω ]──┬───────────────────────► 2N7000 Gate (G)
       │                   └──[ 10 kΩ ]────────────► GND_COMMON
       ├── D8 (INPUT_PULLUP) ──────────────────────► DPDT Pole 2 (NO — Armed = GND)
       └── Qwiic (Wire1 / I2C4) ───────────────────► Arduino Modulino Buzzer
```

---

## 2. Hard Wiring Rules
1. **No Bridge Between `+5V_EXT` and UNO Q `5V`:** Confirm open circuit between the external 5V Wago bus and the UNO Q `5V` header pin.
2. **Single Common Ground Reference:** Tie `GND_COMMON` to UNO Q `GND` at the Wago 221 bus to prevent ground loops and ensure clean PWM/MOSFET referencing.
3. **Avoid Restricted Pins:** Keep `A0`, `A1`, and `D3` completely disconnected (non-5V-tolerant).
4. **2N7000 Pinout Verification (TO-92 flat face toward you, pins down):**
   - Left = **Source (S)** → `GND_COMMON`
   - Middle = **Gate (G)** → `220 Ω` to `D7` + `10 kΩ` to `GND_COMMON`
   - Right = **Drain (D)** → Laser cathode `(-)`
   *(Always verify against the exact manufacturer datasheet for your MOSFET package.)*

---

## 3. Pre-Power-On Continuity & Bring-Up Checklist (Stage 1 & 2)

Complete every check with power **OFF** first:
- [ ] **Short Check:** Multimeter continuity across `+5V_EXT` and `GND_COMMON` reads **open** (after capacitor initial charging pulse settles).
- [ ] **Rail Isolation Check:** Continuity between `+5V_EXT` and UNO Q `5V` pin reads **open**.
- [ ] **Common Ground Check:** Continuity between `GND_COMMON` Wago bus, servo GND leads, 2N7000 Source, and UNO Q `GND` reads **< 0.5 Ω**.
- [ ] **Electrolytic Polarity:** 1000 µF capacitor stripe (`-`) is connected to `GND_COMMON`.
- [ ] **Fuse Installed:** 5A fuse seated cleanly on `+5V_EXT` input line.
- [ ] **DPDT Pole 1 Check:** With missile cover **CLOSED**, continuity across Pole 1 is **open**; with cover **OPEN / ARMED**, continuity is **closed**.
- [ ] **DPDT Pole 2 Check:** With missile cover **CLOSED**, `D8` to `GND` is **open**; with cover **OPEN / ARMED**, `D8` to `GND` is **closed**.
- [ ] **MOSFET Gate Pull-Down Check:** Resistance from 2N7000 Gate to `GND_COMMON` reads `~10 kΩ` with UNO Q powered off.

Power-on staged verification:
- [ ] **Step A (Rail Only, Servos/UNO Q Disconnected):** Power external 5V PSU → confirm `5.00 V ± 0.15 V` at Wago `+5V_EXT`.
- [ ] **Step B (PWM Check Before Connecting Servos):** Flash Stage 2 firmware to UNO Q → probe `D5` and `D6` on oscilloscope/logic analyzer → confirm **50 Hz (`20.0 ms` period)** and `1500 µs` center pulse.
- [ ] **Step C (Attach Servos & Interlock Test):** Connect servos + laser module, keep missile cover closed, verify laser cannot illuminate even if `D7` is forced high in test mode.
