# Autonomous 2-Axis SAM Turret (v1)

> **Dual-brain optical target-tracking turret built on the Arduino UNO Q** — combining Debian Linux computer vision (Qualcomm MPU) with deterministic real-time closed-loop control, hardware safety interlocks, and watchdog supervision (STM32U585 MCU).

[![Stage](https://img.shields.io/badge/Stage-0%20Complete%20%7C%20Starting%20Stage%201-blue)](#6-stage-build-roadmap)
[![Platform](https://img.shields.io/badge/Platform-Arduino%20UNO%20Q%20(MPU%20%2B%20STM32U585)-teal)](#dual-brain-architecture)
[![Safety](https://img.shields.io/badge/v1%20Effector-5mW%20Visual%20Lock--On%20Only-green)](#hardware-constraints-power-isolation--safety-interlock)

---

## Project Overview

This project implements a closed-loop, 2-axis (pan/tilt) autonomous optical tracking platform designed using real-world aerospace, defense, and embedded systems engineering practices. Rather than running vision and actuation on a single undifferentiated loop, the architecture splits **non-deterministic perception** and **hard real-time control** across the two heterogeneous processors on the **Arduino UNO Q**:

- **Qualcomm Debian Linux MPU (`mpu_linux/`)** handles camera acquisition, deterministic **ArUco / AprilTag** fiducial detection (for repeatable v1 verification), normalized coordinate error calculation `(err_x, err_y)`, telemetry logging, and a live Wi-Fi HUD stream.
- **STM32U585 Real-Time MCU (`mcu_stm32/`)** executes the 2-axis PID servo control loop, drives dedicated **50 Hz hardware-timer PWM** (avoiding Zephyr's default 500 Hz `analogWrite()`), enforces a **250 ms communication watchdog**, monitors a **physical hardware arming interlock**, and runs a strict **Finite State Machine (FSM)**.

### Why This Architecture Matters (Systems Engineering Focus)
- **Deterministic Control Partitioning:** Isolates Linux OS scheduling jitter from timing-critical servo PWM, safety interlocks, and fault handling.
- **Defense-in-Depth Hardware Safety:** Visual lock-on indication (5 mW 650 nm red laser diode) is gated by *both* MCU FSM logic (`LOCKED` state) and a physical **DPDT missile-cover toggle switch** + low-side **2N7000 MOSFET** stage. **No projectile launcher is included in v1.**
- **Formal Interface Control & Fault Tolerance:** Explicit MPU↔MCU Interface Control Document (ICD) carrying `err_x`, `err_y`, `target_valid`, and monotonic `seq_id` at 30 Hz, guarded by checksum validation and a 250 ms dead-man watchdog.
- **Verification-Driven Development:** Structured across 6 gated build stages with bench bring-up checks and quantitative PID step-response metrics (rise time, overshoot, settling time, steady-state error).

---

## Dual-Brain Architecture

```mermaid
flowchart LR
    subgraph MPU["Qualcomm Debian Linux MPU (mpu_linux/)"]
        CAM["USB/CSI Camera"] --> CV["OpenCV ArUco / AprilTag\nTarget Detector"]
        CV --> ERR["Normalized Error Calc\n(err_x, err_y, target_valid)"]
        ERR --> HUD["Wi-Fi MJPEG HUD\n& CSV Telemetry Logger"]
        ERR --> TX["30 Hz Framed Bridge TX\n(err_x, err_y, target_valid, seq_id, CRC)"]
    end

    TX -- "Internal Bridge / UART @ 30 Hz" --> RX

    subgraph MCU["STM32U585 Real-Time MCU (mcu_stm32/)"]
        RX["Packet Parser +\n250 ms Comm Watchdog"] --> FSM["Safety FSM\nSAFE | ARMED_SEARCH | TRACKING | LOCKED"]
        SW["DPDT Missile-Cover Switch\n(D8 INPUT_PULLUP)"] --> FSM
        FSM --> PID["2-Axis PID Controller\n(Pan / Tilt + Limits)"]
        PID --> PWM["50 Hz Hardware-Timer PWM\n(D5 Pan, D6 Tilt)"]
        FSM --> LASER["Laser Gate Drive (D7)\n2N7000 MOSFET Stage"]
        FSM --> BUZZ["Modulino Buzzer\n(Qwiic Wire1 / I2C4)"]
    end

    subgraph PWR["Isolated External 5V Power Rail"]
        PSU["External 5V Supply -> 5A Fuse\n-> Wago 221 + 1000uF / 0.1uF Caps"]
    end

    PSU -- "5V Servo Power + Common GND" --> PWM
    PSU -- "Switched 5V via DPDT + MOSFET" --> LASER
```

### MPU → MCU Control Contract (Summary)
| Field | Type | Range / Semantics | Notes |
| :--- | :--- | :--- | :--- |
| `err_x` | `float32` (or scaled `int16`) | `[-1.0, +1.0]` | Horizontal pixel error normalized to half-frame width (`+` = target right) |
| `err_y` | `float32` (or scaled `int16`) | `[-1.0, +1.0]` | Vertical pixel error normalized to half-frame height (`+` = target down) |
| `target_valid` | `uint8` | `0` or `1` | `1` only when target ArUco/AprilTag ID passes detection confidence |
| `seq_id` | `uint16` | `0..65535` wrapping | Monotonic frame counter incremented at 30 Hz |
| `crc8` | `uint8` | CRC-8/MAXIM | Rejects corrupted frames before FSM/PID ingestion |

- **Nominal cadence:** **30 Hz** (`~33.3 ms` period).
- **Watchdog timeout:** **250 ms** without a valid frame advancing `seq_id` immediately forces the MCU out of `TRACKING`/`LOCKED`, disables the laser gate (`D7 = LOW`), silences/flags lock audio, and transitions to a safe hold/search state (`SAFE` if disarmed, `ARMED_SEARCH` / fault hold if armed).

See [docs/pinout-icd.md](docs/pinout-icd.md) for the complete binary frame layout and state transition table.

---

## Hardware Constraints, Power Isolation & Safety Interlock

### Power Isolation Rules (Critical)
- **Dedicated External 5V Rail:** Pan/tilt servos and the 5 mW laser diode are powered exclusively from a dedicated external 5V supply distributed via **Wago 221** lever connectors, protected by an inline **5A fuse**, and stabilized with **1000 µF electrolytic** (bulk transient) + **0.1 µF ceramic** (high-frequency) decoupling capacitors.
- **Common Ground Only:** The external 5V rail shares a **common GND** reference with the Arduino UNO Q.
- **Never Backfeed / Overload UNO Q:** Servos and laser power are **never** drawn from the UNO Q `5V` header pin.

### Electrical & Pin Safety Rules
- **3.3V Logic Domain:** STM32U585 GPIO operates at **3.3V** with a **20 mA maximum** source/sink limit per pin.
- **Non-5V-Tolerant Pins:** **Never apply 5V** to `A0`, `A1`, or `D3`.
- **Servo PWM Frequency Hazard:** Standard analog/digital hobby servos require **50 Hz** (`20 ms` period, `1000–2000 µs` pulse). On UNO Q / Zephyr, default `analogWrite()` runs at **~500 Hz** — **do not use `analogWrite()` for servos**. Stage 2 firmware uses dedicated **50 Hz hardware-timer PWM**.

### Visual Lock-On & Hardware Interlock
- **Effector (v1):** 5 mW, 650 nm red laser diode used purely as a visual lock-on indicator (**no projectile launcher in v1**).
- **Low-Side MOSFET Switch:** Driven from `D7` through a **2N7000** N-channel MOSFET with a **220 Ω** series gate resistor (limits gate inrush / protects GPIO) and a **10 kΩ** gate-to-GND pull-down resistor (guarantees laser stays OFF during MCU reset or high-Z boot).
- **Physical Arming Switch:** A **DPDT missile-cover toggle switch** provides dual-pole safety:
  - **Pole 1 (Hardware Cut):** Physically breaks the laser power path when the cover is closed/disarmed, independent of software.
  - **Pole 2 (Logic Sense):** Connects `D8` (`INPUT_PULLUP`) to `GND` when armed so the STM32 FSM deterministically knows the physical safety state.
- **Audio Feedback:** **Arduino Modulino Buzzer** connected via Qwiic (`Wire1` / `I2C4`) emits distinct tones for arming, target acquisition, lock-on, and watchdog faults.

Full schematics and checklists live in [docs/power-safety.md](docs/power-safety.md) and [hardware/wiring-topology.md](hardware/wiring-topology.md).

---

## Draft STM32U585 Pinout

| Signal | UNO Q Pin | Direction / Mode | Electrical & Functional Notes |
| :--- | :--- | :--- | :--- |
| Pan Servo PWM | `D5` | Output (HW Timer PWM) | **50 Hz** (`1000–2000 µs`), 3.3V signal to servo; power from external 5V rail |
| Tilt Servo PWM | `D6` | Output (HW Timer PWM) | **50 Hz** (`1000–2000 µs`), 3.3V signal to servo; power from external 5V rail |
| Laser MOSFET Gate | `D7` | Digital Output (Push-Pull) | Via **220 Ω** series resistor to 2N7000 gate + **10 kΩ** pull-down to GND |
| Arming Switch Sense | `D8` | Digital Input (`INPUT_PULLUP`) | DPDT Pole 2 to GND (`LOW` = Armed, `HIGH` = Safe/Disarmed) |
| Modulino Buzzer | Qwiic (`Wire1` / `I2C4`) | I2C (3.3V) | Lock-on, arming, and fault audio cues |
| *Restricted Pins* | `A0`, `A1`, `D3` | *Reserved / Avoid 5V* | **Non-5V-tolerant** — keep isolated from 5V signals |

---

## 6-Stage Build Roadmap

| Stage | Focus | Key Exit Gate | Status |
| :---: | :--- | :--- | :---: |
| **Stage 0** | Planning & Architecture | System spec, pinout/ICD, power/safety design, and repo baseline committed | **Complete** |
| **Stage 1** | Power & Compute Bring-Up | Verified external 5V rail (fuse + caps + common GND), UNO Q Linux SSH & STM32 blink/bridge test | **In Progress** |
| **Stage 2** | STM32 Actuators & Safety | Verified 50 Hz HW PWM on `D5`/`D6`, mechanical travel limits, DPDT interlock + 2N7000 laser cut, buzzer tones, 250 ms watchdog trip test | Planned |
| **Stage 3** | Linux Vision & Telemetry | Deterministic ArUco/AprilTag tracking at ≥30 FPS, normalized `(err_x, err_y)` output, live Wi-Fi MJPEG HUD | Planned |
| **Stage 4** | Integration & PID Tuning | Closed-loop pan/tilt tracking over 30 Hz bridge, tuned PID gains, logged step-response curves | Planned |
| **Stage 5** | Polish, Metrics & Portfolio | Quantitative performance report (settling time, overshoot, latency), demo video, final documentation | Planned |

---

## Repository Layout

```text
sam-turret/
├── README.md                          # Project overview, architecture, pinout, and roadmap
├── .gitignore                         # Python, OpenCV media, Arduino/Zephyr/CMake, logs, OS/IDE ignores
├── docs/
│   ├── stage0-spec.md                 # Stage 0 requirements, FSM, budgets, and risk register
│   ├── pinout-icd.md                  # STM32 pinout & MPU<->MCU 30 Hz binary protocol ICD
│   ├── power-safety.md                # Isolated 5V rail, 2N7000 + DPDT interlock, laser safety rules
│   └── benchmarks/
│       └── README.md                  # Step-response & PID tuning log template (Stage 4/5)
├── mcu_stm32/
│   ├── README.md                      # STM32U585 build notes & 50 Hz HW timer PWM guide
│   └── sam_turret_mcu/
│       ├── sam_turret_mcu.ino         # Main real-time control loop, FSM, watchdog, and actuator drivers
│       ├── config.h                   # Pin map, travel limits, PID gains, timing constants
│       ├── fsm.h                      # Safety FSM states & transition definitions
│       ├── pid.h                      # Anti-windup PID controller
│       └── protocol.h                 # Framed 30 Hz packet definition & CRC-8 verifier
├── mpu_linux/
│   ├── README.md                      # Debian Linux MPU setup & HUD usage
│   ├── requirements.txt               # Python + OpenCV + Flask + PySerial dependencies
│   └── src/sam_turret_mpu/
│       ├── __init__.py
│       ├── config.py                  # Camera, ArUco, transport, and HUD configuration
│       ├── tracker.py                 # OpenCV ArUco/AprilTag detector & (err_x, err_y) calculator
│       ├── bridge.py                  # 30 Hz framed packet transmitter + dry-run mode
│       ├── hud.py                     # Wi-Fi MJPEG telemetry HUD server skeleton
│       └── main.py                    # Main vision & telemetry pipeline entrypoint
├── hardware/
│   ├── BOM.md                         # Bill of Materials with ratings and sourcing notes
│   ├── wiring-topology.md             # Power/signal wiring diagram & pre-power continuity checklist
│   └── mechanical-notes.md            # Pan-tilt mounting, CG balancing, and moving-harness strain relief
└── scripts/
    ├── setup_mpu_env.sh               # Debian Linux venv bootstrap script for UNO Q MPU
    ├── generate_aruco_target.py       # Printable ArUco test target generator
    └── plot_step_response.py          # Telemetry CSV parser & step-response metrics/plotter
```

---

## Quickstart

### 1. Linux MPU Environment (Stage 1 & 3)
```bash
cd mpu_linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Dry-run webcam ArUco tracking with Wi-Fi telemetry HUD (no MCU required)
PYTHONPATH=src python3 -m sam_turret_mpu.main --source 0 --dry-run --hud
```

### 2. Generate a Printable ArUco Test Target
```bash
python3 scripts/generate_aruco_target.py --id 42 --output aruco_id42.png
```

### 3. STM32U585 MCU Firmware (Stage 2)
Open `mcu_stm32/sam_turret_mcu/sam_turret_mcu.ino` in the Arduino IDE / Arduino App Lab targeting **Arduino UNO Q (STM32U585)**. Review `config.h` and verify the 50 Hz hardware timer PWM configuration on `D5` and `D6` with an oscilloscope or logic analyzer **before** attaching servos. See [mcu_stm32/README.md](mcu_stm32/README.md).

---

## Safety Notice

This project is an educational and portfolio robotics platform for optical target tracking and real-time control systems engineering. Version 1 uses a low-power 5 mW 650 nm visual lock-on laser behind a physical DPDT hardware interlock and contains **no projectile launcher**. Always wear appropriate eye protection / follow Class 3R laser bench-safety practices and never direct the beam toward people, aircraft, or reflective hazards.
