# Stage 0 Specification — Autonomous 2-Axis SAM Turret (v1)

**Status:** Complete (Baseline for Stage 1 Bring-Up)  
**Target Platform:** Arduino UNO Q (Qualcomm Debian Linux MPU + STM32U585 Real-Time MCU)  
**Version Scope:** v1 Optical Target Tracking & Safe Visual Lock-On (No Projectile Launcher)

---

## 1. Mission & Engineering Objectives

Build a deterministic, bench-testable 2-axis (pan/tilt) autonomous optical tracking turret that demonstrates aerospace/defense embedded systems discipline:

1. **Heterogeneous Compute Partitioning:** Decouple non-deterministic computer vision and Wi-Fi telemetry (Linux MPU) from deterministic real-time actuation, safety interlocks, and watchdog enforcement (STM32U585 MCU).
2. **Deterministic Verification:** Use fiducial markers (**ArUco / AprilTag**) in v1 to eliminate detector ambiguity so closed-loop control dynamics (rise time, overshoot, settling time, steady-state error) can be quantitatively measured and reproduced.
3. **Fail-Safe Hardware Interlock:** Guarantee that the 5 mW 650 nm visual lock-on laser cannot energize unless *both* the physical DPDT missile-cover switch is armed *and* the STM32 FSM is in `LOCKED` with a live MPU heartbeat.
4. **Power Integrity:** Completely isolate high-current servo/laser transients from the UNO Q compute rail via a fused external 5V bus with local bulk + high-frequency decoupling and a clean common ground.

---

## 2. System Requirements

### 2.1 Functional Requirements
| ID | Requirement | Verification Method |
| :--- | :--- | :--- |
| **FR-01** | MPU shall detect the configured ArUco/AprilTag target and compute normalized error `(err_x, err_y) ∈ [-1.0, +1.0]` at ≥30 Hz. | Bench test with printed marker + HUD FPS/telemetry log (Stage 3). |
| **FR-02** | MPU shall transmit framed control packets containing `(err_x, err_y, target_valid, seq_id, crc8)` to the MCU at 30 Hz. | Bridge packet counter & CRC error rate test (Stage 3/4). |
| **FR-03** | MCU shall drive pan (`D5`) and tilt (`D6`) servos with dedicated **50 Hz** hardware-timer PWM (`1000–2000 µs` pulse range) and enforce software mechanical travel limits. | Oscilloscope / logic analyzer frequency & pulse-width capture (Stage 2). |
| **FR-04** | MCU shall execute a 2-axis PID control loop with anti-windup and slew/angle clamping during `TRACKING` and `LOCKED`. | Step-response test & CSV plot analysis (Stage 4/5). |
| **FR-05** | MCU shall implement a 4-state FSM: `SAFE`, `ARMED_SEARCH`, `TRACKING`, `LOCKED`. | Deterministic unit/bench transition walkthrough (Stage 2/4). |
| **FR-06** | MCU shall assert the laser MOSFET gate (`D7`) *only* in `LOCKED` while hardware arm switch (`D8`) reads Armed (`LOW`). | Bench interlock fault injection test (Stage 2). |
| **FR-07** | MCU shall drive the Arduino Modulino Buzzer over Qwiic (`Wire1` / `I2C4`) with distinct audio patterns for arming, acquisition, lock-on, and watchdog timeout. | Audible functional test (Stage 2). |
| **FR-08** | MPU shall stream an annotated Wi-Fi MJPEG HUD showing crosshair, target bounding box, `(err_x, err_y)`, `seq_id`, and FPS. | Browser/client stream check over Wi-Fi (Stage 3). |

