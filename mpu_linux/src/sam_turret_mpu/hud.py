"""Lightweight Wi-Fi MJPEG telemetry HUD server and OpenCV overlay renderer."""

from __future__ import annotations

import threading
import time
from typing import Iterator, Optional

import cv2
import numpy as np

from .config import HudConfig
from .tracker import TrackingResult


def render_hud_overlay(
    frame_bgr: np.ndarray,
    result: TrackingResult,
    seq_id: int,
    fps: float,
    lock_band_norm: float = 0.06,
) -> np.ndarray:
    """Draw targeting reticle, lock band, detected marker polygon, and telemetry text."""
    annotated = frame_bgr.copy()
    height, width = annotated.shape[:2]
    cx_aim = width // 2
    cy_aim = height // 2

    # Center crosshair
    reticle_color = (0, 255, 0) if result.target_valid else (0, 180, 255)
    cv2.line(annotated, (cx_aim - 18, cy_aim), (cx_aim + 18, cy_aim), reticle_color, 1)
    cv2.line(annotated, (cx_aim, cy_aim - 18), (cx_aim, cy_aim + 18), reticle_color, 1)

    # Lock-on tolerance box corresponding to LOCK_ENTER_ERR_NORM
    box_dx = int((width * 0.5) * lock_band_norm)
    box_dy = int((height * 0.5) * lock_band_norm)
    cv2.rectangle(
        annotated,
        (cx_aim - box_dx, cy_aim - box_dy),
        (cx_aim + box_dx, cy_aim + box_dy),
        (80, 220, 80),
        1,
    )

    # Detected marker overlay
    in_lock_band = (
        result.target_valid
        and abs(result.err_x) <= lock_band_norm
        and abs(result.err_y) <= lock_band_norm
    )
    if result.target_valid and result.corners is not None and result.center_px is not None:
        pts = result.corners.astype(np.int32)
        poly_color = (0, 0, 255) if in_lock_band else (0, 255, 0)
        cv2.polylines(annotated, [pts], isClosed=True, color=poly_color, thickness=2)
        tcx, tcy = int(round(result.center_px[0])), int(round(result.center_px[1]))
        cv2.circle(annotated, (tcx, tcy), 4, poly_color, -1)
        cv2.line(annotated, (cx_aim, cy_aim), (tcx, tcy), (255, 220, 0), 1)

    # Telemetry banner
    status_label = "IN_LOCK_BAND" if in_lock_band else ("TRACKING" if result.target_valid else "SEARCH")
    lines = [
        f"SAM TURRET v1 HUD | {status_label}",
        f"SEQ: {seq_id:05d} | FPS: {fps:5.1f}",
        f"ERR_X: {result.err_x:+.3f} | ERR_Y: {result.err_y:+.3f} | VALID: {int(result.target_valid)}",
    ]
    y = 24
    for text in lines:
        cv2.putText(
            annotated,
            text,
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            annotated,
            text,
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (235, 255, 235),
            1,
            cv2.LINE_AA,
        )
        y += 22

    return annotated


class TelemetryHudServer:
    """Background Flask MJPEG stream server for viewing live HUD over Wi-Fi."""

    def __init__(self, cfg: HudConfig) -> None:
        self._cfg = cfg
        self._lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._thread: Optional[threading.Thread] = None

    def update_frame(self, frame_bgr: np.ndarray) -> None:
        ok, encoded = cv2.imencode(
            ".jpg",
            frame_bgr,
            [int(cv2.IMWRITE_JPEG_QUALITY), self._cfg.jpeg_quality],
        )
        if ok:
            with self._lock:
                self._latest_jpeg = encoded.tobytes()

    def _mjpeg_generator(self) -> Iterator[bytes]:
        while True:
            with self._lock:
                frame = self._latest_jpeg
            if frame is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                )
            time.sleep(0.033)

    def start(self) -> None:
        if not self._cfg.enabled:
            return
        from flask import Flask, Response

        app = Flask(__name__)

        @app.route("/")
        def index() -> str:
            return (
                "<html><head><title>SAM Turret v1 HUD</title></head>"
                "<body style='background:#111;color:#eee;font-family:monospace;text-align:center'>"
                "<h3>Autonomous 2-Axis SAM Turret (v1) — Telemetry HUD</h3>"
                "<img src='/stream.mjpg' style='max-width:95%;border:1px solid #444'/>"
                "</body></html>"
            )

        @app.route("/stream.mjpg")
        def stream() -> Response:
            return Response(
                self._mjpeg_generator(),
                mimetype="multipart/x-mixed-replace; boundary=frame",
            )

        self._thread = threading.Thread(
            target=lambda: app.run(
                host=self._cfg.host,
                port=self._cfg.port,
                debug=False,
                use_reloader=False,
                threaded=True,
            ),
            daemon=True,
        )
        self._thread.start()
