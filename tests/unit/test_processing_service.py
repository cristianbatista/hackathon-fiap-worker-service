"""Unit tests for processing_service — written BEFORE implementation (TDD)."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.models.job_status import JobStatus


def _make_job(status: JobStatus = JobStatus.PENDING) -> MagicMock:
    job = MagicMock()
    job.id = uuid.uuid4()
    job.user_id = uuid.uuid4()
    job.status = status
    job.filename = "test.mp4"
    job.error_message = None
    job.result_path = None
    job.updated_at = datetime.now(UTC)
    return job


def _make_user(email: str = "user@example.com") -> MagicMock:
    user = MagicMock()
    user.id = uuid.uuid4()
    user.email = email
    return user


class TestProcessJob:
    @pytest.mark.asyncio
    async def test_successful_processing_sets_status_done(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = _make_user()
        db.get.return_value = job
        db.query.return_value.filter_by.return_value.first.return_value = user

        with (
            patch(
                "src.services.processing_service.extract_frames",
                return_value=[MagicMock()],
            ),
            patch("src.services.processing_service.build_zip", return_value=b"zip"),
            patch(
                "src.services.processing_service.save_frames_zip",
                return_value="/path/frames.zip",
            ),
            patch(
                "src.services.processing_service.publish_notification",
                new_callable=AsyncMock,
            ),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        assert job.status == JobStatus.DONE
        assert job.result_path == "/path/frames.zip"
        db.commit.assert_called()

    @pytest.mark.asyncio
    async def test_failed_extraction_sets_status_error(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = _make_user()
        db.get.return_value = job
        db.query.return_value.filter_by.return_value.first.return_value = user

        with (
            patch(
                "src.services.processing_service.extract_frames",
                side_effect=Exception("cv2 error"),
            ),
            patch(
                "src.services.processing_service.publish_notification",
                new_callable=AsyncMock,
            ),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        assert job.status == JobStatus.ERROR
        assert job.error_message is not None
        db.commit.assert_called()

    @pytest.mark.asyncio
    async def test_idempotency_done_job_skipped(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.DONE)
        db.get.return_value = job

        with patch("src.services.processing_service.extract_frames") as mock_extract:
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)
            mock_extract.assert_not_called()

    @pytest.mark.asyncio
    async def test_idempotency_error_job_skipped(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.ERROR)
        db.get.return_value = job

        with patch("src.services.processing_service.extract_frames") as mock_extract:
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)
            mock_extract.assert_not_called()

    @pytest.mark.asyncio
    async def test_publish_notification_called_on_success(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = _make_user("owner@example.com")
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
                return_value="/p/frames.zip",
            ),
            patch("src.services.processing_service.publish_notification", mock_publish),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        mock_publish.assert_called_once()
        call_kwargs = mock_publish.call_args
        assert (
            call_kwargs.kwargs.get("status") == "DONE" or call_kwargs.args[3] == "DONE"
        )
        assert "owner@example.com" in str(call_kwargs)

    @pytest.mark.asyncio
    async def test_publish_notification_called_on_error(self):
        from src.services.processing_service import process_job

        db = MagicMock()
        job = _make_job(JobStatus.PENDING)
        user = _make_user("owner@example.com")
        db.get.return_value = job
        db.query.return_value.filter_by.return_value.first.return_value = user

        mock_publish = AsyncMock()
        with (
            patch(
                "src.services.processing_service.extract_frames",
                side_effect=Exception("boom"),
            ),
            patch("src.services.processing_service.publish_notification", mock_publish),
        ):
            await process_job(str(job.id), str(job.user_id), "/path/video.mp4", db)

        mock_publish.assert_called_once()
        call_kwargs = mock_publish.call_args
        assert "ERROR" in str(call_kwargs)
