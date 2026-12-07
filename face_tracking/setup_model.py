"""Explicit one-time download of a checksum-pinned local model."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

URL = ("https://storage.googleapis.com/mediapipe-models/face_detector/"
       "blaze_face_short_range/float16/1/blaze_face_short_range.tflite")
SHA256 = "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f"
MODEL = Path(__file__).parent / "models" / "blaze_face_short_range.tflite"


def main():
    if MODEL.exists() and hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA256:
        print(f"Verified {MODEL}")
        return
    with urlopen(URL, timeout=20) as response:
        data = response.read(2_000_000)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("Model checksum mismatch")
    MODEL.parent.mkdir(exist_ok=True)
    temporary = MODEL.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(MODEL)
    print(f"Installed {MODEL}")


if __name__ == "__main__":
    main()
