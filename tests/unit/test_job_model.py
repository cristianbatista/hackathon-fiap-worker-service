"""Unit tests for Job SQLAlchemy model."""

import uuid
from datetime import datetime

from src.models.job import Job
from src.models.job_status import JobStatus


class TestJobModel:
    def test_creates_job_with_required_fields(self):
        user_id = uuid.uuid4()
        job = Job(user_id=user_id, filename="video.mp4", file_size_bytes=1024)
        assert job.filename == "video.mp4"
        assert job.file_size_bytes == 1024
        assert job.user_id == user_id

    def test_default_status_is_pending(self):
        job = Job(user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0)
        assert job.status == JobStatus.PENDING

    def test_default_error_message_is_none(self):
        job = Job(user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0)
        assert job.error_message is None

    def test_default_result_path_is_none(self):
        job = Job(user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0)
        assert job.result_path is None

    def test_auto_generates_uuid_id(self):
        job = Job(user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0)
        assert isinstance(job.id, uuid.UUID)

    def test_uses_explicit_id_when_provided(self):
        explicit_id = uuid.uuid4()
        job = Job(
            user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0, id=explicit_id
        )
        assert job.id == explicit_id

    def test_timestamps_set_on_creation(self):
        job = Job(user_id=uuid.uuid4(), filename="x.mp4", file_size_bytes=0)
        assert isinstance(job.created_at, datetime)
        assert isinstance(job.updated_at, datetime)

    def test_custom_status_accepted(self):
        job = Job(
            user_id=uuid.uuid4(),
            filename="x.mp4",
            file_size_bytes=0,
            status=JobStatus.DONE,
        )
        assert job.status == JobStatus.DONE

    def test_error_message_stored(self):
        job = Job(
            user_id=uuid.uuid4(),
            filename="x.mp4",
            file_size_bytes=0,
            error_message="something failed",
        )
        assert job.error_message == "something failed"

    def test_result_path_stored(self):
        job = Job(
            user_id=uuid.uuid4(),
            filename="x.mp4",
            file_size_bytes=0,
            result_path="/data/output/frames.zip",
        )
        assert job.result_path == "/data/output/frames.zip"
