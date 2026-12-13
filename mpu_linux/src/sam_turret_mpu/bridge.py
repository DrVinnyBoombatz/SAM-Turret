"""30 Hz MPU->MCU framed binary packet encoder and serial bridge transmitter.

Packet layout matches docs/pinout-icd.md and mcu_stm32/sam_turret_mcu/protocol.h:
    Offset  Size  Field         Type
    0       1     sync0         uint8  (0xAA)
    1       1     sync1         uint8  (0x55)
    2       1     msg_type      uint8  (0x01)
    3       2     seq_id        uint16 (little-endian, monotonic)
    5       2     err_x_milli   int16  (-1000..+1000)
    7       2     err_y_milli   int16  (-1000..+1000)
    9       1     target_valid  uint8  (0 or 1)
    10      1     flags         uint8
    11      1     reserved      uint8  (0x00)
    12      1     crc8          uint8  (CRC-8/SMBUS poly 0x07 over bytes [2..11])
"""

from __future__ import annotations

import struct
from typing import Optional

from .config import BridgeConfig

FRAME_SYNC0 = 0xAA
FRAME_SYNC1 = 0x55
MSG_TRACK_CMD = 0x01
FLAG_REQUEST_HOME = 0x01

_PAYLOAD_STRUCT = struct.Struct("<B H h h B B B")


def compute_crc8(data: bytes) -> int:
    """CRC-8/SMBUS (poly 0x07, init 0x00, no reflection, xorout 0x00)."""
    crc = 0x00
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def encode_track_frame(
    seq_id: int,
    err_x: float,
    err_y: float,
    target_valid: bool,
    flags: int = 0,
) -> bytes:
    """Serialize a 13-byte tracking command frame with CRC-8."""
    err_x_milli = int(round(max(-1.0, min(1.0, err_x)) * 1000.0))
    err_y_milli = int(round(max(-1.0, min(1.0, err_y)) * 1000.0))
    payload = _PAYLOAD_STRUCT.pack(
        MSG_TRACK_CMD,
        seq_id & 0xFFFF,
        err_x_milli,
        err_y_milli,
        1 if target_valid else 0,
        flags & 0xFF,
        0x00,
    )
    crc = compute_crc8(payload)
    return bytes((FRAME_SYNC0, FRAME_SYNC1)) + payload + bytes((crc,))


class McuBridge:
    """Manages the MPU->MCU serial/bridge link with monotonic seq_id tracking."""

    def __init__(self, cfg: BridgeConfig) -> None:
        self._cfg = cfg
        self._seq_id: int = 0
        self._serial: Optional[object] = None

    @property
    def seq_id(self) -> int:
        return self._seq_id

    def open(self) -> None:
        if self._cfg.dry_run:
            return
        import serial  # Lazy import so dry-run works even before pyserial hardware setup

        self._serial = serial.Serial(
            port=self._cfg.port,
            baudrate=self._cfg.baud_rate,
            timeout=0.05,
            write_timeout=0.05,
        )

    def close(self) -> None:
        if self._serial is not None:
            self._serial.close()
            self._serial = None

    def send_tracking(
        self,
        err_x: float,
        err_y: float,
        target_valid: bool,
        flags: int = 0,
    ) -> tuple[int, bytes]:
        """Increment `seq_id`, pack the frame, and transmit to the STM32U585."""
        self._seq_id = (self._seq_id + 1) & 0xFFFF
        frame = encode_track_frame(
            seq_id=self._seq_id,
            err_x=err_x,
            err_y=err_y,
            target_valid=target_valid,
            flags=flags,
        )
        if self._serial is not None:
            self._serial.write(frame)
        return self._seq_id, frame
