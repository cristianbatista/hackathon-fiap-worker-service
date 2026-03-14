"""Unit tests for base_consumer: connection backoff, publish, and start_consumer."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.consumers.base_consumer import (
    _connect_with_backoff,
    publish_notification,
    start_consumer,
)


class TestConnectWithBackoff:
    @pytest.mark.asyncio
    async def test_succeeds_on_first_attempt(self):
        mock_temp = AsyncMock()
        mock_robust = AsyncMock()

        with (
            patch(
                "src.consumers.base_consumer.aio_pika.connect",
                AsyncMock(return_value=mock_temp),
            ),
            patch(
                "src.consumers.base_consumer.aio_pika.connect_robust",
                AsyncMock(return_value=mock_robust),
            ),
        ):
            result = await _connect_with_backoff()

        assert result is mock_robust
        mock_temp.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_retries_on_transient_failure(self):
        mock_robust = AsyncMock()
        call_count = 0

        async def flaky_connect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("refused")
            return AsyncMock()

        with (
            patch(
                "src.consumers.base_consumer.aio_pika.connect",
                side_effect=flaky_connect,
            ),
            patch(
                "src.consumers.base_consumer.aio_pika.connect_robust",
                AsyncMock(return_value=mock_robust),
            ),
            patch("asyncio.sleep", AsyncMock()),
        ):
            result = await _connect_with_backoff(max_attempts=5)

        assert result is mock_robust
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_raises_after_max_attempts(self):
        with (
            patch(
                "src.consumers.base_consumer.aio_pika.connect",
                AsyncMock(side_effect=ConnectionError("down")),
            ),
            patch("asyncio.sleep", AsyncMock()),
        ):
            with pytest.raises(ConnectionError, match="down"):
                await _connect_with_backoff(max_attempts=3)


class TestPublishNotification:
    @pytest.mark.asyncio
    async def test_publishes_correct_payload(self):
        mock_queue = MagicMock()
        mock_queue.name = "notifications"
        mock_exchange = AsyncMock()

        mock_channel = AsyncMock()
        mock_channel.declare_queue = AsyncMock(return_value=mock_queue)
        mock_channel.default_exchange = mock_exchange

        mock_conn = MagicMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=False)
        mock_conn.channel = AsyncMock(return_value=mock_channel)

        with patch(
            "src.consumers.base_consumer.aio_pika.connect_robust",
            AsyncMock(return_value=mock_conn),
        ):
            await publish_notification(
                job_id="job-1",
                user_id="user-1",
                user_email="u@e.com",
                status="DONE",
                error_message=None,
            )

        mock_exchange.publish.assert_called_once()
        published_msg = mock_exchange.publish.call_args[0][0]
        body = json.loads(published_msg.body.decode())
        assert body["job_id"] == "job-1"
        assert body["user_id"] == "user-1"
        assert body["status"] == "DONE"
        assert body["error_message"] is None

    @pytest.mark.asyncio
    async def test_publishes_error_message(self):
        mock_queue = MagicMock()
        mock_queue.name = "notifications"
        mock_exchange = AsyncMock()

        mock_channel = AsyncMock()
        mock_channel.declare_queue = AsyncMock(return_value=mock_queue)
        mock_channel.default_exchange = mock_exchange

        mock_conn = MagicMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=False)
        mock_conn.channel = AsyncMock(return_value=mock_channel)

        with patch(
            "src.consumers.base_consumer.aio_pika.connect_robust",
            AsyncMock(return_value=mock_conn),
        ):
            await publish_notification(
                job_id="job-2",
                user_id="user-2",
                user_email="u@e.com",
                status="ERROR",
                error_message="processing failed",
            )

        published_msg = mock_exchange.publish.call_args[0][0]
        body = json.loads(published_msg.body.decode())
        assert body["error_message"] == "processing failed"


class TestStartConsumer:
    def _make_mock_conn(self, mock_channel):
        mock_conn = MagicMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=False)
        mock_conn.channel = AsyncMock(return_value=mock_channel)
        return mock_conn

    @pytest.mark.asyncio
    async def test_starts_and_stops_on_event(self):
        mock_queue = AsyncMock()
        mock_channel = AsyncMock()
        mock_channel.declare_queue = AsyncMock(return_value=mock_queue)

        mock_conn = self._make_mock_conn(mock_channel)
        stop_event = asyncio.Event()
        stop_event.set()

        handler = AsyncMock()

        with patch(
            "src.consumers.base_consumer._connect_with_backoff",
            AsyncMock(return_value=mock_conn),
        ):
            await start_consumer(handler, stop_event)

        mock_channel.set_qos.assert_called_once()
        mock_channel.declare_exchange.assert_called_once()
        mock_queue.consume.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_callback_handles_valid_message(self):
        captured = {}
        mock_queue = AsyncMock()

        async def capture_consume(fn):
            captured["fn"] = fn

        mock_queue.consume = capture_consume

        mock_channel = AsyncMock()
        mock_channel.declare_queue = AsyncMock(return_value=mock_queue)

        mock_conn = self._make_mock_conn(mock_channel)
        stop_event = asyncio.Event()
        stop_event.set()

        handler = AsyncMock()

        with patch(
            "src.consumers.base_consumer._connect_with_backoff",
            AsyncMock(return_value=mock_conn),
        ):
            await start_consumer(handler, stop_event)

        assert "fn" in captured

        # Build a mock message with valid JSON body
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=None)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_msg = MagicMock()
        mock_msg.body = json.dumps(
            {"job_id": "j1", "user_id": "u1", "file_path": "/p/v.mp4"}
        ).encode()
        mock_msg.process = MagicMock(return_value=mock_ctx)

        await captured["fn"](mock_msg)

        handler.assert_called_once_with("j1", "u1", "/p/v.mp4")

    @pytest.mark.asyncio
    async def test_process_callback_nacks_invalid_message(self):
        captured = {}
        mock_queue = AsyncMock()

        async def capture_consume(fn):
            captured["fn"] = fn

        mock_queue.consume = capture_consume

        mock_channel = AsyncMock()
        mock_channel.declare_queue = AsyncMock(return_value=mock_queue)

        mock_conn = self._make_mock_conn(mock_channel)
        stop_event = asyncio.Event()
        stop_event.set()

        handler = AsyncMock()

        with patch(
            "src.consumers.base_consumer._connect_with_backoff",
            AsyncMock(return_value=mock_conn),
        ):
            await start_consumer(handler, stop_event)

        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=None)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        mock_msg = MagicMock()
        mock_msg.body = b"not valid json {"
        mock_msg.process = MagicMock(return_value=mock_ctx)
        mock_msg.nack = AsyncMock()

        await captured["fn"](mock_msg)

        mock_msg.nack.assert_called_once_with(requeue=False)
        handler.assert_not_called()
