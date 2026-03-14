"""Unit tests for consumer configuration."""

from src.core.config import settings


class TestConsumerConfig:
    def test_settings_has_rabbitmq_url(self):
        assert hasattr(settings, "rabbitmq_url")
        assert settings.rabbitmq_url

    def test_settings_has_frames_per_second(self):
        assert hasattr(settings, "frames_per_second")
        assert isinstance(settings.frames_per_second, int)
        assert settings.frames_per_second >= 1

    def test_settings_has_worker_timeout(self):
        assert hasattr(settings, "worker_timeout_seconds")
        assert isinstance(settings.worker_timeout_seconds, int)
        assert settings.worker_timeout_seconds > 0

    def test_settings_has_metrics_port(self):
        assert hasattr(settings, "metrics_port")
        assert isinstance(settings.metrics_port, int)

    def test_settings_defaults(self):
        assert settings.frames_per_second == 1
        assert settings.worker_timeout_seconds == 120
        assert settings.metrics_port == 8001
