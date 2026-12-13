"""Main entrypoint for the Linux MPU OpenCV target-tracking and telemetry pipeline."""

from __future__ import annotations

import argparse
import csv
import pathlib
import time
from typing import Optional

import cv2

from .bridge import McuBridge
from .config import BridgeConfig, CameraConfig, HudConfig, TrackerConfig
from .hud import TelemetryHudServer, render_hud_overlay
from .tracker import FiducialTracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Autonomous 2-Axis SAM Turret (v1) — Linux MPU Vision & Telemetry"
    )
    parser.add_argument("--source", default="0", help="Camera index (e.g. 0) or video path")
    parser.add_argument("--width", type=int, default=640, help="Capture width in pixels")
    parser.add_argument("--height", type=int, default=480, help="Capture height in pixels")
    parser.add_argument(
        "--dict",
        dest="dictionary_name",
        default="DICT_4X4_50",
        help="OpenCV ArUco/AprilTag dictionary (e.g. DICT_4X4_50, DICT_APRILTAG_36h11)",
    )
    parser.add_argument("--target-id", type=int, default=42, help="Target fiducial marker ID")
    parser.add_argument("--port", default="/dev/ttyACM0", help="MPU->MCU serial/bridge device")
    parser.add_argument("--baud", type=int, default=115200, help="Bridge baud rate")
    parser.add_argument("--tx-hz", type=float, default=30.0, help="Nominal TX cadence (Hz)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not open MCU serial port (bench vision/HUD test mode)",
    )
    parser.add_argument("--hud", action="store_true", help="Enable Wi-Fi MJPEG HUD server")
    parser.add_argument("--hud-port", type=int, default=8080, help="HTTP port for Wi-Fi HUD")
    parser.add_argument("--log", type=pathlib.Path, default=None, help="Optional CSV log output path")
    return parser.parse_args()


def _parse_video_source(raw: str) -> int | str:
    return int(raw) if raw.isdigit() else raw


def main() -> int:
    args = parse_args()

    cam_cfg = CameraConfig(
        source=_parse_video_source(args.source),
        width=args.width,
        height=args.height,
        target_fps=args.tx_hz,
    )
    tracker_cfg = TrackerConfig(
        dictionary_name=args.dictionary_name,
        target_marker_id=args.target_id,
    )
    bridge_cfg = BridgeConfig(
        port=args.port,
        baud_rate=args.baud,
        tx_rate_hz=args.tx_hz,
        dry_run=args.dry_run,
    )
    hud_cfg = HudConfig(enabled=args.hud, port=args.hud_port)

    tracker = FiducialTracker(tracker_cfg=tracker_cfg, camera_cfg=cam_cfg)
    bridge = McuBridge(cfg=bridge_cfg)
    hud = TelemetryHudServer(cfg=hud_cfg)

    cap = cv2.VideoCapture(cam_cfg.source)
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video source: {cam_cfg.source}")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam_cfg.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg.height)
    cap.set(cv2.CAP_PROP_FPS, cam_cfg.target_fps)

    csv_file = None
    csv_writer: Optional[csv.writer] = None
    if args.log is not None:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        csv_file = args.log.open("w", newline="", encoding="utf-8")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["time_s", "seq_id", "target_valid", "err_x", "err_y", "fps"])

    bridge.open()
    hud.start()
    if hud_cfg.enabled:
        print(f"[HUD] Streaming MJPEG telemetry on http://{hud_cfg.host}:{hud_cfg.port}/")

    tx_period = 1.0 / max(1.0, bridge_cfg.tx_rate_hz)
    last_tx = 0.0
    t_start = time.monotonic()
    prev_loop = t_start
    fps_ema = bridge_cfg.tx_rate_hz

    print(
        f"[MPU] Started tracker (dict={tracker_cfg.dictionary_name}, "
        f"target_id={tracker_cfg.target_marker_id}, dry_run={bridge_cfg.dry_run})"
    )

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("[MPU] Camera frame grab failed; exiting.")
                break

            now = time.monotonic()
            dt = max(1e-4, now - prev_loop)
            prev_loop = now
            fps_ema = 0.9 * fps_ema + 0.1 * (1.0 / dt)

            result = tracker.process_frame(frame)

            seq_id = bridge.seq_id
            if (now - last_tx) >= tx_period:
                last_tx = now
                seq_id, _ = bridge.send_tracking(
                    err_x=result.err_x,
                    err_y=result.err_y,
                    target_valid=result.target_valid,
                )
                if csv_writer is not None:
                    csv_writer.writerow(
                        [
                            f"{now - t_start:.4f}",
                            seq_id,
                            int(result.target_valid),
                            f"{result.err_x:.4f}",
                            f"{result.err_y:.4f}",
                            f"{fps_ema:.2f}",
                        ]
                    )

            if hud_cfg.enabled:
                annotated = render_hud_overlay(
                    frame_bgr=frame,
                    result=result,
                    seq_id=seq_id,
                    fps=fps_ema,
                    lock_band_norm=hud_cfg.lock_band_norm,
                )
                hud.update_frame(annotated)
    except KeyboardInterrupt:
        print("\n[MPU] Shutdown requested via Ctrl+C.")
    finally:
        cap.release()
        bridge.close()
        if csv_file is not None:
            csv_file.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
