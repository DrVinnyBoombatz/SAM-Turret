/**
 * Autonomous 2-Axis SAM Turret (v1) — STM32U585 Real-Time MCU Firmware Skeleton
 *
 * Target: Arduino UNO Q (STM32U585 real-time core)
 * Responsibilities:
 *   1. Parse 30 Hz framed target-error packets from Qualcomm Debian Linux MPU.
 *   2. Enforce 250 ms communication watchdog (requiring monotonic seq_id advances).
 *   3. Read physical DPDT missile-cover arming switch (D8 INPUT_PULLUP) and enforce
 *      4-state Safety FSM: SAFE -> ARMED_SEARCH -> TRACKING -> LOCKED.
 *   4. Execute 50 Hz 2-axis PID control loop and drive 50 Hz hardware-timer PWM (D5/D6).
 *   5. Gate 5 mW visual lock-on laser MOSFET (D7) ONLY in LOCKED while hardware armed.
 *   6. Drive Arduino Modulino Buzzer over Qwiic (Wire1 / I2C4) for state/fault cues.
 *
 * CRITICAL HARDWARE RULES:
 *   - NEVER use Zephyr default analogWrite() (~500 Hz) on servo pins D5/D6!
 *   - Servos and laser are powered from an isolated external 5V rail (Wago 221, 5A fuse,
 *     1000 uF + 0.1 uF caps) with common GND to UNO Q.
 *   - NEVER apply 5V to non-5V-tolerant pins A0, A1, D3. 3.3V / 20 mA max per GPIO.
 */

#include <Arduino.h>
#include <Wire.h>
#include <math.h>

#include "config.h"
#include "fsm.h"
#include "pid.h"
#include "protocol.h"

using namespace turret;

