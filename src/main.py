import asyncio
import logging
import signal

from src.consumers.base_consumer import start_consumer
from src.core.config import settings
from src.core.database import SessionLocal
from src.core.logging import setup_logging
from src.core.metrics import start_metrics_server
from src.services.processing_service import process_job

logger = logging.getLogger("worker-service")


async def on_message(job_id: str, user_id: str, file_path: str) -> None:
    db = SessionLocal()
    try:
        await process_job(job_id, user_id, file_path, db)
    finally:
        db.close()


async def main() -> None:
    setup_logging(settings.log_level)
    start_metrics_server()
    logger.info(
        "Worker service starting", extra={"metrics_port": settings.metrics_port}
    )

    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()

    def _handle_signal():
        logger.info("Shutdown signal received")
        stop_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _handle_signal)

    await start_consumer(on_message, stop_event)
    logger.info("Worker service stopped")


if __name__ == "__main__":
    asyncio.run(main())
