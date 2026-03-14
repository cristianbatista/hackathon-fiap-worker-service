import io
import zipfile

import cv2
import numpy as np


def build_zip(frames: list[np.ndarray]) -> bytes:
    """Pack a list of frames into an in-memory zip of JPEG images.

    Args:
        frames: List of numpy arrays (H x W x C, BGR).

    Returns:
        Raw bytes of the zip archive containing frame_0001.jpg, frame_0002.jpg, ...
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for i, frame in enumerate(frames, start=1):
            _, encoded = cv2.imencode(".jpg", frame)
            zf.writestr(f"frame_{i:04d}.jpg", encoded.tobytes())
    return buf.getvalue()
