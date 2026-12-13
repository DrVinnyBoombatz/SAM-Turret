"""Configuration dataclasses for the Linux MPU vision, bridge, and HUD pipeline."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CameraConfig:
    source: int | str = 0
    width: int = 640
    height: int = 480
    target_fps: float = 30.0
    # Optional camera-to-laser bore-sight pixel offset calibrated at bench range
    boresight_offset_x_px: float = 0.0
    boresight_offset_y_px: float = 0.0


@dataclass(frozen=True)
class TrackerConfig:
    # Supported presets: "DICT_4X4_50", "DICT_5X5_50", "DICT_APRILTAG_36h11"
    dictionary_name: str = "DICT_4X4_50"
    target_marker_id: int = 42
    # Deadband applied in normalized coordinates (0.0 disables deadband on MPU side)
    error_deadband: float = 0.0


@dataclass(frozen=True)
class BridgeConfig:
    port: str = "/dev/ttyACM0"
    baud_rate: int = 115200
    tx_rate_hz: float = 30.0
    dry_run: bool = True


@dataclass(frozen=True)
class HudConfig:
    enabled: bool = False
    host: str = "0.0.0.0"
    port: int = 8080
    jpeg_quality: int = 75
    lock_band_norm: float = 0.06
