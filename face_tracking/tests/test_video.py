from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import unittest

import cv2
import numpy as np

from face_tracking.vision import Camera


class CameraTests(unittest.TestCase):
    def test_opencv_reads_local_http_mjpeg_and_releases_it(self):
        ok, encoded = cv2.imencode(".jpg", np.zeros((96, 128, 3), dtype=np.uint8))
        self.assertTrue(ok)
        jpeg = encoded.tobytes()

        class Stream(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                try:
                    for _ in range(20):
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                except OSError:
                    pass

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Stream) as endpoint:
            Thread(target=endpoint.serve_forever, daemon=True).start()
            try:
                camera = Camera(f"http://127.0.0.1:{endpoint.server_port}/stream", 1200)
                try:
                    self.assertEqual(camera.read().shape, (96, 128, 3))
                finally:
                    camera.close()
                self.assertFalse(camera.capture.isOpened())
            finally:
                endpoint.shutdown()
