import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

LOGGER_NAME = "pipeline"


def _utc_timestamp() -> str:
    return (
        datetime.now(timezone.utc)  # noqa: UP017
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def get_pipeline_logger() -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = True

    if not any(
        getattr(handler, "_pipeline_json_handler", False)
        for handler in logger.handlers
    ):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(message)s"))
        handler._pipeline_json_handler = True
        logger.addHandler(handler)

    return logger


def emit_json_log(
    correlation_id: str,
    level: str,
    stage: str,
    event: str,
    **fields: Any,
) -> None:
    payload = {
        "timestamp": _utc_timestamp(),
        "level": level,
        "correlation_id": correlation_id,
        "stage": stage,
        "event": event,
        **fields,
    }
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    get_pipeline_logger().log(getattr(logging, level), line)
