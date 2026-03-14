import logging
from pathlib import Path
from uuid import UUID

from src.core.config import settings

logger = logging.getLogger("worker-service")


class StorageUnavailableError(Exception):
    """Raised when the file storage backend cannot perform the requested I/O."""


def get_input_path(job_id: UUID) -> str:
    """Return the input video directory for the given job.

    Raises StorageUnavailableError if the directory does not exist.
    """
    input_dir = Path(settings.storage_path) / str(job_id) / "input"
    if not input_dir.exists():
        raise StorageUnavailableError(f"Input directory not found: {input_dir}")
    entries = list(input_dir.iterdir())
    if not entries:
        raise StorageUnavailableError(f"No files in input directory: {input_dir}")
    return str(entries[0])


def save_frames_zip(job_id: UUID, zip_bytes: bytes) -> str:
    """Persist the frames zip to the output directory.

    Returns the absolute path of the saved file.
    Raises StorageUnavailableError on any I/O failure.
    """
    output_dir = Path(settings.storage_path) / str(job_id) / "output"
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        target_path = output_dir / "frames.zip"
        target_path.write_bytes(zip_bytes)
        logger.info(
            "Frames zip saved", extra={"job_id": str(job_id), "path": str(target_path)}
        )
        return str(target_path)
    except OSError as exc:
        logger.error("Storage write failed: %s", exc, extra={"job_id": str(job_id)})
        raise StorageUnavailableError(f"Could not write zip: {exc}") from exc
