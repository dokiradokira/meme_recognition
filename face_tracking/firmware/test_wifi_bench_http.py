"""Exercise the Wi-Fi bench firmware with the USB serial monitor closed."""

import argparse
import time

from face_tracking.communication import HttpServo


def verify(device, count=60, interval=0.12):
    initial = device.status()
    if initial.get("mode") != "wifi-bench" or initial.get("moving") is not False:
        raise ValueError("Target must be running the Wi-Fi bench firmware")
    if initial["active"]:
        raise ValueError("Stop any other tracker before the test")
    try:
        for index in range(count):
            start = time.monotonic()
            angle = 89 if index % 2 == 0 else 91
            reply = device.track(angle, 90)
            if (reply["pan_deg"] != angle or not reply["active"]
                    or reply["accepted"] != initial["accepted"] + index + 1):
                raise RuntimeError(f"Unexpected acknowledgement for command {index + 1}")
            time.sleep(max(0, interval - (time.monotonic() - start)))
        time.sleep(1.1)
        if device.status()["active"]:
            raise RuntimeError("Bench watchdog did not stop after the command stream")
        device.track(90, 90)
    finally:
        if device.stop()["active"]:
            raise RuntimeError("Bench did not acknowledge stop")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Board HTTP origin, such as http://172.20.10.5")
    args = parser.parse_args()
    verify(HttpServo(args.url, timeout=.25, retries=0))
    print("60 consecutive acknowledgements, watchdog and stop verified.")
