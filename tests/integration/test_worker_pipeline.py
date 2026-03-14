"""Integration test: full worker pipeline (T016b).

Uses a synthetic in-memory video. Does NOT require RabbitMQ or PostgreSQL —
all external dependencies are mocked.
"""

import uuid
import zipfile
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

from src.models.job_status import JobStatus


def _generate_video_bytes() -> bytes:
    """Generate a minimal MP4 in memory (1 second, 640x480, 30fps)."""
    import os
    import tempfile

    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    tmp.close()
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(tmp.name, fourcc, 30.0, (64, 64))
    for _ in range(30):
        writer.write(np.zeros((64, 64, 3), dtype=np.uint8))
    writer.release()
    with open(tmp.name, "rb") as f:
        data = f.read()
    os.unlink(tmp.name)
    return data


class TestWorkerPipeline:
    @pytest.mark.asyncio
    async def test_job_done_after_successful_processing(self, tmp_path):
        """End-to-end: PENDING job → extract frames → zip → DONE."""
        from src.services.processing_service import process_job

        # Write a synthetic video to tmp storage
        job_id = uuid.uuid4()
        user_id = uuid.uuid4()
        input_dir = tmp_path / str(job_id) / "input"
        input_dir.mkdir(parents=True)
        video_path = input_dir / "video.mp4"
        video_path.write_bytes(_generate_video_bytes())

        db = MagicMock()
        job = MagicMock()
        job.id = job_id
        job.user_id = user_id
        job.status = JobStatus.PENDING
        job.error_message = None
        job.result_path = None
        job.updated_at = datetime.now(UTC)
        db.get.return_value = job

        user = MagicMock()
        user.email = "owner@example.com"
        db.query.return_value.filter_by.return_value.first.return_value = user

        mock_publish = AsyncMock()

        with patch(
            "src.services.processing_service.publish_notification", mock_publish
        ):
            with patch("src.core.config.settings.storage_path", str(tmp_path)):
                await process_job(str(job_id), str(user_id), str(video_path), db)

        assert job.status == JobStatus.DONE
        assert job.result_path is not None

        # frames.zip must exist and contain at least one .jpg

        with zipfile.ZipFile(job.result_path) as zf:
            names = zf.namelist()
        assert len(names) >= 1
        assert all(n.endswith(".jpg") for n in names)

        # Notification must include user_email
        mock_publish.assert_called_once()
        assert "owner@example.com" in str(mock_publish.call_args)
        assert "DONE" in str(mock_publish.call_args)

    @pytest.mark.asyncio
    async def test_corrupted_video_sets_job_error(self, tmp_path):
        """End-to-end: corrupted video → job ERROR → notification with status ERROR."""
        from src.services.processing_service import process_job

        job_id = uuid.uuid4()
        user_id = uuid.uuid4()
        input_dir = tmp_path / str(job_id) / "input"
        input_dir.mkdir(parents=True)
        bad_video = input_dir / "bad.mp4"
        bad_video.write_bytes(b"this is not a valid video file")

        db = MagicMock()
        job = MagicMock()
        job.id = job_id
        job.user_id = user_id
        job.status = JobStatus.PENDING
        job.error_message = None
        job.result_path = None
        db.get.return_value = job

        user = MagicMock()
        user.email = "owner@example.com"
        db.query.return_value.filter_by.return_value.first.return_value = user

        mock_publish = AsyncMock()
        with patch(
            "src.services.processing_service.publish_notification", mock_publish
        ):
            with patch("src.core.config.settings.storage_path", str(tmp_path)):
                await process_job(str(job_id), str(user_id), str(bad_video), db)

        assert job.status == JobStatus.ERROR
        assert job.error_message is not None
        mock_publish.assert_called_once()
        assert "ERROR" in str(mock_publish.call_args)
