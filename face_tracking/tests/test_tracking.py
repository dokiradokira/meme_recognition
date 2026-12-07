import json
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from face_tracking.api import server
from face_tracking.communication import DeviceError, HttpServo, MockServo
from face_tracking.control import Axis, Face, ProportionalController, Target, offsets
from face_tracking.service import TrackingService


def controller(direction=1):
    axis = Axis(87, 93, 90, 8, .12, 2, direction)
    return ProportionalController(axis, axis, .4, .8, .1)


class TrackingTests(unittest.TestCase):
    def test_offsets(self):
        self.assertEqual(offsets(Face(48, 32, 32, 16), 256, 160),
                         ((-64, -40), (-.5, -.5)))

    def test_direction_smoothing_clamp_and_deadband(self):
        control = controller()
        self.assertEqual(control.update((-.5, .5), 0), (88.4, 91.6))
        self.assertIsNone(control.update((-.5, .5), .04))
        control.angles = (88.4, 91.6)
        self.assertEqual(control.update((-1, 1), .2), (87, 93))
        control.angles = (87, 93)
        self.assertIsNone(control.update((.1, -.1), .4))
        self.assertEqual(control.state, "centered")
        self.assertEqual(control.update((1, -1), .6), (89, 91))
        self.assertEqual(controller(-1).update((.5, 0), 0), (88.4, 90))

    def test_target_loss_holds_then_stops_once_and_can_reacquire(self):
        control = controller()
        control.update((.5, 0), 1)
        self.assertIsNone(control.update(None, 1.4))
        self.assertEqual(control.state, "holding")
        self.assertEqual(control.update(None, 1.9), "stop")
        self.assertIsNone(control.update(None, 2.0))
        self.assertEqual(control.state, "lost")
        self.assertEqual(control.update((-.5, 0), 2.2), (88.4, 90))

    def test_target_continuity_skips_new_face_until_timeout(self):
        target = Target(.5, .8)
        a, b = Face(65, 200, 80, 80), Face(440, 200, 100, 100)
        self.assertIs(target.select([a], 640, 480, 0), a)
        self.assertIs(target.select([b, a], 640, 480, .2), a)
        self.assertIsNone(target.select([b], 640, 480, .5))
        self.assertIs(target.select([b], 640, 480, 1.1), b)

    def test_communication_fault_latches_and_estop_requires_explicit_arm(self):
        class Broken(MockServo):
            attempts = 0
            stops = 0

            def track(self, *args):
                self.attempts += 1
                raise DeviceError("offline")

            def stop(self):
                self.stops += 1
                raise DeviceError("offline")

        dev = Broken()
        service = TrackingService(controller(), dev)
        self.assertFalse(service.arm(0))
        service.camera_state("ready")
        self.assertTrue(service.arm(0))
        face = Face(430, 200, 80, 80)
        service.step(face, 640, 480, .1)
        service.step(face, 640, 480, .3)
        self.assertEqual((dev.attempts, dev.stops), (1, 1))
        self.assertEqual(service.snapshot()["state"], "fault")
        self.assertTrue(service.arm(.4))
        self.assertTrue(service.snapshot()["enabled"])
        service.stop()
        service.step(face, 640, 480, .6)
        self.assertEqual(dev.attempts, 1)

    def test_simulated_left_right_center_and_lost(self):
        mock = MockServo()
        service = TrackingService(controller(), mock)
        service.camera_state("ready")
        service.arm(0)
        service.step(Face(100, 200, 80, 80), 640, 480, .1)
        left = mock.angles[0]
        self.assertLess(left, 90)
        service.step(Face(460, 200, 80, 80), 640, 480, .3)
        self.assertGreater(mock.angles[0], left)
        service.step(Face(280, 200, 80, 80), 640, 480, .5)
        self.assertEqual(service.snapshot()["state"], "centered")
        angles = mock.angles
        service.step(None, 640, 480, .8)
        self.assertEqual(service.snapshot()["state"], "holding")
        service.step(None, 640, 480, 1.4)
        self.assertEqual(service.snapshot()["state"], "lost")
        self.assertEqual(mock.angles, angles)
        self.assertFalse(mock.moving)


class HttpTests(unittest.TestCase):
    def start_server(self, endpoint):
        Thread(target=endpoint.serve_forever, daemon=True).start()
        self.addCleanup(endpoint.server_close)
        self.addCleanup(endpoint.shutdown)
        return f"http://127.0.0.1:{endpoint.server_port}"

    def test_mock_protocol_http(self):
        base = self.start_server(server(0, mock=MockServo()))
        device = HttpServo(base)
        self.assertEqual(device.status()["pan_deg"], 90)
        self.assertEqual(device.track(92, 88)["tilt_deg"], 88)
        self.assertFalse(device.stop()["moving"])
        with self.assertRaises(DeviceError):
            device.track(-1, 90)

    def test_retry_is_bounded(self):
        class Unavailable(BaseHTTPRequestHandler):
            calls = 0

            def do_GET(self):
                type(self).calls += 1
                self.send_error(503)

            def log_message(self, *_):
                pass

        base = self.start_server(ThreadingHTTPServer(("127.0.0.1", 0), Unavailable))
        with self.assertRaises(DeviceError):
            HttpServo(base, retries=1).status()
        self.assertEqual(Unavailable.calls, 2)

    def test_local_api_stop_and_enable(self):
        tracker = TrackingService(controller(), MockServo())
        tracker.camera_state("ready")
        base = self.start_server(server(0, tracker=tracker))
        headers = {"Content-Type": "application/json", "X-Tracking-Control": "1"}
        with urlopen(Request(base + "/v1/tracking", b'{"enabled":true}', headers), timeout=2) as response:
            self.assertTrue(json.load(response)["enabled"])
        with urlopen(Request(base + "/v1/stop", b"{}", headers), timeout=2) as response:
            self.assertFalse(json.load(response)["enabled"])
        with urlopen(base + "/v1/status", timeout=2) as response:
            self.assertEqual(json.load(response)["camera"], "ready")
        with self.assertRaises(HTTPError) as denied:
            urlopen(Request(base + "/v1/tracking", b'{"enabled":true}', headers | {"Origin": "http://example.test"}), timeout=2)
        denied.exception.close()


if __name__ == "__main__":
    unittest.main()
