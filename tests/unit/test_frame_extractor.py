"""Unit tests for frame_extractor — written BEFORE implementation (TDD)."""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from src.services.frame_extractor import VideoReadError, extract_frames


class TestExtractFrames:
    def test_returns_list_for_valid_video(self, tmp_video_path):
        frames = extract_frames(tmp_video_path, fps=1)
        assert isinstance(frames, list)
        assert len(frames) > 0

    def test_frames_are_numpy_arrays(self, tmp_video_path):
        frames = extract_frames(tmp_video_path, fps=1)
        for frame in frames:
            assert isinstance(frame, np.ndarray)
            assert frame.ndim == 3  # H x W x C

    def test_fps_controls_frame_count(self, tmp_video_path):
        frames_1fps = extract_frames(tmp_video_path, fps=1)
        frames_2fps = extract_frames(tmp_video_path, fps=2)
        # Higher fps should yield more frames (or at least the same)
        assert len(frames_2fps) >= len(frames_1fps)

    def test_raises_video_read_error_for_missing_file(self):
        with pytest.raises(VideoReadError):
            extract_frames("/nonexistent/path/video.mp4", fps=1)

    def test_raises_video_read_error_for_unreadable_file(self, tmp_path):
        bad_file = tmp_path / "bad.mp4"
        bad_file.write_bytes(b"not a video")
        with pytest.raises(VideoReadError):
            extract_frames(str(bad_file), fps=1)

    def test_cap_released_after_extraction(self, tmp_video_path):
        """Ensure VideoCapture is released even on success."""
        with patch("src.services.frame_extractor.cv2.VideoCapture") as mock_cap_cls:
            mock_cap = MagicMock()
            mock_cap.isOpened.return_value = True
            # Simulate reading 3 frames then end
            mock_cap.read.side_effect = [
                (True, np.zeros((480, 640, 3), dtype=np.uint8)),
                (True, np.zeros((480, 640, 3), dtype=np.uint8)),
                (False, None),
            ]
            mock_cap.get.return_value = 30.0  # video fps
            mock_cap_cls.return_value = mock_cap

            extract_frames("fake.mp4", fps=1)
            mock_cap.release.assert_called_once()

    def test_cap_released_on_error(self):
        with patch("src.services.frame_extractor.cv2.VideoCapture") as mock_cap_cls:
            mock_cap = MagicMock()
            mock_cap.isOpened.return_value = False
            mock_cap_cls.return_value = mock_cap

            with pytest.raises(VideoReadError):
                extract_frames("fake.mp4", fps=1)
            mock_cap.release.assert_called_once()


@pytest.fixture
def tmp_video_path(tmp_path):
    """Generate a minimal synthetic video file using cv2."""
    import cv2

    video_path = str(tmp_path / "test.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(video_path, fourcc, 30.0, (64, 64))
    for _ in range(30):  # 1 second of video at 30fps
        frame = np.zeros((64, 64, 3), dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return video_path
