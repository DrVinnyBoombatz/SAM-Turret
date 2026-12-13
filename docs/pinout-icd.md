# Hardware Pinout & MPU↔MCU Interface Control Document (ICD)

This document defines the electrical pin assignments for the **Arduino UNO Q STM32U585 MCU** and the communication contract between the **Qualcomm Debian Linux MPU** and **STM32U585 MCU**.

---

## 1. STM32U585 Draft Pinout

### Electrical Domain Constraints
- **Logic Voltage:** 3.3V CMOS
- **Max GPIO Current:** **20 mA max** per pin (do not drive coils, lasers, or servo power directly from GPIO)
- **Non-5V-Tolerant Pins:** **`A0`, `A1`, `D3`** — **NEVER apply 5V** to these pins.

### Pin Assignment Table
| Signal Name | UNO Q Pin | Mode | Active Level / Waveform | Connected Hardware & Protection |
| :--- | :--- | :--- | :--- | :--- |
| `PIN_PAN_PWM` | `D5` | Hardware Timer PWM Out | **50 Hz** (`20 ms` period), `1000–2000 µs` pulse | Pan servo signal line (3.3V logic compatible). Servo VCC from external 5V rail. |
| `PIN_TILT_PWM` | `D6` | Hardware Timer PWM Out | **50 Hz** (`20 ms` period), `1000–2000 µs` pulse | Tilt servo signal line (3.3V logic compatible). Servo VCC from external 5V rail. |
| `PIN_LASER_GATE` | `D7` | Digital Output (Push-Pull) | `HIGH` (3.3V) = ON, `LOW` (0V) = OFF | 220 Ω series gate resistor → **2N7000** MOSFET gate + 10 kΩ pull-down to GND. |
| `PIN_ARM_SWITCH` | `D8` | Digital Input (`INPUT_PULLUP`) | `LOW` = ARMED, `HIGH` = SAFE (fail-safe open) | DPDT missile-cover switch Pole 2 (switches `D8` to GND when armed). |
| `MODULINO_BUZZER` | Qwiic (`Wire1` / `I2C4`) | I2C Master (3.3V) | Standard I2C (`100 kHz` / `400 kHz`) | Arduino Modulino Buzzer for arming, acquisition, lock-on, and fault tones. |
| `GND_REF` | `GND` | Ground Reference | `0 V` | Tied to external 5V rail common GND (Wago 221 GND bus). |
| *DO NOT USE WITH 5V* | `A0`, `A1`, `D3` | Reserved / Unused | **3.3V max strictly** | Non-5V-tolerant pins — leave unpopulated in v1. |

> **Zephyr PWM Warning:** On Arduino UNO Q, the default `analogWrite()` PWM frequency under Zephyr is **~500 Hz**, which is unsafe for standard 50 Hz hobby servos. `D5` and `D6` **must** be configured via dedicated 50 Hz hardware timer / Zephyr PWM period (`20000 us`) and verified on a scope/logic analyzer in Stage 2 before connecting servos.

---

## 2. MPU → MCU Tracking Command Frame (30 Hz)

### Transport Layer
- **Physical/Logical Channel:** Arduino UNO Q internal MPU↔MCU serial/RPC bridge (prototype-compatible over standard UART `115200` baud, `8N1`, little-endian).
- **Nominal Cadence:** **30 Hz** (`33.33 ms` nominal interval).
- **Watchdog Timeout:** **250 ms** on MCU. A frame only resets the watchdog if:
  1. Start-of-frame magic bytes match (`0xAA 0x55`),
  2. `crc8` passes verification, and
  3. `seq_id` differs from the previously accepted `seq_id` (prevents stale/replayed frames from keeping the watchdog alive).

### Binary Packet Layout (13 Bytes, Little-Endian)

| Offset | Size (B) | Field | Type | Description |
| :---: | :---: | :--- | :--- | :--- |
| `0` | 1 | `sync0` | `uint8_t` | Fixed preamble byte `0xAA` |
| `1` | 1 | `sync1` | `uint8_t` | Fixed preamble byte `0x55` |
| `2` | 1 | `msg_type` | `uint8_t` | `0x01` = Tracking Command (`MSG_TRACK_CMD`) |
| `3` | 2 | `seq_id` | `uint16_t` | Monotonic frame sequence number (`0..65535` wrapping) |
| `5` | 2 | `err_x_milli` | `int16_t` | Normalized X error scaled by `1000` (`-1000..+1000` → `-1.000..+1.000`) |
| `7` | 2 | `err_y_milli` | `int16_t` | Normalized Y error scaled by `1000` (`-1000..+1000` → `-1.000..+1.000`) |
| `9` | 1 | `target_valid` | `uint8_t` | `0` = No valid target, `1` = Valid ArUco/AprilTag detected |
| `10` | 1 | `flags` | `uint8_t` | Bitfield (`bit0`: request center/reset, `bit1..7`: reserved `0`) |
| `11` | 1 | `reserved` | `uint8_t` | Reserved `0x00` (alignment / future confidence byte) |
| `12` | 1 | `crc8` | `uint8_t` | CRC-8/SMBUS (poly `0x07`, init `0x00`) computed over bytes `[2..11]` |

> **Why fixed-point `int16_t` (`milli`)?** Fixed-point scaling avoids floating-point ABI/NaN edge cases across heterogeneous compilers while delivering `0.001` normalized resolution (sub-pixel precision at 640×480 and 1280×720).

### Coordinate & Sign Convention
- Frame origin is the **optical center** `(W/2, H/2)`:
  - `err_x = (target_cx - W/2) / (W/2)` → **`+err_x` means target is to the RIGHT of crosshair.**
  - `err_y = (target_cy - H/2) / (H/2)` → **`+err_y` means target is BELOW crosshair.**
- Servo directional signs are configured exclusively in `mcu_stm32/sam_turret_mcu/config.h` (`PAN_SIGN`, `TILT_SIGN`) so mechanical mounting changes never require modifying the vision pipeline.

---

## 3. MCU → MPU Telemetry Frame (Optional / Stage 4)

To support quantitative step-response logging and HUD state display, the MCU may emit a compact telemetry packet (or CSV debug line during bench tuning) at 20–30 Hz containing:
- `seq_echo` (`uint16_t`): Last processed MPU `seq_id`
- `fsm_state` (`uint8_t`): `0=SAFE`, `1=ARMED_SEARCH`, `2=TRACKING`, `3=LOCKED`
- `arm_switch` (`uint8_t`): `0=DISARMED`, `1=ARMED`
- `watchdog_ok` (`uint8_t`): `0=EXPIRED`, `1=ALIVE`
- `pan_deg_x10` (`int16_t`): Commanded pan angle in tenths of a degree
- `tilt_deg_x10` (`int16_t`): Commanded tilt angle in tenths of a degree
- `laser_on` (`uint8_t`): `0=OFF`, `1=ON`

---

## 4. CRC-8 Reference Algorithm (Polynomial `0x07`)

Both `mcu_stm32/sam_turret_mcu/protocol.h` and `mpu_linux/src/sam_turret_mpu/bridge.py` implement identical CRC-8/SMBUS:
- Polynomial: `0x07`
- Initial value: `0x00`
- Reflect input/output: `false`
- Final XOR: `0x00`
- Coverage: Bytes `2` through `11` inclusive (`msg_type` .. `reserved`).
