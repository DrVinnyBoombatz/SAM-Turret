# Qualcomm Debian Linux MPU Vision & Telemetry (`mpu_linux/`)

Computer vision, normalized coordinate error calculation, 30 Hz MCU command bridge, and Wi-Fi telemetry HUD running on the **Arduino UNO Q Debian Linux MPU**.

## Architecture Role
- **Deterministic v1 Detection (`tracker.py`):** Uses OpenCV **ArUco / AprilTag** fiducial markers (`DICT_4X4_50` or `DICT_APRILTAG_36h11`) so target center coordinates `(cx, cy)` are crisp and repeatable during PID step-response tuning.
- **Coordinate Error Calculation:** Computes normalized error `(err_x, err_y) ∈ [-1.0, +1.0]` relative to optical center (plus optional bore-sight pixel offset).
- **30 Hz Framed Bridge (`bridge.py`):** Encodes 13-byte little-endian packets (`0xAA 0x55`, `msg_type`, `seq_id`, `err_x_milli`, `err_y_milli`, `target_valid`, `flags`, `reserved`, `crc8`) matching `mcu_stm32/sam_turret_mcu/protocol.h`.
- **Wi-Fi Telemetry HUD (`hud.py`):** Serves a lightweight MJPEG live video feed over HTTP (`:8080`) with crosshair, target bounding box, normalized error readout, `seq_id`, and FPS.

## Quickstart (Debian Linux MPU or Host Laptop)
```bash
cd mpu_linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Stage 3 bench test (dry-run without MCU, live HUD at http://<uno-q-ip>:8080)
PYTHONPATH=src python3 -m sam_turret_mpu.main --source 0 --target-id 42 --dry-run --hud

# Stage 4 closed-loop run with serial/bridge port & CSV telemetry logging
PYTHONPATH=src python3 -m sam_turret_mpu.main \
  --source 0 \
  --target-id 42 \
  --port /dev/ttyACM0 \
  --baud 115200 \
  --hud \
  --log logs/run_001.csv
```
