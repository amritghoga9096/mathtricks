"""Structured logging setup — JSON-ish single-line logs with request ids."""

import logging
import sys


class JsonLikeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        extras = ""
        request_id = getattr(record, "request_id", None)
        if request_id:
            extras = f' request_id="{request_id}"'
        return (
            f'{self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z")} '
            f'level={record.levelname} logger={record.name} '
            f'msg="{record.getMessage()}"{extras}'
        )


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level.upper())
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLikeFormatter())
    root.addHandler(handler)
    # Quiet noisy libraries
    logging.getLogger("uvicorn.access").setLevel("WARNING")
