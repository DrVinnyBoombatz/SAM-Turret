#!/usr/bin/env python3
"""Generate a printable ArUco / AprilTag marker image for deterministic Stage 3-5 testing."""

from __future__ import annotations

import argparse
import pathlib

import cv2
import numpy as np


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate printable ArUco/AprilTag test target")
    parser.add_argument("--dict", dest="dictionary_name", default="DICT_4X4_50")
    parser.add_argument("--id", dest="marker_id", type=int, default=42)
    parser.add_argument("--size", type=int, default=600, help="Marker square size in pixels")
    parser.add_argument("--border", type=int, default=80, help="White quiet-zone margin in pixels")
    parser.add_argument("--output", type=pathlib.Path, default=pathlib.Path("aruco_id42.png"))
    args = parser.parse_args()

    if not hasattr(cv2, "aruco"):
        raise RuntimeError("cv2.aruco unavailable. Install opencv-contrib-python.")

    dict_id = getattr(cv2.aruco, args.dictionary_name)
    dictionary = cv2.aruco.getPredefinedDictionary(dict_id)
    marker = cv2.aruco.generateImageMarker(dictionary, args.marker_id, args.size)

    canvas = np.full(
        (args.size + 2 * args.border, args.size + 2 * args.border),
        255,
        dtype=np.uint8,
    )
    canvas[args.border : args.border + args.size, args.border : args.border + args.size] = marker

    cv2.putText(
        canvas,
        f"SAM Turret v1 | {args.dictionary_name} ID={args.marker_id}",
        (args.border, args.size + args.border + int(args.border * 0.6)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        0,
        2,
        cv2.LINE_AA,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.output), canvas)
    print(f"Wrote printable marker to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
