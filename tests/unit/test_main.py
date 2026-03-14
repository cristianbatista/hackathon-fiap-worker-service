"""Unit tests for on_message entry point in main."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestOnMessage:
    @pytest.mark.asyncio
    async def test_calls_process_job_with_db(self):
        from src.main import on_message

        mock_db = MagicMock()
        mock_process = AsyncMock()

        with (
            patch("src.main.SessionLocal", return_value=mock_db),
            patch("src.main.process_job", mock_process),
        ):
            await on_message("job-1", "user-1", "/path/video.mp4")

        mock_process.assert_called_once_with(
            "job-1", "user-1", "/path/video.mp4", mock_db
        )

    @pytest.mark.asyncio
    async def test_closes_db_on_success(self):
        from src.main import on_message

        mock_db = MagicMock()

        with (
            patch("src.main.SessionLocal", return_value=mock_db),
            patch("src.main.process_job", AsyncMock()),
        ):
            await on_message("job-1", "user-1", "/path/video.mp4")

        mock_db.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_closes_db_even_when_process_job_raises(self):
        from src.main import on_message

        mock_db = MagicMock()

        with (
            patch("src.main.SessionLocal", return_value=mock_db),
            patch("src.main.process_job", AsyncMock(side_effect=RuntimeError("crash"))),
        ):
            with pytest.raises(RuntimeError, match="crash"):
                await on_message("job-1", "user-1", "/path/video.mp4")

        mock_db.close.assert_called_once()
