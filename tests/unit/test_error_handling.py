"""Unit tests for error handling edge cases."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.models.job_status import JobStatus
from src.storage.file_storage import StorageUnavailableError


def _make_job(status=JobStatus.PENDING):
    job = MagicMock()
    job.id = uuid.uuid4()
    job.user_id = uuid.uuid4()
    job.status = status
    job.filename = "test.mp4"
    job.error_message = None
    job.result_path = None
    job.updated_at = datetime.now(UTC)
    return job


class TestErrorHandling:
    @pytest.mark.asyncio
    async def test_storage_error_sets_job_to_error(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = MagicMock()
        user.email = "u@e.com"
        db.get.return_value = job
        db.query.return_value.filter_by.return_value.first.return_value = user

        mock_publish = AsyncMock()
        with (
            patch(
                "src.services.processing_service.extract_frames",
                return_value=[MagicMock()],
            ),
            patch("src.services.processing_service.build_zip", return_value=b"zip"),
            patch(
                "src.services.processing_service.save_frames_zip",
                side_effect=StorageUnavailableError("disk full"),
            ),
            patch("src.services.processing_service.publish_notification", mock_publish),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        assert job.status == JobStatus.ERROR
        assert "disk full" in (job.error_message or "")

    @pytest.mark.asyncio
    async def test_error_message_does_not_include_stack_trace(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = MagicMock()
        user.email = "u@e.com"
        db.get.return_value = job
        db.query.return_value.filter_by.return_value.first.return_value = user

        with (
            patch(
                "src.services.processing_service.extract_frames",
                side_effect=Exception("some internal error"),
            ),
            patch(
                "src.services.processing_service.publish_notification",
                new_callable=AsyncMock,
            ),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        assert job.status == JobStatus.ERROR
        # error_message should be a short description, not a traceback
        assert "Traceback" not in (job.error_message or "")
