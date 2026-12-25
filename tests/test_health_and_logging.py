from __future__ import annotations

import logging

from core.health import collect_health
from core.logging_config import SecretRedactionFilter, configure_logging


def test_health_snapshot_reports_local_resources(tmp_path):
    snapshot = collect_health(tmp_path)

    assert snapshot.cpu_percent >= 0
    assert snapshot.memory_total_bytes > 0
    assert snapshot.disk_total_bytes > 0
    assert 0 <= snapshot.memory_percent <= 100
    assert 0 <= snapshot.disk_percent <= 100


def test_secret_filter_redacts_openrouter_key():
    record = logging.LogRecord(
        "astra", logging.INFO, __file__, 1,
        "OPENROUTER_API_KEY=%s", ("sk-or-v1-1234567890abcdef",), None
    )

    assert SecretRedactionFilter().filter(record)
    assert "1234567890abcdef" not in record.getMessage()
    assert "[REDACTED]" in record.getMessage()


def test_logging_creates_rotating_log_file(tmp_path):
    logger = configure_logging(tmp_path, console=False)
    logger.info("Astra test log")

    log_file = tmp_path / "astra.log"
    assert log_file.exists()
    assert "Astra test log" in log_file.read_text(encoding="utf-8")
