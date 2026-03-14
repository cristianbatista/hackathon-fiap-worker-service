"""Unit tests for file_storage module."""

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from src.storage.file_storage import (
    StorageUnavailableError,
    get_input_path,
    save_frames_zip,
)


class TestGetInputPath:
    def test_returns_file_path_when_input_dir_has_file(self, tmp_path):
        job_id = uuid.uuid4()
        input_dir = tmp_path / str(job_id) / "input"
        input_dir.mkdir(parents=True)
        video = input_dir / "video.mp4"
        video.write_bytes(b"fake video")

        with patch("src.storage.file_storage.settings") as mock_settings:
            mock_settings.storage_path = str(tmp_path)
            result = get_input_path(job_id)

        assert result == str(video)

    def test_raises_when_input_directory_missing(self, tmp_path):
        job_id = uuid.uuid4()

        with patch("src.storage.file_storage.settings") as mock_settings:
            mock_settings.storage_path = str(tmp_path)
            with pytest.raises(
                StorageUnavailableError, match="Input directory not found"
            ):
                get_input_path(job_id)

    def test_raises_when_input_directory_is_empty(self, tmp_path):
        job_id = uuid.uuid4()
        input_dir = tmp_path / str(job_id) / "input"
        input_dir.mkdir(parents=True)

        with patch("src.storage.file_storage.settings") as mock_settings:
            mock_settings.storage_path = str(tmp_path)
            with pytest.raises(
                StorageUnavailableError, match="No files in input directory"
            ):
                get_input_path(job_id)


class TestSaveFramesZip:
    def test_saves_zip_and_returns_absolute_path(self, tmp_path):
        job_id = uuid.uuid4()
        zip_bytes = b"PK fake zip content"

        with patch("src.storage.file_storage.settings") as mock_settings:
            mock_settings.storage_path = str(tmp_path)
            result = save_frames_zip(job_id, zip_bytes)

        assert result.endswith("frames.zip")
        assert Path(result).read_bytes() == zip_bytes

    def test_raises_storage_unavailable_on_oserror(self, tmp_path):
        job_id = uuid.uuid4()

        with patch("src.storage.file_storage.settings") as mock_settings:
            mock_settings.storage_path = str(tmp_path)
            with patch("pathlib.Path.write_bytes", side_effect=OSError("disk full")):
                with pytest.raises(StorageUnavailableError, match="disk full"):
                    save_frames_zip(job_id, b"data")
