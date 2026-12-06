"""Commando Gold push-up station.

Reads the webcam, counts push-ups, and serves the kiosk screen on
http://127.0.0.1:8090. Each frame goes to the browser as one WebSocket binary
message: a 4-byte big-endian length, the JSON state, then a JPEG.

    uv run python station.py                      # default webcam
    uv run python station.py --camera 1           # another webcam
    uv run python station.py --source clip.mp4    # play a clip as if it were the webcam
"""

import argparse
import asyncio
import json
import logging
import os
import socket
import struct
import sys
import threading
import time
from collections import deque
from pathlib import Path

import cv2
from aiohttp import WSMsgType, web

from cover import SIZE as COVER_SIZE
from cover import flat_share
from counter import (
    L_ANKLE,
    L_ELBOW,
    L_HIP,
    L_KNEE,
    L_SHOULDER,
    L_WRIST,
    R_ANKLE,
    R_ELBOW,
    R_HIP,
    R_KNEE,
    R_SHOULDER,
    R_WRIST,
    analyse,
)
from game import Game
from pose import PROCESS_WIDTH, PoseTracker, fit_width

HERE = Path(__file__).parent
WEB = HERE / "web"

# Landmarks sent to the screen for the skeleton overlay.
DRAWN = [
    L_SHOULDER,
    R_SHOULDER,
    L_ELBOW,
    R_ELBOW,
    L_WRIST,
    R_WRIST,
    L_HIP,
    R_HIP,
    L_KNEE,
    R_KNEE,
    L_ANKLE,
    R_ANKLE,
]

log = logging.getLogger("station")

# With no new camera frame for this long, the screen says the camera is unavailable.
STALL_SECONDS = 2.0

# The screen shows the camera in greyscale, slightly darkened so the overlay stands out:
# out = in * GREY_GAIN + GREY_OFFSET.
GREY_GAIN = 0.89
GREY_OFFSET = -8.0


def exit_on_thread_crash(args: threading.ExceptHookArgs) -> None:
    """End the whole process when a worker thread raises, so the launcher restarts it.

    An exception in a thread would otherwise kill only that thread, leaving a server that
    answers but never sends anything again.
    """
    log.error(
        "worker thread crashed, exiting so the launcher restarts us",
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )
    logging.shutdown()
    os._exit(1)


class FrameSource(threading.Thread):
    """Keeps only the newest frame, so slow processing never builds up lag."""

    def __init__(self, camera: int, source: str | None, width: int, height: int):
        super().__init__(daemon=True)
        self.camera = camera
        self.source = source
        self.width = width
        self.height = height
        self.ok = False
        self._frame = None
        self._seq = 0
        self._cond = threading.Condition()

    def _open(self) -> cv2.VideoCapture | None:
        if self.source:
            cap = cv2.VideoCapture(self.source)
            return cap if cap.isOpened() else None
        backends = (
            [cv2.CAP_DSHOW, cv2.CAP_MSMF] if sys.platform == "win32" else [cv2.CAP_ANY]
        )
        for backend in backends:
            cap = cv2.VideoCapture(self.camera, backend)
            if cap.isOpened():
                # Built-in webcams often send uncompressed video, which manages only about
                # 10 fps at 1280x720 but 30 fps at 640x360. The pose model works at 640 wide
                # anyway, so 640x360 is the default; MJPG helps cameras asked for more.
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                cap.set(cv2.CAP_PROP_FPS, 30)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if cap.read()[0]:  # some cameras open on one backend but never deliver
                    return cap
            cap.release()
        return None

    def run(self) -> None:
        while True:
            cap = self._open()
            if cap is None:
                self.ok = False
                log.warning("camera not available, retrying")
                time.sleep(2)
                continue
            interval = 1.0 / (cap.get(cv2.CAP_PROP_FPS) or 30.0) if self.source else 0.0
            log.info("video source opened")
            next_at = time.monotonic()
            while True:
                ok, frame = cap.read()
                if not ok and self.source:  # loop the clip
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = cap.read()
                if not ok:
                    break
                self.ok = True
                with self._cond:
                    self._frame = frame
                    self._seq += 1
                    self._cond.notify_all()
                if interval:  # play clips in real time
                    next_at += interval
                    time.sleep(max(0.0, next_at - time.monotonic()))
            cap.release()
            self.ok = False
            log.warning("camera stopped delivering frames, reopening")
            time.sleep(1)

    def wait(self, last_seq: int, timeout: float = 1.0):
        with self._cond:
            self._cond.wait_for(lambda: self._seq != last_seq, timeout)
            return self._seq, self._frame


