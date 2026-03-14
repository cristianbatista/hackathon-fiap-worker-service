"""Unit tests for JSON logging utilities."""

import json
import logging
import sys

from src.core.logging import JSONFormatter, get_logger, setup_logging


def _make_record(msg="hello", level=logging.INFO, exc_info=None, **extra):
    record = logging.LogRecord(
        name="test",
        level=level,
        pathname="",
        lineno=0,
        msg=msg,
        args=(),
        exc_info=exc_info,
    )
    for k, v in extra.items():
        setattr(record, k, v)
    return record


class TestJSONFormatter:
    def test_format_returns_valid_json(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record("test message"))
        data = json.loads(result)
        assert data["message"] == "test message"
        assert data["service"] == "worker-service"
        assert data["level"] == "INFO"

    def test_format_includes_timestamp(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record())
        data = json.loads(result)
        assert "timestamp" in data

    def test_format_uses_trace_id_from_record(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record(trace_id="abc-123"))
        data = json.loads(result)
        assert data["trace_id"] == "abc-123"

    def test_format_generates_trace_id_when_absent(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record())
        data = json.loads(result)
        assert "trace_id" in data
        assert len(data["trace_id"]) > 0

    def test_format_includes_job_id_when_present(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record(job_id="job-42"))
        data = json.loads(result)
        assert data["job_id"] == "job-42"

    def test_format_omits_job_id_when_absent(self):
        formatter = JSONFormatter()
        result = formatter.format(_make_record())
        data = json.loads(result)
        assert "job_id" not in data

    def test_format_includes_exception_info(self):
        try:
            raise ValueError("boom")
        except ValueError:
            exc_info = sys.exc_info()
        formatter = JSONFormatter()
        result = formatter.format(_make_record(exc_info=exc_info))
        data = json.loads(result)
        assert "exception" in data
        assert "ValueError" in data["exception"]


class TestGetLogger:
    def test_returns_logger_instance(self):
        logger = get_logger("test.worker.unique1")
        assert isinstance(logger, logging.Logger)

    def test_logger_has_handler_attached(self):
        logger = get_logger("test.worker.unique2")
        assert len(logger.handlers) > 0

    def test_handler_uses_json_formatter(self):
        logger = get_logger("test.worker.unique3")
        assert isinstance(logger.handlers[0].formatter, JSONFormatter)

    def test_second_call_does_not_add_duplicate_handlers(self):
        name = "test.worker.dedup"
        logger = get_logger(name)
        count = len(logger.handlers)
        get_logger(name)
        assert len(logger.handlers) == count

    def test_propagation_disabled(self):
        logger = get_logger("test.worker.noprop")
        assert logger.propagate is False


class TestSetupLogging:
    def test_sets_root_logger_level(self):
        setup_logging("WARNING")
        assert logging.getLogger().level == logging.WARNING

    def test_default_level_is_info(self):
        setup_logging()
        assert logging.getLogger().level == logging.INFO

    def test_setup_twice_does_not_duplicate_handlers(self):
        setup_logging("DEBUG")
        root = logging.getLogger()
        count = len(root.handlers)
        setup_logging("DEBUG")
        assert len(root.handlers) == count
