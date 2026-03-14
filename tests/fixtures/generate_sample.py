"""Script to generate a synthetic test video fixture.

Run once: python tests/fixtures/generate_sample.py
"""

from pathlib import Path

import cv2
import numpy as np

OUTPUT = Path(__file__).parent / "sample.mp4"


def generate():
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT), fourcc, 30.0, (640, 480))
    for i in range(150):  # 5 seconds at 30fps
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Add a moving rectangle so frames differ
        x = int((i / 150) * 580)
        cv2.rectangle(frame, (x, 200), (x + 60, 280), (0, 255, 0), -1)
        writer.write(frame)
    writer.release()
    print(f"Generated: {OUTPUT}")


if __name__ == "__main__":
    generate()
