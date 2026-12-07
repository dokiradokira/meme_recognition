"""Run with python -m face_tracking.main from the repository root."""

import argparse
import logging
import tomllib
from pathlib import Path
from threading import Thread
from time import monotonic, sleep

from .api import server
from .communication import HttpServo, MockServo
from .control import Axis, Face, ProportionalController, Target
from .service import TrackingService
from .vision import Camera, FaceDetector, overlay


DEFAULT = Path(__file__).parent / "config" / "config.example.toml"


def demo_face(t):
    # Move through center between sides so the continuity gate keeps the target.
    if t >= 4:
        return None
    if t < 1:
        x = 165
    elif t < 2:
        x = round(165 + (t - 1) * 310)
    elif t < 3:
        x = 475
    else:
        x = 320
    return Face(x - 42, 200, 84, 80)


def run(args):
    if args.mock_device:
        with server(args.mock_device, mock=MockServo()) as endpoint:
            print(f"Mock ESP32 at http://127.0.0.1:{endpoint.server_port}", flush=True)
            endpoint.serve_forever()
        return

    import cv2
    import numpy as np

    with args.config.open("rb") as file:
        config = tomllib.load(file)
    camera_config = config["camera"]
    detection = config["detection"]
    sources = [camera_config["source"], *camera_config.get("alternates", [])]
    if args.source is not None:
        sources[0] = int(args.source) if args.source.isdecimal() else args.source
    timeout_ms = camera_config["timeout_ms"]
    if type(timeout_ms) is not int or not 100 <= timeout_ms <= 5000:
        raise ValueError("Camera timeout_ms must be an integer from 100 to 5000")
    if not 0 < detection["confidence"] <= 1 or not 0 < detection["max_target_jump"] <= 2:
        raise ValueError("Invalid detection confidence or continuity distance")
    controller = ProportionalController(Axis(**config["pan"]), Axis(**config["tilt"]), **config["tracking"])
    device = config["device"]
    mode = "mock" if args.demo else device["mode"]
    if mode not in ("mock", "http"):
        raise ValueError("device.mode must be mock or http")
    transport = MockServo(*controller.angles) if mode == "mock" else HttpServo(
        device["url"], device["timeout"], device["retries"])
    service = TrackingService(controller, transport)
    target = Target(detection["max_target_jump"], controller.lost_seconds)
    detector = camera = endpoint = None
    index = count = 0
    previous = monotonic()
    demo_start = previous
    fps = 0.0
    last_summary = None
    auto_arm = mode == "mock"

    def open_camera():
        service.camera_state("opening")
        try:
            source = Camera(sources[index], timeout_ms)
        except RuntimeError as exc:
            service.camera_state("error")
            logging.error("%s", exc)
            if args.headless:
                raise
            return None
        return source

    try:
        if args.demo:
            service.camera_state("ready")
            service.arm(demo_start)
        else:
            detector = FaceDetector((args.config.parent / detection["model"]).resolve(), detection["confidence"])
            camera = open_camera()
        if not args.no_api:
            endpoint = server(config["api"]["port"], tracker=service)
            Thread(target=endpoint.serve_forever, daemon=True).start()
            logging.info("Tracker API http://127.0.0.1:%s/v1/status", endpoint.server_port)
        while not args.frames or count < args.frames:
            if args.demo:
                now = demo_start + count / 20
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                face = demo_face(count / 20)
            elif camera:
                try:
                    frame = camera.read()
                except RuntimeError as exc:
                    service.camera_state("error")
                    camera.close()
                    camera = None
                    logging.error("%s", exc)
                    if args.headless:
                        raise
                    continue
                now = monotonic()
                height, width = frame.shape[:2]
                if service.camera != "ready":
                    service.camera_state("ready")
                    if auto_arm:
                        service.arm(now)
                        auto_arm = False
                face = target.select(detector.detect(frame, now), width, height, now)
            else:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                now, face = monotonic(), None
            height, width = frame.shape[:2]
            service.step(face, width, height, now)
            status = service.snapshot()
            current = monotonic()
            fps = .9 * fps + .1 / max(.001, current - previous)
            previous = current
            if args.headless:
                if status["state"] != last_summary:
                    logging.info("%s dx/dy=%s", status["state"], status["offset_px"])
                    last_summary = status["state"]
            else:
                overlay(frame, status, fps)
                if status["camera"] == "error" or status["fault"]:
                    cv2.putText(frame, "Connection issue - check terminal, C to reopen / E to arm",
                                (12, 130), cv2.FONT_HERSHEY_SIMPLEX, .47, (0, 140, 255), 2)
                cv2.imshow("CongYou Face Tracking", frame)
                key = cv2.waitKey(30 if args.demo or not camera else 1) & 255
                if key in (ord("q"), 27) or cv2.getWindowProperty("CongYou Face Tracking", cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key == ord(" "):
                    service.stop()
                if key == ord("e"):
                    service.arm(now if args.demo else None)
                if key == ord("c") and not args.demo:
                    service.camera_state("opening")
                    if camera:
                        camera.close()
                    index = (index + 1) % len(sources)
                    target = Target(detection["max_target_jump"], controller.lost_seconds)
                    camera = open_camera()
            count += 1
            if args.demo and not args.headless:
                sleep(.015)
        if args.headless:
            print(f"Processed {count} frames; final state={service.snapshot()['state']}", flush=True)
    finally:
        service.camera_state("closed")
        if endpoint:
            endpoint.shutdown()
            endpoint.server_close()
        if camera:
            camera.close()
        if detector:
            detector.close()
        if not args.headless:
            cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT)
    parser.add_argument("--source", help="override the primary camera index or HTTP(S) URL")
    parser.add_argument("--demo", action="store_true", help="synthetic faces, always mock")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--no-api", action="store_true")
    parser.add_argument("--mock-device", type=int, metavar="PORT")
    args = parser.parse_args()
    if args.frames < 0:
        parser.error("--frames must be non-negative")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        run(args)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        logging.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
