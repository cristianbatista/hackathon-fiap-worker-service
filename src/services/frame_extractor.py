import logging

import cv2
import numpy as np

logger = logging.getLogger("worker-service")


class VideoReadError(Exception):
    """Raised when the video file cannot be opened or read."""


def extract_frames(video_path: str, fps: int) -> list[np.ndarray]:
    """Extract frames from a video file at the given fps rate.

    Args:
        video_path: Absolute path to the video file.
        fps: Number of frames to capture per second of video.

    Returns:
        List of numpy arrays, each representing a frame (H x W x C, BGR).

    Raises:
        VideoReadError: If the file cannot be opened or read.
    """
    cap = cv2.VideoCapture(video_path)
    try:
        if not cap.isOpened():
            raise VideoReadError(f"Cannot open video: {video_path}")

        video_fps = cap.get(cv2.CAP_PROP_FPS)
        if video_fps <= 0:
            raise VideoReadError(f"Invalid video FPS for: {video_path}")

        # How many native frames to skip between captures
        frame_interval = max(1, int(round(video_fps / fps)))

        frames: list[np.ndarray] = []
        frame_index = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_index % frame_interval == 0:
                frames.append(frame)
            frame_index += 1

        if not frames:
            raise VideoReadError(f"No frames extracted from: {video_path}")

        logger.info(
            "Frames extracted",
            extra={"frames_count": len(frames), "source": video_path},
        )
        return frames
    finally:
        cap.release()