namespace {

// -----------------------------------------------------------------------------
// Global State & Controllers
// -----------------------------------------------------------------------------
SystemStatus  gStatus;
FrameParser   gParser;
PidController gPanPid(PAN_KP, PAN_KI, PAN_KD, PID_INTEGRAL_LIMIT, MAX_SLEW_DEG_PER_TICK);
PidController gTiltPid(TILT_KP, TILT_KI, TILT_KD, PID_INTEGRAL_LIMIT, MAX_SLEW_DEG_PER_TICK);

bool     gHasSeenPacket    = false;
uint16_t gLastAcceptedSeq  = 0;
uint32_t gLastValidRxMs    = 0;
uint32_t gLockBandStartMs  = 0;
bool     gInLockBand       = false;
uint32_t gLastControlMs    = 0;
uint32_t gLastTelemetryMs  = 0;

// -----------------------------------------------------------------------------
// Utility Helpers
// -----------------------------------------------------------------------------
float clampFloat(float value, float minVal, float maxVal) {
  if (value < minVal) return minVal;
  if (value > maxVal) return maxVal;
  return value;
}

uint16_t degToPulseUs(float deg) {
  const float clamped = clampFloat(deg, SERVO_MIN_DEG, SERVO_MAX_DEG);
  const float ratio = (clamped - SERVO_MIN_DEG) / (SERVO_MAX_DEG - SERVO_MIN_DEG);
  return static_cast<uint16_t>(
      SERVO_MIN_PULSE_US + ratio * static_cast<float>(SERVO_MAX_PULSE_US - SERVO_MIN_PULSE_US));
}

// -----------------------------------------------------------------------------
// Hardware Abstraction Stubs (To Be Bound & Scope-Verified in Stage 2)
// -----------------------------------------------------------------------------

void initServoPwm50Hz() {
  // STAGE 2 TODO:
  // Configure dedicated 50 Hz (20,000 us period) hardware-timer PWM on PIN_PAN_PWM (D5)
  // and PIN_TILT_PWM (D6) using the Arduino UNO Q / Zephyr PWM API (e.g., pwm_set_dt or
  // STM32 hardware timer driver).
  //
  // WARNING: Do NOT call analogWrite(D5, ...) or analogWrite(D6, ...) — Zephyr's default
  // analogWrite() frequency is ~500 Hz and will damage standard 50 Hz hobby servos!
  pinMode(PIN_PAN_PWM, OUTPUT);
  digitalWrite(PIN_PAN_PWM, LOW);
  pinMode(PIN_TILT_PWM, OUTPUT);
  digitalWrite(PIN_TILT_PWM, LOW);
}

void writeServoPulseUs(uint8_t pin, uint16_t pulseUs) {
  const uint16_t safePulseUs = static_cast<uint16_t>(
      clampFloat(static_cast<float>(pulseUs),
                 static_cast<float>(SERVO_MIN_PULSE_US),
                 static_cast<float>(SERVO_MAX_PULSE_US)));

  // STAGE 2 TODO:
  // Write `safePulseUs` (1000..2000 us) with a fixed 20,000 us period to the hardware timer
  // channel associated with `pin` (D5 or D6).
  (void)pin;
  (void)safePulseUs;
}

void applyServoAngles(float panDeg, float tiltDeg) {
  gStatus.panDeg  = clampFloat(panDeg, PAN_MIN_LIMIT_DEG, PAN_MAX_LIMIT_DEG);
  gStatus.tiltDeg = clampFloat(tiltDeg, TILT_MIN_LIMIT_DEG, TILT_MAX_LIMIT_DEG);

  writeServoPulseUs(PIN_PAN_PWM, degToPulseUs(gStatus.panDeg));
  writeServoPulseUs(PIN_TILT_PWM, degToPulseUs(gStatus.tiltDeg));
}

bool readArmSwitchArmed() {
  // DPDT Pole 2 pulls D8 LOW when missile cover is open & switch is toggled ARMED.
  // Disconnected wire or closed cover -> INPUT_PULLUP reads HIGH -> SAFE.
  return digitalRead(PIN_ARM_SWITCH) == LOW;
}

void setLaserGate(bool enable) {
  // Defense-in-depth guard: never energize D7 unless BOTH hardware armed AND FSM == LOCKED.
  const bool permitted = enable && gStatus.armSwitchArmed && (gStatus.state == FsmState::LOCKED);
  gStatus.laserEnabled = permitted;
  digitalWrite(PIN_LASER_GATE, permitted ? HIGH : LOW);
}

void initBuzzerQwiic() {
  // Arduino Modulino Buzzer sits on Qwiic (Wire1 / I2C4 on UNO Q).
  // STAGE 2 TODO: Initialize ModulinoBuzzer instance on Wire1.
  Wire1.begin();
  Wire1.setClock(BUZZER_I2C_HZ);
}

void playBuzzerCueForTransition(FsmState prevState, FsmState nextState) {
  if (prevState == nextState) {
    return;
  }
  // STAGE 2 TODO: Trigger non-blocking Modulino Buzzer tones over Wire1:
  //   - -> SAFE:         short low disarm chirp
  //   - -> ARMED_SEARCH: dual ready chirp (or fault double-beep if watchdog tripped)
  //   - -> TRACKING:     brief target-acquired tone
  //   - -> LOCKED:       distinct lock-on tone
}

// -----------------------------------------------------------------------------
// Communication Ingestion & 250 ms Watchdog
// -----------------------------------------------------------------------------
void pollMpuBridge(uint32_t nowMs) {
  // STAGE 1/4 NOTE: Replace `Serial` with the UNO Q internal MPU<->MCU bridge stream
  // (e.g., Serial1 / RPC transport) once Stage 1 bring-up selects the exact link.
  TrackCommand cmd;
  while (Serial.available() > 0) {
    const uint8_t rxByte = static_cast<uint8_t>(Serial.read());
    if (gParser.feed(rxByte, cmd)) {
      // Require advancing seq_id so frozen/replayed frames cannot defeat the watchdog
      const bool seqAdvanced = (!gHasSeenPacket) || (cmd.seqId != gLastAcceptedSeq);
      if (seqAdvanced) {
        gHasSeenPacket   = true;
        gLastAcceptedSeq = cmd.seqId;
        gLastValidRxMs   = nowMs;
        gStatus.lastSeqId   = cmd.seqId;
        gStatus.errX        = cmd.errX;
        gStatus.errY        = cmd.errY;
        gStatus.targetValid = cmd.targetValid;

        if (cmd.flags & FLAG_REQUEST_HOME) {
          gPanPid.reset();
          gTiltPid.reset();
          applyServoAngles(PAN_CENTER_DEG, TILT_CENTER_DEG);
        }
      }
    }
  }

  gStatus.watchdogAlive = gHasSeenPacket && ((nowMs - gLastValidRxMs) <= WATCHDOG_TIMEOUT_MS);
  if (!gStatus.watchdogAlive) {
    gStatus.targetValid = false;
  }
}

// -----------------------------------------------------------------------------
// Safety FSM & 2-Axis PID Step
// -----------------------------------------------------------------------------
void stepFsmAndControl(uint32_t nowMs, float dtSec) {
  const FsmState prevState = gStatus.state;
  gStatus.armSwitchArmed   = readArmSwitchArmed();

  // Highest-priority safety rule: physical disarm always forces SAFE immediately.
  if (!gStatus.armSwitchArmed) {
    gStatus.state = FsmState::SAFE;
    gInLockBand = false;
    gPanPid.reset();
    gTiltPid.reset();
    setLaserGate(false);
    applyServoAngles(PAN_CENTER_DEG, TILT_CENTER_DEG);
    playBuzzerCueForTransition(prevState, gStatus.state);
    return;
  }

  // Armed transitions
  switch (gStatus.state) {
    case FsmState::SAFE:
      gStatus.state = FsmState::ARMED_SEARCH;
      gInLockBand = false;
      gPanPid.reset();
      gTiltPid.reset();
      break;

    case FsmState::ARMED_SEARCH:
      if (gStatus.watchdogAlive && gStatus.targetValid) {
        gStatus.state = FsmState::TRACKING;
        gInLockBand = false;
        gPanPid.reset();
        gTiltPid.reset();
      }
      break;

    case FsmState::TRACKING:
      if (!gStatus.watchdogAlive || !gStatus.targetValid) {
        gStatus.state = FsmState::ARMED_SEARCH;
        gInLockBand = false;
        gPanPid.reset();
        gTiltPid.reset();
      } else {
        const bool withinLockBand = (fabsf(gStatus.errX) <= LOCK_ENTER_ERR_NORM) &&
                                    (fabsf(gStatus.errY) <= LOCK_ENTER_ERR_NORM);
        if (withinLockBand) {
          if (!gInLockBand) {
            gInLockBand = true;
            gLockBandStartMs = nowMs;
          } else if ((nowMs - gLockBandStartMs) >= LOCK_DWELL_MS) {
            gStatus.state = FsmState::LOCKED;
          }
        } else {
          gInLockBand = false;
        }
      }
      break;

    case FsmState::LOCKED:
      if (!gStatus.watchdogAlive || !gStatus.targetValid) {
        gStatus.state = FsmState::ARMED_SEARCH;
        gInLockBand = false;
        gPanPid.reset();
        gTiltPid.reset();
      } else if ((fabsf(gStatus.errX) > LOCK_EXIT_ERR_NORM) ||
                 (fabsf(gStatus.errY) > LOCK_EXIT_ERR_NORM)) {
        gStatus.state = FsmState::TRACKING;
        gInLockBand = false;
      }
      break;
  }

  // State outputs
  if (gStatus.state == FsmState::TRACKING || gStatus.state == FsmState::LOCKED) {
    const float panDeltaDeg  = PAN_ERROR_SIGN * gPanPid.update(gStatus.errX, dtSec);
    const float tiltDeltaDeg = TILT_ERROR_SIGN * gTiltPid.update(gStatus.errY, dtSec);
    applyServoAngles(gStatus.panDeg + panDeltaDeg, gStatus.tiltDeg + tiltDeltaDeg);
  }

  setLaserGate(gStatus.state == FsmState::LOCKED);
  playBuzzerCueForTransition(prevState, gStatus.state);
}

void emitBenchTelemetry(uint32_t nowMs) {
  if ((nowMs - gLastTelemetryMs) < TELEMETRY_PERIOD_MS) {
    return;
  }
  gLastTelemetryMs = nowMs;

  // CSV format compatible with scripts/plot_step_response.py:
  // time_ms,seq_id,fsm_state,armed,wdog_ok,target_valid,err_x,err_y,pan_deg,tilt_deg,laser_on
  Serial.print(nowMs);
  Serial.print(',');
  Serial.print(gStatus.lastSeqId);
  Serial.print(',');
  Serial.print(fsmStateName(gStatus.state));
  Serial.print(',');
  Serial.print(gStatus.armSwitchArmed ? 1 : 0);
  Serial.print(',');
  Serial.print(gStatus.watchdogAlive ? 1 : 0);
  Serial.print(',');
  Serial.print(gStatus.targetValid ? 1 : 0);
  Serial.print(',');
  Serial.print(gStatus.errX, 4);
  Serial.print(',');
  Serial.print(gStatus.errY, 4);
  Serial.print(',');
  Serial.print(gStatus.panDeg, 2);
  Serial.print(',');
  Serial.print(gStatus.tiltDeg, 2);
  Serial.print(',');
  Serial.println(gStatus.laserEnabled ? 1 : 0);
}

}  // namespace

