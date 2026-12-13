#pragma once

#include <stddef.h>
#include <stdint.h>

namespace turret {

// Matches docs/pinout-icd.md & mpu_linux/src/sam_turret_mpu/bridge.py
constexpr uint8_t  FRAME_SYNC0        = 0xAA;
constexpr uint8_t  FRAME_SYNC1        = 0x55;
constexpr uint8_t  MSG_TRACK_CMD      = 0x01;
constexpr size_t   TRACK_FRAME_BYTES  = 13;

constexpr uint8_t  FLAG_REQUEST_HOME  = 0x01;

struct TrackCommand {
  uint16_t seqId        = 0;
  float    errX         = 0.0f;  // Normalized [-1.0, +1.0], + = target right
  float    errY         = 0.0f;  // Normalized [-1.0, +1.0], + = target down
  bool     targetValid  = false;
  uint8_t  flags        = 0;
};

// CRC-8/SMBUS (poly 0x07, init 0x00, no reflection, xorout 0x00)
inline uint8_t computeCrc8(const uint8_t* data, size_t len) {
  uint8_t crc = 0x00;
  for (size_t i = 0; i < len; ++i) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; ++bit) {
      if (crc & 0x80) {
        crc = static_cast<uint8_t>((crc << 1) ^ 0x07);
      } else {
        crc = static_cast<uint8_t>(crc << 1);
      }
    }
  }
  return crc;
}

class FrameParser {
 public:
  void reset() { idx_ = 0; }

  // Feed one incoming byte; returns true and populates `out` when a valid frame completes.
  bool feed(uint8_t byte, TrackCommand& out) {
    if (idx_ == 0) {
      if (byte == FRAME_SYNC0) {
        buf_[idx_++] = byte;
      }
      return false;
    }

    if (idx_ == 1) {
      if (byte == FRAME_SYNC1) {
        buf_[idx_++] = byte;
      } else {
        idx_ = (byte == FRAME_SYNC0) ? 1 : 0;
      }
      return false;
    }

    buf_[idx_++] = byte;
    if (idx_ < TRACK_FRAME_BYTES) {
      return false;
    }

    idx_ = 0;

    if (buf_[2] != MSG_TRACK_CMD) {
      ++badFrames_;
      return false;
    }

    const uint8_t expectedCrc = computeCrc8(&buf_[2], 10);  // bytes [2..11]
    if (buf_[12] != expectedCrc) {
      ++badFrames_;
      return false;
    }

    const uint16_t seqId = static_cast<uint16_t>(buf_[3]) |
                           (static_cast<uint16_t>(buf_[4]) << 8);
    const int16_t errXMilli = static_cast<int16_t>(
        static_cast<uint16_t>(buf_[5]) | (static_cast<uint16_t>(buf_[6]) << 8));
    const int16_t errYMilli = static_cast<int16_t>(
        static_cast<uint16_t>(buf_[7]) | (static_cast<uint16_t>(buf_[8]) << 8));

    out.seqId       = seqId;
    out.errX        = clampNorm(static_cast<float>(errXMilli) / 1000.0f);
    out.errY        = clampNorm(static_cast<float>(errYMilli) / 1000.0f);
    out.targetValid = (buf_[9] != 0);
    out.flags       = buf_[10];
    ++goodFrames_;
    return true;
  }

  uint32_t goodFrames() const { return goodFrames_; }
  uint32_t badFrames() const { return badFrames_; }

 private:
  static float clampNorm(float v) {
    if (v > 1.0f) return 1.0f;
    if (v < -1.0f) return -1.0f;
    return v;
  }

  uint8_t  buf_[TRACK_FRAME_BYTES] = {};
  size_t   idx_                    = 0;
  uint32_t goodFrames_             = 0;
  uint32_t badFrames_              = 0;
};

}  // namespace turret
