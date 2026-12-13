#!/usr/bin/env python3
"""Plot pan/tilt step-response telemetry CSV and report control-loop metrics (Stage 4/5)."""

from __future__ import annotations

import argparse
import csv
import pathlib

import matplotlib.pyplot as plt
import numpy as np


def load_csv(path: pathlib.Path) -> dict[str, np.ndarray]:
    times: list[float] = []
    err_x: list[float] = []
    err_y: list[float] = []
    pan_deg: list[float] = []
    tilt_deg: list[float] = []

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if "time_ms" in row and row["time_ms"]:
                times.append(float(row["time_ms"]) / 1000.0)
            else:
                times.append(float(row["time_s"]))
            err_x.append(float(row["err_x"]))
            err_y.append(float(row["err_y"]))
            pan_deg.append(float(row.get("pan_deg", 0.0)))
            tilt_deg.append(float(row.get("tilt_deg", 0.0)))

    t_arr = np.asarray(times, dtype=float)
    if t_arr.size > 0:
        t_arr = t_arr - t_arr[0]
    return {
        "t": t_arr,
        "err_x": np.asarray(err_x, dtype=float),
        "err_y": np.asarray(err_y, dtype=float),
        "pan_deg": np.asarray(pan_deg, dtype=float),
        "tilt_deg": np.asarray(tilt_deg, dtype=float),
    }


def summarize_error(t: np.ndarray, err: np.ndarray, settle_band: float = 0.05) -> dict[str, float]:
    if t.size == 0:
        return {"peak_abs": 0.0, "steady_state_abs": 0.0, "settling_time_s": 0.0}

    abs_err = np.abs(err)
    peak_abs = float(np.max(abs_err))
    tail_n = max(1, int(0.15 * abs_err.size))
    steady_state_abs = float(np.mean(abs_err[-tail_n:]))

    outside = np.where(abs_err > settle_band)[0]
    settling_time = float(t[outside[-1]]) if outside.size > 0 else 0.0
    return {
        "peak_abs": peak_abs,
        "steady_state_abs": steady_state_abs,
        "settling_time_s": settling_time,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze & plot SAM Turret step-response CSV")
    parser.add_argument("--input", type=pathlib.Path, required=True, help="Telemetry CSV path")
    parser.add_argument("--output", type=pathlib.Path, default=None, help="Save PNG plot path")
    parser.add_argument("--band", type=float, default=0.05, help="Settling band (normalized error)")
    args = parser.parse_args()

    data = load_csv(args.input)
    pan_stats = summarize_error(data["t"], data["err_x"], settle_band=args.band)
    tilt_stats = summarize_error(data["t"], data["err_y"], settle_band=args.band)

    print(f"File: {args.input}")
    print(
        f"Pan  (err_x): peak={pan_stats['peak_abs']:.3f}, "
        f"steady={pan_stats['steady_state_abs']:.3f}, "
        f"settle(±{args.band:.2f})={pan_stats['settling_time_s']:.3f}s"
    )
    print(
        f"Tilt (err_y): peak={tilt_stats['peak_abs']:.3f}, "
        f"steady={tilt_stats['steady_state_abs']:.3f}, "
        f"settle(±{args.band:.2f})={tilt_stats['settling_time_s']:.3f}s"
    )

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)

    ax1.plot(data["t"], data["err_x"], label="err_x (Pan)")
    ax1.plot(data["t"], data["err_y"], label="err_y (Tilt)")
    ax1.axhline(args.band, color="gray", linestyle="--", linewidth=0.8)
    ax1.axhline(-args.band, color="gray", linestyle="--", linewidth=0.8)
    ax1.set_ylabel("Normalized Error")
    ax1.set_title("Autonomous 2-Axis SAM Turret (v1) — Tracking Response")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    ax2.plot(data["t"], data["pan_deg"], label="Pan Command (deg)")
    ax2.plot(data["t"], data["tilt_deg"], label="Tilt Command (deg)")
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("Servo Angle (deg)")
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    fig.tight_layout()
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.output, dpi=150)
        print(f"Saved plot to {args.output}")
    else:
        plt.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