### 2.2 Safety & Reliability Requirements
| ID | Requirement | Rationale |
| :--- | :--- | :--- |
| **SR-01** | **Communication Watchdog (250 ms):** If no valid packet with advancing `seq_id` arrives within `250 ms`, MCU must immediately disable `D7` (laser OFF), halt tracking updates, and exit `TRACKING`/`LOCKED`. | Prevents runaway tracking or stuck laser if Linux MPU hangs, crashes, or drops frames. |
| **SR-02** | **Hardware Interlock Override:** Closing/disarming the DPDT missile-cover switch must physically disconnect laser power (Pole 1) and pull `D8` `HIGH` (Pole 2), forcing `SAFE` within one control tick. | Independent hardware fail-safe cannot be defeated by firmware bugs. |
| **SR-03** | **Reset-Safe Laser Gate:** `D7` drives a 2N7000 MOSFET through a 220 Ω gate resistor with a 10 kΩ pull-down to GND. | Ensures laser stays OFF during MCU boot, reset, or high-Z pin states. |
| **SR-04** | **Power Isolation:** External 5V rail (Wago 221, 5A fuse, 1000 µF + 0.1 µF caps) supplies all servo and laser current; common GND only to UNO Q. Never draw actuator power from UNO Q 5V pin. | Prevents UNO Q brownouts, Linux filesystem corruption, and regulator damage. |
| **SR-05** | **GPIO Electrical Limits:** Respect 3.3V logic / 20 mA max per STM32 pin; never apply 5V to non-5V-tolerant pins (`A0`, `A1`, `D3`). | Prevents permanent STM32U585 silicon damage. |
| **SR-06** | **No Projectile Launcher (v1):** Effector is strictly a 5 mW 650 nm visual lock-on laser diode. | Keeps v1 safe for indoor bench testing and portfolio demonstrations. |

---

## 3. Finite State Machine (FSM) Specification

```mermaid
stateDiagram-v2
    [*] --> SAFE
    SAFE --> ARMED_SEARCH : Arm switch == ARMED (D8 LOW)
    ARMED_SEARCH --> SAFE : Arm switch == DISARMED (D8 HIGH)
    ARMED_SEARCH --> TRACKING : Comm alive AND target_valid == 1
    TRACKING --> SAFE : Arm switch == DISARMED
    TRACKING --> ARMED_SEARCH : target_valid == 0 OR Watchdog > 250ms
    TRACKING --> LOCKED : |err_x| <= lock_tol AND |err_y| <= lock_tol for lock_dwell_ms
    LOCKED --> SAFE : Arm switch == DISARMED
    LOCKED --> TRACKING : |err_x| > unlock_tol OR |err_y| > unlock_tol
    LOCKED --> ARMED_SEARCH : target_valid == 0 OR Watchdog > 250ms
```

### State Outputs
| State | Pan/Tilt Servos | Laser Gate (`D7`) | Buzzer (`Wire1`) |
| :--- | :--- | :--- | :--- |
| `SAFE` | Center / Safe Home (or hold parked) | **LOW (OFF)** | Silent (short disarm chirp on entry) |
| `ARMED_SEARCH` | Hold last safe pose or gentle search sweep | **LOW (OFF)** | Periodic low-duty ready/fault beep |
| `TRACKING` | Active 2-axis PID closed-loop tracking | **LOW (OFF)** | Acquisition chirp on entry |
| `LOCKED` | Active 2-axis PID fine tracking | **HIGH (ON)** (only if DPDT armed) | Continuous/pulsed lock-on tone |

---

## 4. Timing & Performance Targets (v1)

- **Camera / Vision Pipeline Rate:** ≥ 30 FPS (target frame processing time ≤ 25 ms).
- **MPU → MCU Packet Rate:** 30 Hz nominal (`33.3 ms` period).
- **MCU Control Loop Rate:** 50 Hz (`20 ms` period, phase-aligned with 50 Hz servo PWM refresh).
- **Communication Watchdog Timeout:** `250 ms` (~7–8 missed frames at 30 Hz).
- **Lock-On Hysteresis:** Enter `LOCKED` when `|err_x| ≤ 0.06` and `|err_y| ≤ 0.06` continuously for `300 ms`; exit `LOCKED` → `TRACKING` if `|err_x| > 0.10` or `|err_y| > 0.10`.
- **Stage 5 Control Metrics Goals (Target):**
  - 20° step settling time (within ±5%): `< 0.6 s`
  - Overshoot: `< 15%`
  - Steady-state normalized error: `< 0.03`

