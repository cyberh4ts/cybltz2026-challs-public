"""Push-up rep counting from pose landmarks.

The "coach" is deliberately gullible: a rep is the elbow going straight -> bent ->
straight while the body is not upright. It never checks depth, cadence or
whether the person is real, which is what the challenge expects players to
exploit.
"""

import math
from collections import deque
from dataclasses import dataclass
from statistics import median

# BlazePose landmark indices.
L_SHOULDER, R_SHOULDER = 11, 12
L_ELBOW, R_ELBOW = 13, 14
L_WRIST, R_WRIST = 15, 16
L_HIP, R_HIP = 23, 24
L_KNEE, R_KNEE = 25, 26
L_ANKLE, R_ANKLE = 27, 28

ARMS = ((L_SHOULDER, L_ELBOW, L_WRIST), (R_SHOULDER, R_ELBOW, R_WRIST))

# Elbow angle (degrees) at or above which the arm counts as straight, and at or
# below which it counts as bent. The gap stops jitter from double counting.
UP_ANGLE = 145.0
DOWN_ANGLE = 110.0

# Landmarks below this visibility are treated as guesses and ignored.
MIN_VISIBILITY = 0.5

# A torso counts as upright when the hips sit below the shoulders by more than
# this many upper-arm lengths and the torso is closer to vertical than
# horizontal. Standing people sit around 1.5-2; push-ups (side-on or facing the
# camera) and lying down sit well below 1.
UPRIGHT_RATIO = 1.0

# Elbow angles are median-filtered over this many frames to drop one-frame
# landmark glitches without adding much lag.
SMOOTHING_FRAMES = 3


@dataclass(frozen=True)
class Point:
    """A landmark in pixel coordinates."""

    x: float
    y: float
    visibility: float


@dataclass(frozen=True)
class Analysis:
    """What one frame says about the pose."""

    elbow_angle: float | None  # None when no arm is clearly visible
    upright: bool


def joint_angle(a: Point, b: Point, c: Point) -> float:
    """Angle ABC in degrees, between 0 and 180."""
    v1 = (a.x - b.x, a.y - b.y)
    v2 = (c.x - b.x, c.y - b.y)
    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return 180.0
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def _midpoint(a: Point, b: Point) -> tuple[float, float]:
    return (a.x + b.x) / 2, (a.y + b.y) / 2


def analyse(points: list[Point]) -> Analysis:
    """Read the elbow angle and torso orientation from 33 BlazePose landmarks."""
    angles = [
        joint_angle(points[s], points[e], points[w])
        for s, e, w in ARMS
        if min(points[s].visibility, points[e].visibility, points[w].visibility)
        >= MIN_VISIBILITY
    ]
    elbow = sum(angles) / len(angles) if angles else None

    sx, sy = _midpoint(points[L_SHOULDER], points[R_SHOULDER])
    hx, hy = _midpoint(points[L_HIP], points[R_HIP])
    drop = hy - sy  # image y grows downwards, so positive means hips lower
    # Only trust arms the model can see: a hidden arm is a guess, and a long guessed arm
    # would raise the bar and let a standing person pass as not upright.
    upper_arms = [
        math.dist((points[s].x, points[s].y), (points[e].x, points[e].y))
        for s, e, _ in ARMS
        if min(points[s].visibility, points[e].visibility) >= MIN_VISIBILITY
    ]
    upright = not upper_arms or (
        drop > abs(hx - sx) and drop > UPRIGHT_RATIO * max(upper_arms)
    )
    return Analysis(elbow_angle=elbow, upright=upright)


class RepCounter:
    """Counts straight -> bent -> straight elbow cycles done while not upright."""

    def __init__(self) -> None:
        self.reps = 0
        self.phase: str | None = None  # None until the arm is first seen straight
        self._recent: deque[float] = deque(maxlen=SMOOTHING_FRAMES)

    def update(self, frame: Analysis | None) -> bool:
        """Feed one frame (None if no person was found). Returns True on a new rep."""
        if frame is None or frame.elbow_angle is None:
            return False
        self._recent.append(frame.elbow_angle)
        angle = median(self._recent)
        if frame.upright:
            return False
        if angle >= UP_ANGLE:
            if self.phase == "down":
                self.phase = "up"
                self.reps += 1
                return True
            self.phase = "up"
        elif angle <= DOWN_ANGLE and self.phase == "up":
            self.phase = "down"
        return False
