"""Serialize movement and stop operations across UI and localhost API."""

from dataclasses import asdict
from threading import RLock
from time import monotonic

from .communication import DeviceError
from .control import offsets


def angles_from(response):
    angles = tuple(response.get(key) for key in ("pan_deg", "tilt_deg"))
    if any(type(value) not in (float, int) for value in angles):
        raise DeviceError("Invalid device angles")
    return angles


class TrackingService:
    def __init__(self, controller, device):
        self.controller = controller
        self.device = device
        self.lock = RLock()
        self.enabled = False
        self.fault = None
        self.camera = "opening"
        self.face = None
        self.center = None
        self.error = None

    def arm(self, now=None):
        with self.lock:
            if self.camera != "ready":
                return False
            if self.enabled:
                return True
            try:
                # Synchronize without moving the rig, including after a disconnect.
                self.controller.reset(angles_from(self.device.status()), monotonic() if now is None else now)
            except (DeviceError, ValueError) as exc:
                self.fault = str(exc)
                return False
            self.fault = None
            self.enabled = True
            return True

    def stop(self):
        with self.lock:
            self.enabled = False
            self._stop_device()

    def _stop_device(self):
        try:
            angles = angles_from(self.device.stop())
            if any(not axis.minimum <= actual <= axis.maximum
                   for axis, actual in zip(self.controller.axes, angles, strict=True)):
                raise DeviceError("Stopped device angles outside configured limits")
            self.controller.angles = angles
        except DeviceError as exc:
            self.fault = self.fault or str(exc)
            self.enabled = False

    def camera_state(self, state):
        with self.lock:
            self.camera = state
            if state != "ready":
                self.face = self.center = self.error = None
                if self.enabled:
                    self.stop()

    def step(self, face, width, height, now):
        with self.lock:
            self.face = face
            self.center = (width / 2, height / 2)
            self.error, normalized = offsets(face, width, height) if face else (None, None)
            if not self.enabled:
                return
            command = self.controller.update(normalized, now)
            if command == "stop":
                self._stop_device()
            elif command:
                try:
                    angles = angles_from(self.device.track(*command))
                    if any(not axis.minimum <= actual <= axis.maximum or abs(actual - target) > .002
                           for axis, actual, target in zip(self.controller.axes, angles, command, strict=True)):
                        raise DeviceError("Device did not accept target angles")
                    self.controller.angles = angles
                except DeviceError as exc:
                    self.fault = str(exc)
                    self.stop()

    def snapshot(self):
        with self.lock:
            return {
                "camera": self.camera, "enabled": self.enabled, "fault": self.fault,
                "state": "fault" if self.fault else self.controller.state if self.enabled else "disabled",
                "face": asdict(self.face) if self.face else None,
                "face_center_px": self.face.center if self.face else None,
                "frame_center_px": self.center, "offset_px": self.error,
                "pan_deg": self.controller.angles[0], "tilt_deg": self.controller.angles[1],
            }
