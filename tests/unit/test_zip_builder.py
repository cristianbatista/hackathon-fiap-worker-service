"""Unit tests for zip_builder — written BEFORE implementation (TDD)."""

import io
import zipfile

import numpy as np

from src.services.zip_builder import build_zip


class TestBuildZip:
    def _make_frames(self, count: int = 3) -> list:
        return [np.zeros((64, 64, 3), dtype=np.uint8) for _ in range(count)]

    def test_returns_bytes(self):
        frames = self._make_frames()
        result = build_zip(frames)
        assert isinstance(result, bytes)

    def test_result_is_valid_zip(self):
        frames = self._make_frames()
        result = build_zip(frames)
        buf = io.BytesIO(result)
        assert zipfile.is_zipfile(buf)

    def test_zip_contains_jpg_files(self):
        frames = self._make_frames(3)
        result = build_zip(frames)
        with zipfile.ZipFile(io.BytesIO(result)) as zf:
            names = zf.namelist()
        assert all(name.endswith(".jpg") for name in names)

    def test_zip_file_count_matches_frames(self):
        frames = self._make_frames(5)
        result = build_zip(frames)
        with zipfile.ZipFile(io.BytesIO(result)) as zf:
            names = zf.namelist()
        assert len(names) == 5

    def test_zip_files_named_sequentially(self):
        frames = self._make_frames(3)
        result = build_zip(frames)
        with zipfile.ZipFile(io.BytesIO(result)) as zf:
            names = sorted(zf.namelist())
        assert names == ["frame_0001.jpg", "frame_0002.jpg", "frame_0003.jpg"]

    def test_zip_files_are_non_empty(self):
        frames = self._make_frames(2)
        result = build_zip(frames)
        with zipfile.ZipFile(io.BytesIO(result)) as zf:
            for name in zf.namelist():
                assert len(zf.read(name)) > 0

    def test_empty_frames_list_returns_empty_zip(self):
        result = build_zip([])
        with zipfile.ZipFile(io.BytesIO(result)) as zf:
            assert zf.namelist() == []
