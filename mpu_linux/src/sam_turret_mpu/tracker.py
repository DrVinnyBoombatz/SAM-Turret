"""Deterministic ArUco / AprilTag target detector and normalized error calculator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from .config import CameraConfig, TrackerConfig


@dataclass(frozen=True)
class TrackingResult:
    """Output of a single frame's target detection and error calculation."""

    target_valid: bool
    err_x: float  # Normalized [-1.0, +1.0], + = target right of crosshair
    err_y: float  # Normalized [-1.0, +1.0], + = target below crosshair
    marker_id: Optional[int] = None
    center_px: Optional[tuple[float, float]] = None
    corners: Optional[np.ndarray] = None


def _resolve_aruco_dictionary(name: str) -> int:
    if not hasattr(cv2, "aruco"):
        raise RuntimeError(
            "cv2.aruco is unavailable. Install 'opencv-contrib-python' (not headless base opencv)."
        )
    if not hasattr(cv2.aruco, name):
        raise ValueError(f"Unsupported ArUco/AprilTag dictionary: {name}")
    return getattr(cv2.aruco, name)


class FiducialTracker:
    """Detects a configured ArUco or AprilTag ID and computes normalized (err_x, err_y)."""

    def __init__(self, tracker_cfg: TrackerConfig, camera_cfg: CameraConfig) -> None:
        self._tracker_cfg = tracker_cfg
        self._camera_cfg = camera_cfg

        dict_id = _resolve_aruco_dictionary(tracker_cfg.dictionary_name)
        self._dictionary = cv2.aruco.getPredefinedDictionary(dict_id)
        self._params = cv2.aruco.DetectorParameters()
        # OpenCV 4.7+ provides ArucoDetector; fall back cleanly on older builds
        self._detector = (
            cv2.aruco.ArucoDetector(self._dictionary, self._params)
            if hasattr(cv2.aruco, "ArucoDetector")
            else None
        )

    def process_frame(self, frame_bgr: np.ndarray) -> TrackingResult:
        """Detect target marker in `frame_bgr` and compute normalized error coordinates."""
        height, width = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

        if self._detector is not None:
            corners_list, ids, _ = self._detector.detectMarkers(gray)
        else:
            corners_list, ids, _ = cv2.aruco.detectMarkers(
                gray, self._dictionary, parameters=self._params
            )

        if ids is None or len(ids) == 0:
            return TrackingResult(target_valid=False, err_x=0.0, err_y=0.0)

        target_id = self._tracker_cfg.target_marker_id
        for marker_corners, raw_id in zip(corners_list, ids.flatten()):
            if int(raw_id) != target_id:
                continue

            pts = marker_corners.reshape((4, 2))
            cx = float(np.mean(pts[:, 0]))
            cy = float(np.mean(pts[:, 1]))

            aim_x = (width * 0.5) + self._camera_cfg.boresight_offset_x_px
            aim_y = (height * 0.5) + self._camera_cfg.boresight_offset_y_px

            err_x = float(np.clip((cx - aim_x) / (width * 0.5), -1.0, 1.0))
            err_y = float(np.clip((cy - aim_y) / (height * 0.5), -1.0, 1.0))

            if abs(err_x) < self._tracker_cfg.error_deadband:
                err_x = 0.0
            if abs(err_y) < self._tracker_cfg.error_deadband:
                err_y = 0.0

            return TrackingResult(
                target_valid=True,
                err_x=err_x,
                err_y=err_y,
                marker_id=target_id,
                center_px=(cx, cy),
                corners=pts,
            )

        return TrackingResult(target_valid=False, err_x=0.0, err_y=0.0)
