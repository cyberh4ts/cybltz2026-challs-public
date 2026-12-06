"""Station flow: waiting -> countdown -> one minute of push-ups -> result."""

from dataclasses import dataclass

from counter import Analysis, RepCounter

DURATION = 60.0  # seconds of counting
TARGET = 90  # reps needed for the flag
HOLD_TO_START = 1.5  # seconds in position before the countdown starts by itself
COUNTDOWN = 3.0  # countdown after getting into position
CLICK_COUNTDOWN = 5.0  # countdown after pressing Start, to walk over to the mat
FAIL_SCREEN = 8.0  # seconds the result stays up after a fail
REVEAL_WINDOW = 60.0  # seconds a pass stays valid for revealing the flag


@dataclass
class Game:
    flag: str
    state: str = "idle"  # idle | countdown | active | result
    passed: bool = False
    _hold_since: float | None = None
    _until: float = 0.0  # end of the countdown, the minute, or the result screen
    _length: float = 0.0  # full length of the current countdown or result screen
    _counter: RepCounter | None = None

    def start(self, now: float) -> None:
        """Start button pressed on the screen."""
        if self.state == "idle":
            self._begin_countdown(now, CLICK_COUNTDOWN)

    def end(self) -> None:
        """End session pressed on the result screen: go back to waiting straight away."""
        if self.state == "result":
            self._reset()

    @property
    def reps(self) -> int:
        return self._counter.reps if self._counter else 0

    def update(self, now: float, pose: Analysis | None) -> None:
        """Advance one frame."""
        if self.state == "idle":
            in_position = (
                pose is not None and pose.elbow_angle is not None and not pose.upright
            )
            if not in_position:
                self._hold_since = None
            elif self._hold_since is None:
                self._hold_since = now
            elif now - self._hold_since >= HOLD_TO_START:
                self._begin_countdown(now, COUNTDOWN)
        elif self.state == "countdown":
            if now >= self._until:
                self.state = "active"
                self._until = now + DURATION
                self._counter = RepCounter()
        elif self.state == "active":
            if now < self._until:
                self._counter.update(pose)
            # The run ends as soon as the target is reached, or when the minute is up.
            if self.reps >= TARGET or now >= self._until:
                self.passed = self.reps >= TARGET
                self.state = "result"
                self._length = REVEAL_WINDOW if self.passed else FAIL_SCREEN
                self._until = now + self._length
        elif self.state == "result":
            if now >= self._until:
                self._reset()

    def snapshot(self, now: float, covered: bool) -> dict:
        """State for the screen. The flag is only included while it may be shown."""
        hold = 0.0
        if self.state == "idle" and self._hold_since is not None:
            hold = min(1.0, (now - self._hold_since) / HOLD_TO_START)
        return {
            "state": self.state,
            "reps": self.reps,
            "target": TARGET,
            "duration": DURATION,
            "remaining": max(0.0, self._until - now) if self.state != "idle" else 0.0,
            "phase_length": self._length,
            "hold": hold,
            "passed": self.passed,
            "flag": self.flag
            if self.state == "result" and self.passed and covered
            else None,
        }

    def _begin_countdown(self, now: float, seconds: float) -> None:
        self.state = "countdown"
        self._length = seconds
        self._until = now + seconds
        self._hold_since = None

    def _reset(self) -> None:
        self.state = "idle"
        self.passed = False
        self._hold_since = None
        self._counter = None
