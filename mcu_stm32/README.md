# STM32U585 Real-Time MCU Firmware (`mcu_stm32/`)

Real-time control firmware for the **Arduino UNO Q STM32U585** microcontroller. This subsystem owns deterministic 50 Hz servo actuation, 2-axis PID control, hardware safety interlock sensing, the 250 ms communication watchdog, and audible status feedback via the Arduino Modulino Buzzer (`Wire1` / `I2C4`).

---

## Critical Hardware & Zephyr RTOS Notes

### 1. Do NOT Use Default `analogWrite()` for Servos (500 Hz Hazard)
On the Arduino UNO Q (Zephyr-backed core), standard `analogWrite()` defaults to **~500 Hz**, whereas standard 5V hobby servos expect **50 Hz (`20,000 µs` period)** with `1000–2000 µs` high pulses.
- Driving analog/standard hobby servos at 500 Hz causes chatter, overheating, or permanent motor/driver damage.
- `sam_turret_mcu.ino` isolates PWM output inside `writeServoPulseUs(...)` so Stage 2 binds directly to a **50 Hz hardware timer / Zephyr PWM channel** (`period = 20000 us`) on `D5` (Pan) and `D6` (Tilt).
- **Mandatory Stage 2 Gate:** Probe `D5` and `D6` with an oscilloscope or logic analyzer to confirm **50.0 Hz (`20.0 ms` period)** and `1500 µs` center pulse **before** connecting physical servos.

### 2. Pinout & Electrical Rules
- `D5` — Pan Servo 50 Hz HW Timer PWM (3.3V signal)
- `D6` — Tilt Servo 50 Hz HW Timer PWM (3.3V signal)
- `D7` — Laser 2N7000 MOSFET Gate (`220 Ω` series + `10 kΩ` pull-down to GND; forced `LOW` at boot)
- `D8` — DPDT Arming Switch Sense (`INPUT_PULLUP`; `LOW` = ARMED, `HIGH` = SAFE)
- `Qwiic` (`Wire1` / `I2C4`) — Arduino Modulino Buzzer
- **Restricted:** Never apply 5V to non-5V-tolerant pins **`A0`, `A1`, `D3`**. Max **20 mA** per GPIO pin.

---

## Files in `sam_turret_mcu/`
- `sam_turret_mcu.ino` — Main 50 Hz control loop, FSM, watchdog, hardware interlock enforcement, and actuator/buzzer hooks.
- `config.h` — Central pin assignments, mechanical travel limits, servo pulse bounds, PID gains, and watchdog/lock thresholds.
- `fsm.h` — 4-state safety FSM (`SAFE`, `ARMED_SEARCH`, `TRACKING`, `LOCKED`).
- `pid.h` — Reusable anti-windup PID controller with clamped output.
- `protocol.h` — 13-byte binary MPU↔MCU packet schema, CRC-8/SMBUS (`0x07`), and non-blocking streaming frame parser.

---

## Stage 2 Bring-Up Checklist
1. Flash `sam_turret_mcu.ino` with servos and laser **disconnected**.
2. Verify `D5` and `D6` output clean **50 Hz** (`20 ms`) `1500 µs` pulses on a scope/logic analyzer.
3. Verify `D7` stays `LOW` across boot, reset, and while DPDT switch is disarmed (`D8 = HIGH`).
4. Toggle DPDT switch to ARMED (`D8 = LOW`) and verify FSM transitions `SAFE` → `ARMED_SEARCH` and Modulino Buzzer chimes.
5. Inject synthetic 30 Hz test frames (`target_valid = 1`, `err_x = 0`, `err_y = 0`) and confirm `LOCKED` transition + `D7 = HIGH`; stop packets and confirm `D7` drops `LOW` within **~250 ms**.
6. Flip DPDT switch closed while in `LOCKED` and confirm immediate hardware laser cutoff and transition to `SAFE`.
