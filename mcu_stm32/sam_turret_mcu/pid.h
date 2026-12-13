#pragma once

namespace turret {

class PidController {
 public:
  PidController(float kp, float ki, float kd, float integralLimit, float outputLimit)
      : kp_(kp),
        ki_(ki),
        kd_(kd),
        integralLimit_(integralLimit),
        outputLimit_(outputLimit) {}

  void reset() {
    integral_ = 0.0f;
    prevError_ = 0.0f;
    hasPrev_ = false;
  }

  void setGains(float kp, float ki, float kd) {
    kp_ = kp;
    ki_ = ki;
    kd_ = kd;
  }

  float update(float error, float dtSec) {
    if (dtSec <= 0.0f) {
      return 0.0f;
    }

    // Proportional term
    const float pTerm = kp_ * error;

    // Integral term with symmetric anti-windup clamping
    integral_ += error * dtSec;
    if (integral_ > integralLimit_) {
      integral_ = integralLimit_;
    } else if (integral_ < -integralLimit_) {
      integral_ = -integralLimit_;
    }
    const float iTerm = ki_ * integral_;

    // Derivative term (suppressed on first tick after reset to avoid derivative kick)
    float dTerm = 0.0f;
    if (hasPrev_) {
      dTerm = kd_ * ((error - prevError_) / dtSec);
    }
    prevError_ = error;
    hasPrev_ = true;

    // Total output clamped to per-tick slew budget
    float output = pTerm + iTerm + dTerm;
    if (output > outputLimit_) {
      output = outputLimit_;
    } else if (output < -outputLimit_) {
      output = -outputLimit_;
    }
    return output;
  }

 private:
  float kp_;
  float ki_;
  float kd_;
  float integralLimit_;
  float outputLimit_;

  float integral_  = 0.0f;
  float prevError_ = 0.0f;
  bool  hasPrev_   = false;
};

}  // namespace turret