def ema(average: float, value: float) -> float:
    """Smoothed running average for the debug view; starts at the first value."""
    return 0.9 * average + 0.1 * value if average else value


class Station:
    def __init__(self, args: argparse.Namespace, flag: str, tracker: PoseTracker):
        self.args = args
        self.game = Game(flag=flag)
        self.tracker = tracker
        self.lock = threading.Lock()
        self.source = FrameSource(args.camera, args.source, args.width, args.height)
        self.clients: set[web.WebSocketResponse] = set()
        self.loop: asyncio.AbstractEventLoop | None = None
        self._sending: set[web.WebSocketResponse] = set()
        self._tasks: set[asyncio.Task] = set()  # the loop only holds weak references

    def start_pressed(self) -> None:
        with self.lock:
            self.game.start(time.monotonic())

    def end_pressed(self) -> None:
        with self.lock:
            self.game.end()

    def process_forever(self) -> None:
        mirror = self.args.source is None and not self.args.no_mirror
        seq = 0
        last_seq = 0  # camera frame number of the last processed frame
        fps = camera_fps = pose_ms = 0.0
        # Covered only when most of the last few frames agree, so a wobbling hand doesn't
        # make the flag flicker.
        recent_covered: deque[bool] = deque(maxlen=5)
        last = time.monotonic()
        t0 = last
        last_new = last
        while True:
            new_seq, frame = self.source.wait(seq)
            now = time.monotonic()
            fresh = new_seq != seq
            seq = new_seq
            if fresh:
                last_new = now
            if frame is None or not self.source.ok or now - last_new > STALL_SECONDS:
                # No usable camera: keep the clock running, never count as covered.
                recent_covered.clear()
                with self.lock:
                    self.game.update(now, None)
                    snap = self.game.snapshot(now, covered=False)
                self.publish({**snap, "camera": False}, None)
                continue
            if not fresh:
                continue
            small = fit_width(frame, self.args.process_width)
            display = fit_width(frame, self.args.display_width)
            if mirror:
                small = cv2.flip(small, 1)
                display = cv2.flip(display, 1)
            gray = cv2.resize(
                cv2.cvtColor(small, cv2.COLOR_BGR2GRAY),
                COVER_SIZE,
                interpolation=cv2.INTER_AREA,
            )
            # Covered when most patches are flat and the picture isn't washed out (cover.py).
            flat = flat_share(gray, self.args.cover_detail)
            brightness = float(gray.mean())
            recent_covered.append(
                flat >= self.args.cover_share
                and brightness <= self.args.cover_brightness
            )
            covered = sum(recent_covered) > recent_covered.maxlen // 2

            started = time.perf_counter()
            points = self.tracker.detect(small, int((now - t0) * 1000))
            took = (time.perf_counter() - started) * 1000
            pose = analyse(points) if points else None
            with self.lock:
                self.game.update(now, pose)
                snap = self.game.snapshot(now, covered)

            dt = now - last
            last = now
            if dt > 0:
                # Processed frames, frames the camera delivered, and pose model time, so the
                # debug view shows whether the camera or the CPU is the limit.
                cam = (seq - last_seq) / dt
                fps = ema(fps, 1 / dt)
                camera_fps = ema(camera_fps, cam)
            pose_ms = ema(pose_ms, took)
            last_seq = seq
            sw, sh = small.shape[1], small.shape[0]
            snap.update(
                camera=True,
                covered=covered,
                tracking=pose is not None,
                upright=bool(pose and pose.upright),
                angle=round(pose.elbow_angle, 1)
                if pose and pose.elbow_angle is not None
                else None,
                points=[
                    [
                        i,
                        round(points[i].x / sw, 4),
                        round(points[i].y / sh, 4),
                        round(points[i].visibility, 2),
                    ]
                    for i in DRAWN
                ]
                if points
                else None,
                debug={
                    "fps": round(fps, 1),
                    "camera_fps": round(camera_fps, 1),
                    "pose_ms": round(pose_ms),
                    "brightness": round(brightness),
                    "flat": round(flat, 2),
                },
            )
            grey = cv2.convertScaleAbs(
                cv2.cvtColor(display, cv2.COLOR_BGR2GRAY),
                alpha=GREY_GAIN,
                beta=GREY_OFFSET,
            )
            ok, jpeg = cv2.imencode(".jpg", grey, [cv2.IMWRITE_JPEG_QUALITY, 80])
            self.publish(snap, jpeg.tobytes() if ok else None)

    def publish(self, snap: dict, jpeg: bytes | None) -> None:
        """Called from the processing thread; hands the frame to the event loop."""
        loop = self.loop
        if loop is None or not self.clients:
            return
        head = json.dumps(snap, separators=(",", ":")).encode()
        message = struct.pack(">I", len(head)) + head + (jpeg or b"")
        try:
            loop.call_soon_threadsafe(self._dispatch, message)
        except RuntimeError:  # the server is shutting down and the loop has closed
            pass

    def _dispatch(self, message: bytes) -> None:
        """Runs on the event loop. A screen still receiving the last frame skips this one;
        it reads the running rep count, so it never misses a rep."""
        for ws in list(self.clients):
            if ws.closed:
                self.clients.discard(ws)
            elif ws not in self._sending:
                self._sending.add(ws)
                task = asyncio.ensure_future(self._send(ws, message))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    async def _send(self, ws: web.WebSocketResponse, message: bytes) -> None:
        try:
            await ws.send_bytes(message)
        except (ConnectionError, RuntimeError):
            self.clients.discard(ws)
        finally:
            self._sending.discard(ws)


