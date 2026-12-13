#pragma once

#include <stdint.h>

namespace turret {

// =============================================================================
// STM32U585 Pin Assignments (Arduino UNO Q)
// Electrical rules: 3.3V logic, 20 mA max per GPIO.
// NEVER apply 5V to non-5V-tolerant pins: A0, A1, D3.
// =============================================================================
constexpr uint8_t PIN_PAN_PWM    = 5;  // D5: 50 Hz hardware-timer PWM (NOT analogWrite 500 Hz)
constexpr uint8_t PIN_TILT_PWM   = 6;  // D6: 50 Hz hardware-timer PWM (NOT analogWrite 500 Hz)
constexpr uint8_t PIN_LASER_GATE = 7;  // D7: 2N7000 gate via 220R series + 10k pull-down
constexpr uint8_t PIN_ARM_SWITCH = 8;  // D8: DPDT Pole 2 to GND (INPUT_PULLUP: LOW = ARMED)

// Qwiic I2C bus for Arduino Modulino Buzzer uses Wire1 (I2C4 on UNO Q)
constexpr uint32_t BUZZER_I2C_HZ = 100000;

// =============================================================================
// Timing & Watchdog Parameters
// =============================================================================
constexpr uint32_t CONTROL_LOOP_HZ      = 50;
constexpr uint32_t CONTROL_PERIOD_MS    = 1000 / CONTROL_LOOP_HZ;  // 20 ms
constexpr uint32_t WATCHDOG_TIMEOUT_MS  = 250;                     // Drop tracking/lock if silent
constexpr uint32_t BRIDGE_BAUD_RATE     = 115200;
constexpr uint32_t TELEMETRY_PERIOD_MS  = 50;                      // 20 Hz bench CSV telemetry

// =============================================================================
// 50 Hz Servo PWM Bounds & Mechanical Travel Limits
// Calibrate hard stops during Stage 2 before enabling closed-loop PID!
// =============================================================================
constexpr uint32_t SERVO_PWM_FREQ_HZ    = 50;
constexpr uint32_t SERVO_PWM_PERIOD_US  = 20000;
constexpr uint16_t SERVO_MIN_PULSE_US   = 1000;
constexpr uint16_t SERVO_MAX_PULSE_US   = 2000;
constexpr float    SERVO_MIN_DEG        = 0.0f;
constexpr float    SERVO_MAX_DEG        = 180.0f;

constexpr float PAN_CENTER_DEG          = 90.0f;
constexpr float PAN_MIN_LIMIT_DEG       = 20.0f;   // Inset 5-10 deg inside mechanical stop
constexpr float PAN_MAX_LIMIT_DEG       = 160.0f;

constexpr float TILT_CENTER_DEG         = 90.0f;
constexpr float TILT_MIN_LIMIT_DEG      = 50.0f;   // Inset 5-10 deg inside mechanical stop
constexpr float TILT_MAX_LIMIT_DEG      = 130.0f;

// Direction signs (+1.0f or -1.0f) — verify in Stage 2/4 to prevent positive feedback
constexpr float PAN_ERROR_SIGN          = -1.0f;
constexpr float TILT_ERROR_SIGN         = -1.0f;

// Maximum servo slew per 20 ms control tick (deg/tick) to limit mechanical shock & current spikes
constexpr float MAX_SLEW_DEG_PER_TICK   = 4.0f;

// =============================================================================
// Initial 2-Axis PID Gains (Conservative Stage 4 Starting Point)
// Input: normalized pixel error [-1.0, +1.0]
// Output: incremental angular command delta (degrees per tick)
// =============================================================================
constexpr float PAN_KP                  = 6.0f;
constexpr float PAN_KI                  = 0.0f;
constexpr float PAN_KD                  = 0.25f;

constexpr float TILT_KP                 = 5.0f;
constexpr float TILT_KI                 = 0.0f;
constexpr float TILT_KD                 = 0.20f;

constexpr float PID_INTEGRAL_LIMIT      = 2.0f;

// =============================================================================
// Target Lock-On Hysteresis Thresholds
// =============================================================================
constexpr float    LOCK_ENTER_ERR_NORM  = 0.06f;   // |err_x| and |err_y| <= 0.06
constexpr float    LOCK_EXIT_ERR_NORM   = 0.10f;   // |err_x| or  |err_y| >  0.10
constexpr uint32_t LOCK_DWELL_MS        = 300;     // Continuous dwell required to enter LOCKED

}  // namespace turret
