"""Independent OpenCV capture, MediaPipe detection and overlay adapters."""

from pathlib import Path
from urllib.parse import urlsplit

from .control import Face


class Camera:
    def __init__(self, source, timeout_ms):
        import cv2

        self.source = source
        if type(source) is int and source >= 0:
            self.capture = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        elif isinstance(source, str) and urlsplit(source).scheme in ("http", "https") and urlsplit(source).hostname:
            self.capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG, [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_ms, cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout_ms,
            ])
        else:
            raise ValueError("Camera source must be a non-negative index or HTTP(S) video URL")
        if not self.capture.isOpened():
            self.close()
            label = f"USB camera {source}" if isinstance(source, int) else "HTTP video stream"
            raise RuntimeError(f"Cannot open {label}. Check device selection, camera privacy or stream address.")

    def read(self):
        ok, frame = self.capture.read()
        if not ok or frame is None:
            raise RuntimeError("Video frame unavailable; check the connection and switch/reopen the source.")
        return frame

    def close(self):
        self.capture.release()


class FaceDetector:
    def __init__(self, model: Path, confidence):
        import cv2
        import mediapipe as mp

        if not model.is_file():
            raise RuntimeError(f"Missing face model: {model}. Run python -m face_tracking.setup_model")
        self.cv2 = cv2
        self.mp = mp
        self.detector = mp.tasks.vision.FaceDetector.create_from_options(
            mp.tasks.vision.FaceDetectorOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO, min_detection_confidence=confidence,
            )
        )
        self.last_ms = -1

    def detect(self, frame, now):
        stamp = max(self.last_ms + 1, int(now * 1000))
        self.last_ms = stamp
        rgb = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        height, width = frame.shape[:2]
        faces = []
        for detection in self.detector.detect_for_video(image, stamp).detections:
            box = detection.bounding_box
            x1, y1 = max(0, box.origin_x), max(0, box.origin_y)
            x2, y2 = min(width, box.origin_x + box.width), min(height, box.origin_y + box.height)
            if x2 > x1 and y2 > y1:
                faces.append(Face(x1, y1, x2 - x1, y2 - y1))
        return faces

    def close(self):
        self.detector.close()


def overlay(frame, status, fps):
    import cv2

    def pixel(point):
        return tuple(round(v) for v in point)

    center = pixel(status["frame_center_px"])
    cv2.drawMarker(frame, center, (255, 255, 0), cv2.MARKER_CROSS, 20, 2)
    face = status["face"]
    if face:
        x, y, w, h = (face[key] for key in ("x", "y", "width", "height"))
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 240, 0), 2)
        target = pixel(status["face_center_px"])
        cv2.circle(frame, target, 4, (0, 240, 0), -1)
        cv2.arrowedLine(frame, center, target, (0, 240, 240), 2)
    lines = [f"FPS {fps:.1f} | Face: {'yes' if face else 'no'} | {status['state']}",
             f"Face center: {status['face_center_px']} | dx/dy: {status['offset_px']}",
             f"Pan: {status['pan_deg']:.2f} Tilt: {status['tilt_deg']:.2f}",
             "E enable | Space STOP | C camera | Q quit"]
    for i, line in enumerate(lines):
        origin = (12, 24 + i * 23)
        cv2.putText(frame, line, origin, cv2.FONT_HERSHEY_SIMPLEX, .52, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(frame, line, origin, cv2.FONT_HERSHEY_SIMPLEX, .52, (255, 255, 255), 1, cv2.LINE_AA)
