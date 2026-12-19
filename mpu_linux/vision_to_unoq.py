import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

UDP_PORT = 5005
HTTP_PORT = 8080
DEADBAND_PX = 15

state_lock = threading.Lock()
latest_jpeg = None
telemetry = {
    "status": "NO TARGET",
    "marker_id": None,
    "err_x": 0,
    "err_y": 0,
    "valid": 0,
    "seq_id": 0,
    "fps": 0.0,
    "unoq_link": "WAITING",
}

HUD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SAM Turret v1 — Telemetry HUD</title>
<style>
  body { margin: 0; background: #0d1117; color: #e6edf3; font-family: monospace; display: flex; flex-direction: column; align-items: center; padding: 16px; }
  h2 { margin: 0 0 12px; letter-spacing: 1px; color: #58a6ff; }
  .wrap { display: flex; flex-wrap: wrap; gap: 16px; justify-content: center; max-width: 1000px; width: 100%; }
  .video-box { border: 2px solid #30363d; border-radius: 8px; overflow: hidden; background: #000; }
  .video-box img { display: block; width: 640px; max-width: 100%; height: auto; }
  .panel { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 16px; min-width: 240px; flex: 1; }
  .row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #21262d; font-size: 15px; }
  .row:last-child { border-bottom: none; }
  .label { color: #8b949e; }
  .val { font-weight: bold; }
  .badge { padding: 3px 8px; border-radius: 4px; font-weight: bold; }
  .st-none { background: #9e6a03; color: #fff; }
  .st-track { background: #238636; color: #fff; }
  .st-lock { background: #da3633; color: #fff; }
</style>
</head>
<body>
  <h2>SAM TURRET v1 // VISION TELEMETRY HUD</h2>
  <div class="wrap">
    <div class="video-box">
      <img src="/video_feed" alt="Live Camera Feed">
    </div>
    <div class="panel">
      <div class="row"><span class="label">STATUS</span><span id="status" class="badge st-none">NO TARGET</span></div>
      <div class="row"><span class="label">MARKER ID</span><span id="marker_id" class="val">--</span></div>
      <div class="row"><span class="label">ERR X (px)</span><span id="err_x" class="val">0</span></div>
      <div class="row"><span class="label">ERR Y (px)</span><span id="err_y" class="val">0</span></div>
      <div class="row"><span class="label">FPS</span><span id="fps" class="val">0.0</span></div>
      <div class="row"><span class="label">UNO Q UDP</span><span id="unoq_link" class="val">WAITING</span></div>
      <div class="row"><span class="label">SEQ ID</span><span id="seq_id" class="val">0</span></div>
    </div>
  </div>
<script>
async function poll() {
  try {
    const r = await fetch('/telemetry');
    const d = await r.json();
    const st = document.getElementById('status');
    st.textContent = d.status;
    st.className = 'badge ' + (d.status === 'IN DEADBAND' ? 'st-lock' : d.status === 'TRACKING' ? 'st-track' : 'st-none');
    document.getElementById('marker_id').textContent = d.marker_id === null ? '--' : d.marker_id;
    document.getElementById('err_x').textContent = (d.err_x >= 0 ? '+' : '') + d.err_x;
    document.getElementById('err_y').textContent = (d.err_y >= 0 ? '+' : '') + d.err_y;
    document.getElementById('fps').textContent = d.fps.toFixed(1);
    document.getElementById('unoq_link').textContent = d.unoq_link;
    document.getElementById('seq_id').textContent = d.seq_id;
  } catch (e) {}
}
setInterval(poll, 100);
</script>
</body>
</html>
"""


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class HUDHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return  # Keep terminal clean

    def do_GET(self):
        if self.path == "/":
            body = HUD_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/telemetry":
            with state_lock:
                body = json.dumps(telemetry).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/video_feed":
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                while True:
                    with state_lock:
                        jpg = latest_jpeg
                    if jpg is not None:
                        self.wfile.write(
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            b"Content-Length: " + str(len(jpg)).encode() + b"\r\n\r\n"
                            + jpg + b"\r\n"
                        )
                    time.sleep(0.033)
            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_error(404)


def main():
    global latest_jpeg

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", UDP_PORT))
    sock.setblocking(False)
    unoq_addr = None

    aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    detector = cv2.aruco.ArucoDetector(aruco_dict)

    cap = None
    for idx in [0, 1, 2]:
        test_cap = cv2.VideoCapture(idx)
        if test_cap.isOpened():
            ret, test_frame = test_cap.read()
            if ret and test_frame is not None:
                print(f"Camera {idx} ready.")
                cap = test_cap
                break
        test_cap.release()

    if cap is None:
        raise SystemExit("ERROR: No working webcam found on indices 0, 1, or 2.")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), HUDHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    local_ip = get_local_ip()
    print(f"Local HUD:   http://localhost:{HTTP_PORT}")
    print(f"Network HUD: http://{local_ip}:{HTTP_PORT}")
    print(f"Waiting for UNO Q UDP handshake on port {UDP_PORT}... (Press Ctrl+C to stop)")

    seq_id = 0
    prev_t = time.time()
    fps = 0.0

    try:
        while True:
            try:
                _, addr = sock.recvfrom(64)
                if unoq_addr != addr:
                    unoq_addr = addr
                    print(f"Connected to UNO Q at {unoq_addr}")
            except BlockingIOError:
                pass

            ret, frame = cap.read()
            if not ret or frame is None:
                break

            now = time.time()
            dt = now - prev_t
            prev_t = now
            if dt > 0:
                fps = 0.85 * fps + 0.15 * (1.0 / dt)

            h, w, _ = frame.shape
            cx, cy = w // 2, h // 2
            cv2.drawMarker(frame, (cx, cy), (255, 255, 0), cv2.MARKER_CROSS, 20, 2)
            cv2.rectangle(
                frame,
                (cx - DEADBAND_PX, cy - DEADBAND_PX),
                (cx + DEADBAND_PX, cy + DEADBAND_PX),
                (0, 255, 255),
                1,
            )

            corners, ids, _ = detector.detectMarkers(frame)
            if ids is not None and len(corners) > 0:
                cv2.aruco.drawDetectedMarkers(frame, corners, ids)
                pts = corners[0][0]
                tx, ty = int(np.mean(pts[:, 0])), int(np.mean(pts[:, 1]))
                err_x, err_y, valid = tx - cx, ty - cy, 1
                marker_id = int(ids.flatten()[0])
                in_deadband = abs(err_x) <= DEADBAND_PX and abs(err_y) <= DEADBAND_PX
                status = "IN DEADBAND" if in_deadband else "TRACKING"
                color = (0, 0, 255) if in_deadband else (0, 255, 0)

                cv2.line(frame, (cx, cy), (tx, ty), color, 2)
                cv2.circle(frame, (tx, ty), 6, color, -1)
                cv2.putText(
                    frame,
                    f"ID={marker_id} err=({err_x:+d},{err_y:+d}) {status}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    color,
                    2,
                )
            else:
                err_x, err_y, valid = 0, 0, 0
                marker_id = None
                status = "NO TARGET"
                cv2.putText(
                    frame,
                    "NO TARGET",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 165, 255),
                    2,
                )

            if unoq_addr is not None:
                seq_id = (seq_id + 1) % 65535
                sock.sendto(f"{err_x},{err_y},{valid},{seq_id}".encode(), unoq_addr)

            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            with state_lock:
                if ok:
                    latest_jpeg = buf.tobytes()
                telemetry.update(
                    {
                        "status": status,
                        "marker_id": marker_id,
                        "err_x": err_x,
                        "err_y": err_y,
                        "valid": valid,
                        "seq_id": seq_id,
                        "fps": fps,
                        "unoq_link": f"{unoq_addr[0]}:{unoq_addr[1]}" if unoq_addr else "WAITING",
                    }
                )
    except KeyboardInterrupt:
        print("\nStopping HUD & vision stream...")
    finally:
        server.shutdown()
        cap.release()


if __name__ == "__main__":
    main()
