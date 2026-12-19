import csv
import json
import os
import time
import urllib.request
from datetime import datetime

URL = "http://localhost:8080/telemetry"
LOG_DIR = os.path.expanduser("~/sam-turret/logs")
os.makedirs(LOG_DIR, exist_ok=True)

filename = os.path.join(LOG_DIR, f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
print(f"Logging telemetry to {filename} (Press Ctrl+C to stop)...")

t0 = time.time()
rows = 0

with open(filename, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["t_sec", "err_x", "err_y", "valid", "status", "fps", "seq_id"])
    try:
        while True:
            t_now = time.time() - t0
            with urllib.request.urlopen(URL, timeout=1.0) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            writer.writerow([
                f"{t_now:.3f}",
                d["err_x"],
                d["err_y"],
                d["valid"],
                d["status"],
                f"{d['fps']:.1f}",
                d["seq_id"],
            ])
            rows += 1
            time.sleep(1.0 / 30.0)
    except KeyboardInterrupt:
        print(f"\nSaved {rows} samples to {filename}")
