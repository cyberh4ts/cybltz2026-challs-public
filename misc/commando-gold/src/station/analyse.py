"""Run a recorded clip through the station's rep counter, offline.

Use it to tune thresholds without doing push-ups: record a clip on the station
laptop, then see what the coach counts.

    uv run python analyse.py clip.mp4               # as filmed
    uv run python analyse.py clip.mp4 --speed 2     # as if replayed at 2x to a 30 fps webcam
    uv run python analyse.py clip.mp4 --rotate 90   # turned on its side
    uv run python analyse.py clip.mp4 --trace       # per-frame angle / upright log
"""

import argparse
import time

import cv2

from counter import RepCounter, analyse
from pose import PROCESS_WIDTH, PoseTracker, fit_width

ROTATIONS = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--rotate", type=int, choices=sorted(ROTATIONS), default=None)
    parser.add_argument("--camera-fps", type=float, default=30.0)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.clip)
    if not cap.isOpened():
        raise SystemExit(f"Can't open {args.clip}")
    clip_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tracker = PoseTracker()
    counter = RepCounter()

    # Sample the clip the way a webcam watching it at `speed` would.
    step = 1.0 / args.camera_fps
    t = 0.0
    frames = 0
    upright_frames = 0
    started = time.perf_counter()
    while True:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * args.speed * 1000)
        ok, frame = cap.read()
        if not ok:
            break
        if args.rotate:
            frame = cv2.rotate(frame, ROTATIONS[args.rotate])
        # Same input size as the station gives the model.
        points = tracker.detect(fit_width(frame, PROCESS_WIDTH), int(t * 1000))
        result = analyse(points) if points else None
        new_rep = counter.update(result)
        frames += 1
        if result and result.upright:
            upright_frames += 1
        if args.trace:
            angle = (
                f"{result.elbow_angle:6.1f}"
                if result and result.elbow_angle is not None
                else "   -  "
            )
            state = (
                "upright"
                if result and result.upright
                else ("down" if result else "none")
            )
            print(
                f"{t:6.2f}s angle={angle} {state:8} phase={counter.phase} reps={counter.reps}{' +1' if new_rep else ''}"
            )
        t += step
    elapsed = time.perf_counter() - started
    tracker.close()
    # Camera time covered by the frames read, not counting the failed last read.
    t = frames * step

    print(
        f"{args.clip}: {counter.reps} reps in {t:.1f}s of camera time "
        f"(clip {clip_fps:.0f} fps, speed {args.speed}x, rotate {args.rotate or 0}); "
        f"upright in {upright_frames}/{frames} frames; "
        f"{frames / elapsed:.0f} fps processed"
    )
    if t > 0:
        print(f"  -> {counter.reps / t * 60:.0f} reps per minute at this speed")


if __name__ == "__main__":
    main()