async def websocket(request: web.Request) -> web.WebSocketResponse:
    station: Station = request.app["station"]
    # Only the station's own page may connect: any other web page open in a browser on this
    # laptop could otherwise press Start and End and read the flag.
    origin = request.headers.get("Origin")
    if origin is not None and origin != f"{request.scheme}://{request.host}":
        raise web.HTTPForbidden()
    # JPEG frames don't compress, so deflating them only costs CPU.
    ws = web.WebSocketResponse(heartbeat=10, compress=False)
    await ws.prepare(request)
    station.clients.add(ws)
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                kind = data.get("type") if isinstance(data, dict) else None
                if kind == "start":
                    station.start_pressed()
                elif kind == "end":
                    station.end_pressed()
    finally:
        station.clients.discard(ws)
    return ws


async def index(_: web.Request) -> web.FileResponse:
    return web.FileResponse(WEB / "index.html")


async def on_startup(app: web.Application) -> None:
    station: Station = app["station"]
    station.loop = asyncio.get_running_loop()
    station.source.start()
    threading.Thread(target=station.process_forever, daemon=True).start()


async def on_shutdown(app: web.Application) -> None:
    app["station"].loop = None  # stop handing frames to a loop that is about to close


def main() -> None:
    parser = argparse.ArgumentParser(description="Commando Gold push-up station")
    parser.add_argument("--camera", type=int, default=0, help="webcam index")
    parser.add_argument(
        "--source", help="video file to use instead of the webcam (loops)"
    )
    parser.add_argument(
        "--no-mirror", action="store_true", help="don't mirror the webcam image"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--width", type=int, default=640, help="requested camera width")
    parser.add_argument(
        "--height", type=int, default=360, help="requested camera height"
    )
    parser.add_argument(
        "--process-width",
        type=int,
        default=PROCESS_WIDTH,
        help="width fed to the pose model",
    )
    parser.add_argument(
        "--display-width",
        type=int,
        default=960,
        help="width of frames sent to the screen",
    )
    parser.add_argument(
        "--cover-share",
        type=float,
        default=0.8,
        help="share of the picture (0-1) that must be featureless to count as covered",
    )
    parser.add_argument(
        "--cover-detail",
        type=float,
        default=10.0,
        help="max brightness variation (std dev) for a patch to count as featureless",
    )
    parser.add_argument(
        "--cover-brightness",
        type=float,
        default=200.0,
        help="max mean brightness (0-255); a brighter picture is washed out, not covered",
    )
    parser.add_argument("--flag-file", type=Path, default=HERE / "flag.txt")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    threading.excepthook = exit_on_thread_crash
    flag = args.flag_file.read_text(encoding="utf-8").strip()

    # Load (and on first run, download) the model before opening the port: start.bat opens
    # the screen as soon as the port answers, so a model problem must stop us before that.
    tracker = PoseTracker()

    # Take the port before touching the camera, so a second station fails straight away.
    # create_server sets SO_REUSEADDR only where it is safe (not on Windows).
    try:
        sock = socket.create_server((args.host, args.port))
    except OSError:
        log.error("port %d is in use; is the station already running?", args.port)
        sys.exit(1)

    app = web.Application()
    app["station"] = Station(args, flag, tracker)
    app.router.add_get("/", index)
    app.router.add_get("/ws", websocket)
    app.router.add_static("/static", WEB)
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)
    log.info("station on http://%s:%d", args.host, args.port)
    web.run_app(app, sock=sock, print=None)
    # Server stopped (Ctrl+C). Exit now: a normal interpreter shutdown tears down MediaPipe
    # while the worker threads are still using it, which would be logged as a crash.
    log.info("station stopped")
    logging.shutdown()
    os._exit(0)


if __name__ == "__main__":
    main()
