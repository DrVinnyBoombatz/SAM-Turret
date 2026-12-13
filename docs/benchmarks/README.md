# Benchmarks & Step-Response Verification Log (Stage 4 / Stage 5)

This directory stores curated PID tuning notes, step-response plots, and quantitative latency/accuracy benchmarks generated during **Stage 4 (Integration & PID Tuning)** and **Stage 5 (Polish, Metrics & Portfolio)**.

> Raw ad-hoc CSV logs are ignored in `.gitignore` (`*.csv`). Use `scripts/plot_step_response.py` to generate clean plots and commit only final benchmark summaries and plots (or curated `sample_*.csv` datasets).

---

## 1. Planned Verification Tests

1. **Vision Pipeline Latency & Throughput (Stage 3):**
   - Measure camera capture + ArUco detection + error calculation frame time (`ms`) and sustained FPS on Arduino UNO Q Debian Linux MPU.
2. **Watchdog Trip Verification (Stage 2 & 4):**
   - Stop MPU transmission while turret is in `LOCKED`; measure time until `D7` drops `LOW` (target: `250 ms ± 20 ms`).
3. **Pan & Tilt Step Response (Stage 4 & 5):**
   - Introduce a known step displacement of the ArUco target (e.g., `20°` horizontal pan step, `15°` vertical tilt step).
   - Log timestamp, `err_x`, `err_y`, commanded `pan_deg`, `tilt_deg`, and `fsm_state` to CSV.
   - Run `python3 scripts/plot_step_response.py --input <run.csv> --output docs/benchmarks/pan_step_v1.png`.

---

## 2. Quantitative Metrics Table (To Be Populated in Stage 4–5)

| Metric | Target (Stage 0 Spec) | Pan Measured | Tilt Measured | Notes |
| :--- | :---: | :---: | :---: | :--- |
| Vision Loop Rate | ≥ 30 FPS | *TBD* | *TBD* | Stage 3 |
| End-to-End Tracking Latency | < 80 ms | *TBD* | *TBD* | Stage 4 |
| Watchdog Fault Cutoff Time | 250 ms ± 20 ms | *TBD* | *TBD* | Stage 2 |
| Rise Time (10% → 90%) | < 0.35 s | *TBD* | *TBD* | Stage 4/5 |
| Overshoot | < 15% | *TBD* | *TBD* | Stage 4/5 |
| Settling Time (±5% band) | < 0.60 s | *TBD* | *TBD* | Stage 4/5 |
| Steady-State Normalized Error | < 0.03 | *TBD* | *TBD* | Stage 4/5 |

---

## 3. PID Tuning Log

| Date | Run ID | Axis | `Kp` | `Ki` | `Kd` | Behavior / Observations |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| *YYYY-MM-DD* | `run_001` | Pan | *TBD* | *TBD* | *TBD* | Initial P-only baseline |
| *YYYY-MM-DD* | `run_002` | Tilt | *TBD* | *TBD* | *TBD* | Initial P-only baseline |
