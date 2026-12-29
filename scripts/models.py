"""Explicit, hash-checked download from upstream. Never ships weights in Git."""
import argparse
import hashlib
from urllib.request import urlopen
from ai_engine.vision import MODELS, FILES

REV = "48b10fa505aeb51fbd127fc60a5c660040e823b7"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--research", action="store_true", required=True,
                        help="Install candidates for non-production evaluation")
    parser.parse_args()
    MODELS.mkdir(exist_ok=True,parents=True)
    for name, expected in FILES.items():
        directory = "face_detection_yunet" if "yunet" in name else "face_recognition_sface"
        url = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{REV}/models/{directory}/{name}"
        with urlopen(url, timeout=90) as response:
            data = response.read(45_000_000)
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit("Unexpected content for "+name)
        (MODELS / name).write_bytes(data)
        print("Verified",name)


if __name__ == "__main__":
    main()
