import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    """Emit approved fields only; never serialize exception messages or request URLs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, str | int | float] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for name in ("request_id", "method", "status", "duration_ms"):
            value = getattr(record, name, None)
            if isinstance(value, str | int | float):
                payload[name] = value
        return json.dumps(payload)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("evidoc")
    logger.handlers = [handler]
    logger.setLevel(level)
    logger.propagate = False
