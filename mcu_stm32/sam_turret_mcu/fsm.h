#pragma once

#include <stdint.h>

namespace turret {

enum class FsmState : uint8_t {
  SAFE         = 0,  // Hardware disarmed (D8 HIGH): laser forced OFF, servos parked/centered
  ARMED_SEARCH = 1,  // Hardware armed (D8 LOW), waiting for valid target or live MPU heartbeat
  TRACKING     = 2,  // Active 2-axis PID tracking, laser OFF until error stays inside lock band
  LOCKED       = 3   // Target locked within dwell band & armed: laser gate D7 allowed HIGH
};

inline const char* fsmStateName(FsmState state) {
  switch (state) {
    case FsmState::SAFE:         return "SAFE";
    case FsmState::ARMED_SEARCH: return "ARMED_SEARCH";
    case FsmState::TRACKING:     return "TRACKING";
    case FsmState::LOCKED:       return "LOCKED";
    default:                     return "UNKNOWN";
  }
}

struct SystemStatus {
  FsmState state          = FsmState::SAFE;
  bool     armSwitchArmed = false;
  bool     watchdogAlive  = false;
  bool     targetValid    = false;
  bool     laserEnabled   = false;
  uint16_t lastSeqId      = 0;
  float    errX           = 0.0f;
  float    errY           = 0.0f;
  float    panDeg         = 90.0f;
  float    tiltDeg        = 90.0f;
};

}  // namespace turret
