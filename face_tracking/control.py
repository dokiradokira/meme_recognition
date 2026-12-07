"""Pixel geometry, target selection and proportional control."""

from dataclasses import dataclass
from math import hypot, isfinite


@dataclass(frozen=True)
class Face:
    x: int
    y: int
    width: int
    height: int

    @property
    def center(self):
        return self.x + self.width / 2, self.y + self.height / 2


def offsets(face, width, height):
    """Return pixel and normalized errors; positive means right/down."""
    x, y = face.center
    dx, dy = x - width / 2, y - height / 2
    return (dx, dy), (dx / (width / 2), dy / (height / 2))


class Target:
    def __init__(self, max_jump, lost_seconds):
        self.max_jump = max_jump
        self.lost_seconds = lost_seconds
        self.previous = None
        self.last_seen = None

    def select(self, faces, width, height, now):
        if self.last_seen is not None and now - self.last_seen >= self.lost_seconds:
            self.previous = None
        if not faces:
            return None
        if self.previous is None:
            candidate = max(faces, key=lambda face: face.width * face.height)
        else:
            def distance(face):
                x, y = offsets(face, width, height)[1]
                return hypot(x - self.previous[0], y - self.previous[1])

            candidate = min(faces, key=distance)
            if distance(candidate) > self.max_jump:
                return None
        self.previous = offsets(candidate, width, height)[1]
        self.last_seen = now
        return candidate


@dataclass(frozen=True)
class Axis:
    minimum: float
    maximum: float
    initial: float
    gain: float
    deadband: float
    max_step: float
    direction: int = 1

    def __post_init__(self):
        values = (self.minimum, self.maximum, self.initial, self.gain, self.deadband, self.max_step)
        if (not all(map(isfinite, values)) or not 0 <= self.minimum < self.maximum <= 180
                or not self.minimum <= self.initial <= self.maximum or self.gain <= 0
                or not 0 <= self.deadband < 1 or not 0 < self.max_step <= 10
                or self.direction not in (-1, 1)):
            raise ValueError("Invalid axis limits, gain, deadband, step or direction")


class ProportionalController:
    def __init__(self, pan, tilt, alpha, lost_seconds, interval):
        if not 0 < alpha <= 1 or not 0 < interval <= lost_seconds <= 10:
            raise ValueError("Invalid smoothing, command interval or loss timeout")
        self.axes = (pan, tilt)
        self.alpha = alpha
        self.lost_seconds = lost_seconds
        self.interval = interval
        self.reset((pan.initial, tilt.initial), 0)

    def reset(self, angles, now):
        if any(not isfinite(angle) or not axis.minimum <= angle <= axis.maximum
               for angle, axis in zip(angles, self.axes, strict=True)):
            raise ValueError("Device angles outside configured limits")
        self.angles = tuple(angles)
        self.filtered = [0.0, 0.0]
        self.last_seen = None
        self.started = now
        self.last_step = float("-inf")
        self.state = "waiting"

    def update(self, error, now):
        if error is None:
            self.filtered[:] = [0.0, 0.0]
            last = self.started if self.last_seen is None else self.last_seen
            if now - last >= self.lost_seconds:
                stop = self.state != "lost"
                self.state = "lost"
                return "stop" if stop else None
            self.state = "waiting" if self.last_seen is None else "holding"
            return None

        self.last_seen = now
        self.state = "centered" if all(abs(e) <= a.deadband for e, a in zip(error, self.axes)) else "tracking"
        for i, (axis, value) in enumerate(zip(self.axes, error)):
            previous = self.filtered[i]
            # A direction reversal must never move briefly in the old direction.
            self.filtered[i] = (self.alpha * value + (1 - self.alpha) * previous
                                if abs(value) > axis.deadband and value * previous >= 0
                                else self.alpha * value if abs(value) > axis.deadband else 0.0)
        if now - self.last_step < self.interval:
            return None
        self.last_step = now
        angles = []
        for axis, angle, value in zip(self.axes, self.angles, self.filtered):
            step = max(-axis.max_step, min(axis.max_step, axis.gain * axis.direction * value))
            angles.append(round(max(axis.minimum, min(axis.maximum, angle + step)), 3))
        return tuple(angles) if tuple(angles) != self.angles else None
