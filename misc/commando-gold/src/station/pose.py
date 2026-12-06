"""MediaPipe Pose Landmarker wrapper."""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

# MediaPipe imports sounddevice for its audio tasks, and importing sounddevice starts
# PortAudio. On Linux desktops that brings in PipeWire's realtime audio thread, which can get
# the whole process SIGKILLed for using realtime CPU time. The station never records audio,
# and MediaPipe copes with sounddevice missing, so keep it out.
sys.modules["sounddevice"] = None

import cv2  # noqa: E402
import mediapipe as mp  # noqa: E402
from mediapipe.tasks.python import BaseOptions  # noqa: E402
from mediapipe.tasks.python.vision import (  # noqa: E402
    PoseLandmarker,
    PoseLandmarkerOptions,
    RunningMode,
)

from counter import Point  # noqa: E402

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)
MODEL_SHA256 = "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
MODEL_PATH = Path(__file__).with_name("pose_landmarker_lite.task")

# Frames are shrunk to this width before the pose model sees them.
PROCESS_WIDTH = 640


def fit_width(frame, width: int):
    """Scale a frame down to `width`, keeping its shape. Narrower frames are left alone."""
    h, w = frame.shape[:2]
    if w <= width:
        return frame
    return cv2.resize(
        frame, (width, round(h * width / w)), interpolation=cv2.INTER_AREA
    )


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def ensure_model() -> Path:
    """Download the model next to this file on first run and check its hash."""
    if MODEL_PATH.exists():
        digest = _sha256(MODEL_PATH)
        if digest != MODEL_SHA256:
            raise SystemExit(
                f"{MODEL_PATH} has sha256 {digest}, expected {MODEL_SHA256}. "
                "Delete it and run again."
            )
        return MODEL_PATH
    print(f"Downloading pose model to {MODEL_PATH} ...")
    tmp = MODEL_PATH.with_suffix(".part")
    try:
        # A timeout, so a stalled connection fails instead of hanging setup or start-up.
        with urllib.request.urlopen(MODEL_URL, timeout=30) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            f"Couldn't download the pose model ({e}). "
            "Check the internet connection and run again."
        ) from e
    # Check before keeping it, so a bad download (say, a Wi-Fi login page) is not kept.
    digest = _sha256(tmp)
    if digest != MODEL_SHA256:
        tmp.unlink()
        raise SystemExit(
            f"Downloaded model has sha256 {digest}, expected {MODEL_SHA256}. "
            "Check the internet connection and run again."
        )
    tmp.replace(MODEL_PATH)
    return MODEL_PATH


class PoseTracker:
    """Runs the landmarker in video mode, so it tracks between frames."""

    def __init__(self) -> None:
        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model())),
            running_mode=RunningMode.VIDEO,
            num_poses=1,
        )
        self._landmarker = PoseLandmarker.create_from_options(options)
        self._last_ts = -1

    def detect(self, frame_bgr, timestamp_ms: int) -> list[Point] | None:
        """Return 33 landmarks in pixel coordinates, or None if nobody is found."""
        # Video mode needs strictly increasing timestamps.
        timestamp_ms = max(timestamp_ms, self._last_ts + 1)
        self._last_ts = timestamp_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        if not result.pose_landmarks:
            return None
        h, w = frame_bgr.shape[:2]
        return [
            Point(lm.x * w, lm.y * h, lm.visibility or 0.0)
            for lm in result.pose_landmarks[0]
        ]

    def close(self) -> None:
        self._landmarker.close()
