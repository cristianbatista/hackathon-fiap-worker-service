import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from src.consumers.base_consumer import publish_notification
from src.core.config import settings
from src.core.metrics import (
    active_jobs_gauge,
    job_processing_duration_seconds,
    jobs_processed_total,
)
from src.models.job import Job
from src.models.job_status import JobStatus
from src.models.user import User
from src.services.frame_extractor import extract_frames
from src.services.zip_builder import build_zip
from src.storage.file_storage import save_frames_zip

logger = logging.getLogger("worker-service")


async def process_job(job_id: str, user_id: str, file_path: str, db: Session) -> None:
    """Process a video job end-to-end.

    Steps:
      1. Idempotency check — skip if already DONE or ERROR.
      2. Set status = PROCESSING.
      3. Extract frames + build zip (with timeout).
      4. Save zip to storage.
      5. Set status = DONE, result_path.
      6. Resolve user_email from DB.
      7. Publish notification (DONE or ERROR).

    On any exception: set status = ERROR and publish ERROR notification.
    """
    job_uuid = uuid.UUID(job_id)
    job: Job | None = db.get(Job, job_uuid)

    if job is None:
        logger.error("Job not found", extra={"job_id": job_id})
        return

    # Idempotency guard
    if job.status in (JobStatus.DONE, JobStatus.ERROR):
        logger.info(
            "Job already terminal — skipping",
            extra={"job_id": job_id, "status": job.status},
        )
        return

    def _resolve_email() -> str:
        user = db.query(User).filter_by(id=uuid.UUID(user_id)).first()
        if user:
            return user.email
        return ""

    start_time = datetime.now(UTC)
    active_jobs_gauge.inc()

    try:
        # Mark as PROCESSING
        job.status = JobStatus.PROCESSING
        job.updated_at = datetime.now(UTC)
        db.commit()
        logger.info("Job started", extra={"job_id": job_id})

        # Extract + zip with timeout
        frames, zip_bytes = await asyncio.wait_for(
            _extract_and_zip(file_path),
            timeout=settings.worker_timeout_seconds,
        )

        # Persist zip
        result_path = save_frames_zip(job_uuid, zip_bytes)

        # Mark as DONE
        job.status = JobStatus.DONE
        job.result_path = result_path
        job.error_message = None
        job.updated_at = datetime.now(UTC)
        db.commit()

        duration = (datetime.now(UTC) - start_time).total_seconds()
        job_processing_duration_seconds.observe(duration)
        jobs_processed_total.labels(status="success").inc()

        user_email = _resolve_email()
        await publish_notification(
            job_id=job_id,
            user_id=user_id,
            user_email=user_email,
            status="DONE",
        )
        logger.info(
            "Job done",
            extra={"job_id": job_id, "duration_ms": int(duration * 1000)},
        )

    except Exception as exc:  # noqa: BLE001
        duration = (datetime.now(UTC) - start_time).total_seconds()
        job_processing_duration_seconds.observe(duration)
        jobs_processed_total.labels(status="error").inc()

        job.status = JobStatus.ERROR
        job.error_message = str(exc)
        job.updated_at = datetime.now(UTC)
        db.commit()

        user_email = _resolve_email()
        await publish_notification(
            job_id=job_id,
            user_id=user_id,
            user_email=user_email,
            status="ERROR",
            error_message=str(exc),
        )
        logger.error(
            "Job failed",
            extra={"job_id": job_id, "duration_ms": int(duration * 1000)},
        )
    finally:
        active_jobs_gauge.dec()


async def _extract_and_zip(file_path: str) -> tuple:
    """Run CPU-bound extraction in executor to avoid blocking event loop."""
    loop = asyncio.get_running_loop()
    frames = await loop.run_in_executor(
        None, extract_frames, file_path, settings.frames_per_second
    )
    zip_bytes = await loop.run_in_executor(None, build_zip, frames)
    return frames, zip_bytes
