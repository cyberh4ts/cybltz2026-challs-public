"""Rep counting and flag gating: the parts that decide whether the flag comes out."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cover import SIZE as COVER_SIZE  # noqa: E402
from cover import flat_share  # noqa: E402
from counter import (  # noqa: E402
    L_ELBOW,
    L_HIP,
    L_SHOULDER,
    L_WRIST,
    R_ELBOW,
    R_HIP,
    R_SHOULDER,
    R_WRIST,
    Analysis,
    Point,
    RepCounter,
    analyse,
)
from game import DURATION, TARGET, Game  # noqa: E402

PRONE = False
UPRIGHT = True


def frames(angles, upright=PRONE):
    return [Analysis(elbow_angle=a, upright=upright) for a in angles]


def run(counter, seq):
    for f in seq:
        counter.update(f)
    return counter.reps


def test_full_cycles_count_while_prone():
    c = RepCounter()
    rep = [170, 170, 170, 90, 90, 90]
    assert run(c, frames(rep * 3 + [170, 170, 170])) == 3


def test_arm_bends_while_upright_do_not_count():
    c = RepCounter()
    assert run(c, frames([170, 170, 170, 80, 80, 80] * 5, upright=UPRIGHT)) == 0


def test_jitter_inside_the_gap_does_not_count():
    c = RepCounter()
    assert run(c, frames([170, 170, 170] + [140, 115, 140, 115] * 10 + [170, 170])) == 0


def test_single_frame_glitch_is_ignored():
    c = RepCounter()
    assert run(c, frames([170, 170, 170, 60, 170, 170, 170])) == 0


def test_starting_bent_needs_a_straight_arm_first():
    c = RepCounter()
    assert run(c, frames([90, 90, 90, 170, 170, 170])) == 0


def body(shoulder, hip, elbow_offset, wrist_offset):
    """Both sides of the body at the same place, as a side-on camera sees it."""
    pts = [Point(0, 0, 0.0)] * 33
    sx, sy = shoulder
    for s, e, w, h in (
        (L_SHOULDER, L_ELBOW, L_WRIST, L_HIP),
        (R_SHOULDER, R_ELBOW, R_WRIST, R_HIP),
    ):
        pts[s] = Point(sx, sy, 0.99)
        pts[e] = Point(sx + elbow_offset[0], sy + elbow_offset[1], 0.99)
        pts[w] = Point(sx + wrist_offset[0], sy + wrist_offset[1], 0.99)
        pts[h] = Point(*hip, 0.99)
    return pts


def test_standing_is_upright():
    # Torso 180 px tall, arm hanging straight down.
    assert analyse(body((300, 200), (300, 380), (0, 110), (0, 220))).upright


def test_hidden_arm_guess_does_not_hide_standing():
    # Standing side-on; the far arm is hidden and the model guesses it far too long.
    pts = body((300, 200), (300, 380), (0, 110), (0, 220))
    pts[R_ELBOW] = Point(300, 500, 0.2)
    assert analyse(pts).upright


def test_side_on_plank_is_not_upright():
    # Torso horizontal, arms straight down to the floor.
    a = analyse(body((300, 300), (480, 310), (0, 110), (0, 220)))
    assert not a.upright
    assert a.elbow_angle > 170


def test_facing_the_camera_in_a_plank_is_not_upright():
    # Torso points at the camera, so the hips appear just above the shoulders.
    assert not analyse(body((300, 300), (300, 260), (-20, 100), (-20, 200))).upright


def test_run_ends_at_the_target_and_flag_only_shows_while_covered():
    g = Game(flag="FLAG")
    now = 0.0
    g.start(now)
    for _ in range(60):  # through the countdown
        now += 0.1
        g.update(now, None)
    assert g.state == "active"
    started = now
    straight = Analysis(elbow_angle=170, upright=False)
    bent = Analysis(elbow_angle=90, upright=False)
    while g.state == "active":
        for pose in (straight,) * 2 + (bent,) * 2:
            now += 0.05
            g.update(now, pose)
            if g.state == "active":
                # Covering mid-run shows nothing.
                assert g.snapshot(now, covered=True)["flag"] is None
    # Ended on the rep that reached the target, well before the minute was up.
    assert g.passed and g.reps == TARGET and now - started < DURATION
    assert g.snapshot(now, covered=False)["flag"] is None
    assert g.snapshot(now, covered=True)["flag"] == "FLAG"
    g.end()  # End session pressed
    assert g.state == "idle" and g.snapshot(now, covered=True)["flag"] is None


def test_no_flag_after_a_fail():
    g = Game(flag="FLAG")
    g.start(0.0)
    g.update(5.1, None)
    g.update(5.1 + DURATION + 0.1, None)
    assert g.state == "result" and not g.passed
    assert g.snapshot(5.1 + DURATION + 0.2, covered=True)["flag"] is None


def test_cover_detection():
    rng = np.random.default_rng(0)
    w, h = COVER_SIZE
    yy, xx = np.mgrid[0:h, 0:w]

    def covered(img):
        # The station's defaults: --cover-detail 10, --cover-share 0.8, --cover-brightness 200.
        return flat_share(img, max_detail=10) >= 0.8 and img.mean() <= 200

    # Grey "camera off" screen with an icon in the middle (ThinkPads show one).
    camera_off = np.full((h, w), 128.0)
    camera_off[35:55, 65:95] = 255
    assert covered(camera_off)
    # A hand letting light through: a dim glow, brighter towards one edge, with noise.
    hand = 20 + 90 * np.exp(-((xx - w) ** 2) / (2 * 60**2)) + rng.normal(0, 3, (h, w))
    assert covered(hand)
    # A real scene: a plain wall over a patterned floor still has detail in many patches.
    scene = np.full((h, w), 200.0)
    scene[50:] = 90 + 40 * ((xx[50:] // 6 + yy[50:] // 6) % 2)
    assert not covered(scene)
