import prometheus_client

from src.core.config import settings

jobs_processed_total = prometheus_client.Counter(
    "jobs_processed_total",
    "Total number of jobs processed",
    ["status"],
)

job_processing_duration_seconds = prometheus_client.Histogram(
    "job_processing_duration_seconds",
    "Time spent processing a job",
    buckets=[1, 5, 10, 30, 60, 120, 300, 600],
)

active_jobs_gauge = prometheus_client.Gauge(
    "active_jobs_gauge",
    "Number of jobs currently being processed",
)


def start_metrics_server() -> None:
    prometheus_client.start_http_server(settings.metrics_port)
