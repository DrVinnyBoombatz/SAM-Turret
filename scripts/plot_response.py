import csv
import glob
import os
import sys
import matplotlib.pyplot as plt

LOG_DIR = os.path.expanduser("~/sam-turret/logs")

if len(sys.argv) > 1:
    csv_path = sys.argv[1]
else:
    files = sorted(glob.glob(os.path.join(LOG_DIR, "run_*.csv")))
    if not files:
        raise SystemExit("No CSV logs found in ~/sam-turret/logs/")
    csv_path = files[-1]

t, err_x, err_y = [], [], []
with open(csv_path, newline="") as f:
    for row in csv.DictReader(f):
        if int(row["valid"]) == 1:
            t.append(float(row["t_sec"]))
            err_x.append(int(row["err_x"]))
            err_y.append(int(row["err_y"]))

if not t:
    raise SystemExit("No valid target samples found in CSV.")

fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(9, 6))
fig.suptitle(f"SAM Turret v1 — Tracking Error Response ({os.path.basename(csv_path)})")

for ax, data, label, color in [
    (ax1, err_x, "Pan Error X (px)", "#58a6ff"),
    (ax2, err_y, "Tilt Error Y (px)", "#3fb950"),
]:
    ax.plot(t, data, color=color, linewidth=1.8, label=label)
    ax.axhspan(-15, 15, color="#f2cc60", alpha=0.2, label="±15 px Deadband")
    ax.axhline(0, color="#8b949e", linestyle="--", linewidth=0.8)
    ax.set_ylabel(label)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right")

ax2.set_xlabel("Time (s)")
plt.tight_layout()

out_png = csv_path.replace(".csv", ".png")
plt.savefig(out_png, dpi=150)
print(f"Saved plot to {out_png}")
plt.show()
