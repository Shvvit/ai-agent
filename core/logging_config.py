from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path


_SECRET_PATTERNS = (
    (re.compile(r"(?i)(OPENROUTER_API_KEY\s*[=:]\s*)[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(authorization:\s*bearer\s+)[^\s]+"), r"\1[REDACTED]"),
    (re.compile(r"\bsk-or-v1-[A-Za-z0-9_-]{10,}\b"), "[REDACTED]"),
)


class SecretRedactionFilter(logging.Filter):
    """Redact common API credential formats before writing log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        for pattern, replacement in _SECRET_PATTERNS:
            message = pattern.sub(replacement, message)
        record.msg = message
        record.args = ()
        return True


def configure_logging(
    log_dir: str | Path = "data/logs",
    *,
    level: int = logging.INFO,
    console: bool = True,
) -> logging.Logger:
    """Configure rotating local logs without recording chat contents by default."""
    directory = Path(log_dir).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("astra")
    logger.setLevel(level)
    logger.propagate = False

    if any(getattr(handler, "_astra_managed", False) for handler in logger.handlers):
        return logger

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            directory / "astra.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
    ]
    if console:
        handlers.append(logging.StreamHandler())

    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactionFilter())
        setattr(handler, "_astra_managed", True)
        logger.addHandler(handler)
    return logger