// =============================================================================
// Arduino Entrypoints
// =============================================================================
void setup() {
  // 1. Force laser MOSFET gate LOW immediately on boot (defense-in-depth with 10k pull-down)
  pinMode(PIN_LASER_GATE, OUTPUT);
  digitalWrite(PIN_LASER_GATE, LOW);

  // 2. Configure hardware arming switch sense with internal 3.3V pull-up
  pinMode(PIN_ARM_SWITCH, INPUT_PULLUP);

  // 3. Initialize 50 Hz hardware-timer PWM (Stage 2) and park servos at center
  initServoPwm50Hz();
  applyServoAngles(PAN_CENTER_DEG, TILT_CENTER_DEG);

  // 4. Initialize Qwiic Modulino Buzzer (Wire1 / I2C4)
  initBuzzerQwiic();

  // 5. Bring up MPU<->MCU link
  Serial.begin(BRIDGE_BAUD_RATE);
  gLastControlMs = millis();
  gLastTelemetryMs = gLastControlMs;
}

void loop() {
  const uint32_t nowMs = millis();

  // Continuously ingest incoming MPU frames so watchdog latency stays minimal
  pollMpuBridge(nowMs);

  // Fixed-rate 50 Hz control loop (20 ms period)
  const uint32_t elapsedMs = nowMs - gLastControlMs;
  if (elapsedMs >= CONTROL_PERIOD_MS) {
    gLastControlMs = nowMs;
    const float dtSec = static_cast<float>(elapsedMs) / 1000.0f;
    stepFsmAndControl(nowMs, dtSec);
    emitBenchTelemetry(nowMs);
  }
}
