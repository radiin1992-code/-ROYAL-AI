"""Loopback HTTP bridge between the Android Accessibility companion and ROYAL AI.

Run on the same Android device as the companion:
    python -m royal_ai.http_bridge --host 127.0.0.1 --port 8765

Only localhost clients are accepted. The companion must be manually armed in
its UI; the Python runner also starts disarmed unless --arm is supplied.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

from .advisor import ScreenshotAdvisor
from .live import LiveRunner


class CommandSink:
    def __init__(self):
        self.command = None

    def place_card(self, slot, x, y):
        self.command = {"slot": int(slot), "x": float(x), "y": float(y)}


class Bridge:
    def __init__(self):
        self.sink = CommandSink()
        self.runner = LiveRunner(ScreenshotAdvisor(), self.sink)
        self.last_error = None


def make_handler(bridge):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload):
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != "/status":
                return self._send(404, {"error": "not found"})
            return self._send(200, {
                "service": "ROYAL AI local bridge",
                "armed": bridge.runner.enabled,
                "ready": True,
            })

        def do_POST(self):
            if self.path == "/arm":
                bridge.runner.arm()
                return self._send(200, {"armed": True})
            if self.path == "/disarm":
                bridge.runner.disarm()
                return self._send(200, {"armed": False})
            if self.path != "/frame":
                return self._send(404, {"error": "not found"})
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 8 * 1024 * 1024:
                return self._send(413, {"error": "invalid frame size"})
            raw = self.rfile.read(length)
            frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                return self._send(400, {"error": "invalid image"})
            bridge.sink.command = None
            try:
                result = bridge.runner.process_frame(frame)
            except Exception as exc:
                bridge.last_error = str(exc)
                return self._send(500, {"error": "analysis failed"})
            payload = {"executed": result.executed, "reason": result.reason,
                       "command": bridge.sink.command}
            if result.advice:
                obs = result.advice.observation
                payload["observation"] = {
                    "elixir": obs.elixir,
                    "timer_seconds": obs.timer_seconds,
                    "hand_slots": obs.hand_slots,
                }
            return self._send(200, payload)

        def log_message(self, _format, *_args):
            pass
    return Handler


def main(argv=None):
    parser = argparse.ArgumentParser(description="ROYAL AI localhost Android bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--arm", action="store_true", help="Arm immediately; manual arming is safer.")
    args = parser.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost"):
        parser.error("The bridge must bind to loopback only.")
    bridge = Bridge()
    if args.arm:
        bridge.runner.arm()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(bridge))
    print(f"ROYAL AI bridge listening on http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.runner.disarm()
        server.server_close()


if __name__ == "__main__":
    main()
