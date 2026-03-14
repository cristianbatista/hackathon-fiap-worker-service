import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from src.core.config import settings

QUEUE_NAME = "video.processing"
DLX_NAME = "video.dlx"
NOTIFICATIONS_QUEUE = "notifications"

logger = logging.getLogger("worker-service")

MessageHandler = Callable[[str, str, str], Awaitable[None]]


async def _connect_with_backoff(
    max_attempts: int = 10,
) -> aio_pika.abc.AbstractRobustConnection:
    delay = 1.0
    for attempt in range(1, max_attempts + 1):
        try:
            # Use connect (not connect_robust) here to avoid unawaited
            # RobustConnection.close() warnings on failed attempts.
            # connect_robust is used inside start_consumer for auto-reconnect.
            conn = await aio_pika.connect(settings.rabbitmq_url)
            await conn.close()
            # Broker is reachable — now create the robust connection
            return await aio_pika.connect_robust(settings.rabbitmq_url)
        except Exception as exc:  # noqa: BLE001
            if attempt == max_attempts:
                raise
            logger.warning(
                "Broker connection failed (attempt %d/%d): %s — retrying in %.1fs",
                attempt,
                max_attempts,
                exc,
                delay,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60.0)
    raise RuntimeError("Unreachable")  # pragma: no cover


async def publish_notification(
    job_id: str,
    user_id: str,
    user_email: str,
    status: str,
    error_message: str | None = None,
) -> None:
    payload = {
        "job_id": job_id,
        "user_id": user_id,
        "user_email": user_email,
        "status": status,
        "error_message": error_message,
    }
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        queue = await channel.declare_queue(NOTIFICATIONS_QUEUE, durable=True)
        await channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(payload).encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key=queue.name,
        )
    logger.info("Notification published", extra={"job_id": job_id, "status": status})


async def start_consumer(on_message: MessageHandler, stop_event: asyncio.Event) -> None:
    """Start consuming from video.processing queue until stop_event is set."""
    connection = await _connect_with_backoff()

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=settings.prefetch_count)

        # Declare dead-letter exchange
        await channel.declare_exchange(
            DLX_NAME, aio_pika.ExchangeType.DIRECT, durable=True
        )

        queue = await channel.declare_queue(
            QUEUE_NAME,
            durable=True,
            arguments={"x-dead-letter-exchange": DLX_NAME},
        )

        async def _process(message: AbstractIncomingMessage) -> None:
            async with message.process(requeue=True):
                try:
                    body = json.loads(message.body.decode())
                    job_id = body["job_id"]
                    user_id = body["user_id"]
                    file_path = body["file_path"]
                    await on_message(job_id, user_id, file_path)
                except (KeyError, json.JSONDecodeError) as exc:
                    logger.error("Invalid message format: %s", exc)
                    await message.nack(requeue=False)

        await queue.consume(_process)
        logger.info("Worker consumer started — listening on '%s'", QUEUE_NAME)
        await stop_event.wait()
        logger.info("Stop event received — shutting down consumer")
