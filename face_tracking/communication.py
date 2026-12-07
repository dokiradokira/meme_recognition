"""Cloud-free device transport and protocol-compatible mock."""

import json
import logging
import time
from http.client import HTTPException
from threading import RLock
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class DeviceError(Exception):
    pass


class MockServo:
    def __init__(self, pan=90, tilt=90):
        self.angles = (pan, tilt)
        self.moving = False
        self.lock = RLock()

    def status(self):
        with self.lock:
            return dict(pan_deg=self.angles[0], tilt_deg=self.angles[1], moving=self.moving)

    def track(self, pan, tilt):
        with self.lock:
            self.angles = (pan, tilt)
            self.moving = True
            logging.info("MOCK track pan=%.2f tilt=%.2f", pan, tilt)
            return self.status()

    def stop(self):
        with self.lock:
            self.moving = False
            logging.info("MOCK stop at %s", self.angles)
            return self.status()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class HttpServo:
    def __init__(self, base_url, timeout=0.25, retries=1):
        url = urlsplit(base_url)
        if (url.scheme != "http" or not url.hostname or url.username or url.password
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("Device URL must be an HTTP origin such as http://192.168.1.50")
        if not 0.05 <= timeout <= 1 or retries not in (0, 1, 2):
            raise ValueError("Device timeout must be 0.05–1 s and retries must be 0–2")
        self.url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _request(self, route, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        request = Request(self.url + "/api/" + route, data=body,
                          headers={"Content-Type": "application/json"})
        for attempt in range(self.retries + 1):
            try:
                with self.opener.open(request, timeout=self.timeout) as response:
                    data = response.read(4097)
                if len(data) > 4096:
                    raise ValueError("oversized response")
                result = json.loads(data)
                if not isinstance(result, dict):
                    raise ValueError("invalid response")
                return result
            except HTTPError as exc:
                exc.close()
                if exc.code < 500 or attempt == self.retries:
                    raise DeviceError(f"{route}: HTTP {exc.code}") from exc
            except (OSError, ValueError, HTTPException) as exc:
                if attempt == self.retries:
                    raise DeviceError(f"{route}: {type(exc).__name__}") from exc
            time.sleep(0.03)

    def status(self):
        return self._request("status")

    def track(self, pan, tilt):
        return self._request("track", {"pan_deg": pan, "tilt_deg": tilt})

    def stop(self):
        return self._request("stop", {})