---

## 5. 6-Stage Build Roadmap & Exit Gates

1. **Stage 0 — Planning & Architecture (Complete):**
   - Deliverables: Stage 0 spec, Pinout/ICD, Power/Safety doc, BOM, initial repository structure & skeletons.
   - Exit Gate: Architecture reviewed; all pin conflicts, power rules, and safety interlocks documented.
2. **Stage 1 — Power & Compute Bring-Up (Current):**
   - Deliverables: Assembled external 5V rail (5A fuse, Wago 221, 1000 µF + 0.1 µF caps), multimeter verification, UNO Q Debian SSH access, STM32 hello-world & bridge ping.
   - Exit Gate: Stable 5.0V ±5% rail under dummy load; verified common GND; MPU and MCU both programmable and exchanging test heartbeat.
3. **Stage 2 — STM32 Actuators & Safety:**
   - Deliverables: Verified 50 Hz hardware-timer PWM on `D5`/`D6`, calibrated pan/tilt travel limits, working DPDT interlock + 2N7000 laser stage on `D7`/`D8`, Modulino Buzzer on `Wire1`, verified 250 ms watchdog trip.
   - Exit Gate: Scope confirms 50 Hz PWM (NOT 500 Hz); flipping DPDT off cuts laser immediately regardless of firmware state; halting test packets trips watchdog in ~250 ms.
4. **Stage 3 — Linux Vision & Telemetry:**
   - Deliverables: OpenCV ArUco/AprilTag tracker running at ≥30 FPS on UNO Q MPU, normalized `(err_x, err_y)` computation, Wi-Fi MJPEG HUD, CSV telemetry logger.
   - Exit Gate: Smooth live HUD over Wi-Fi with accurate sign conventions (`+err_x` right, `+err_y` down) and sustained ≥30 FPS.
5. **Stage 4 — Integration & PID Tuning:**
   - Deliverables: End-to-end MPU↔MCU closed-loop tracking, tuned pan/tilt PID gains, anti-windup verification, recorded step-response datasets.
   - Exit Gate: Turret reliably acquires, tracks, and locks onto moving ArUco marker without oscillation or brownouts.
6. **Stage 5 — Polish, Metrics & Portfolio:**
   - Deliverables: Generated step-response plots (`scripts/plot_step_response.py`), quantitative latency/accuracy table in `docs/benchmarks/`, clean wiring dress-up, demo recording, final recruiter README pass.
   - Exit Gate: Reproducible bench demo + complete metrics documented in repo.

---

## 6. Key Technical Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Using Zephyr default `analogWrite()` (~500 Hz) on servos | Servo jitter, overheating, or burnout | Strictly configure dedicated 50 Hz hardware timer PWM on `D5`/`D6` and verify with oscilloscope before connecting servos. |
| Servo stall current causing UNO Q brownout/reboot | Linux corruption, lost tracking | External 5V rail with 5A fuse, 1000 µF bulk cap, Wago 221 distribution, common GND only. |
| Applying 5V to non-5V-tolerant pins (`A0`, `A1`, `D3`) | Permanent MCU pin/chip damage | Leave `A0`, `A1`, `D3` unused; use `INPUT_PULLUP` (3.3V internal) to GND for switches. |
| Camera-to-turret mounting axis inversion | Positive feedback runaway | Verify `(err_x, err_y)` sign convention with servos disconnected / low gain first (`PAN_INVERT`, `TILT_INVERT` flags in `config.h`). |
| Moving tilt cable fatigue / intermittent ground | Glitchy PWM or laser flicker | Provide strain-relieved service loop across pan/tilt axes; anchor harness before Wago distribution block. |
