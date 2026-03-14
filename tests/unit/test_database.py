"""Unit tests for database session utilities."""

from unittest.mock import MagicMock, patch

import pytest

from src.core.database import get_db


class TestGetDb:
    def test_yields_session(self):
        mock_session = MagicMock()
        with patch("src.core.database.SessionLocal", return_value=mock_session):
            gen = get_db()
            db = next(gen)
            assert db is mock_session
            gen.close()

    def test_closes_session_after_use(self):
        mock_session = MagicMock()
        with patch("src.core.database.SessionLocal", return_value=mock_session):
            gen = get_db()
            next(gen)
            try:
                next(gen)
            except StopIteration:
                pass
        mock_session.close.assert_called_once()

    def test_closes_session_even_on_exception(self):
        mock_session = MagicMock()
        with patch("src.core.database.SessionLocal", return_value=mock_session):
            gen = get_db()
            next(gen)
            with pytest.raises(RuntimeError, match="boom"):
                gen.throw(RuntimeError("boom"))
        mock_session.close.assert_called_once()
