import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

REDACTED = "[redacted]"

_SENSITIVE_FIELD = re.compile(r"token|secret|authorization|password|cookie", re.IGNORECASE)
_BEARER_TOKEN = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
# The access log prints the query string, and the OAuth callback carries these in it.
_SENSITIVE_QUERY_PARAMETER = re.compile(
    r"([?&](?:code|state|access_token|client_secret)=)[^&\s\"]+", re.IGNORECASE
)
# color_message is Uvicorn's copy of the message with terminal colour codes.
_OMITTED_ATTRIBUTES = frozenset(vars(logging.makeLogRecord({}))) | {
    "message",
    "asctime",
    "color_message",
}

# These log every request URL at info level. LinkedIn URLs carry the member identifier
# and upload locations, so only their warnings are kept.
_REQUEST_LOGGERS = ("httpx", "httpcore")
# Uvicorn attaches its own plain-text handlers to these before it imports the application.
_SERVER_LOGGERS = ("uvicorn", "uvicorn.access")


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        value = _BEARER_TOKEN.sub(rf"\g<1>{REDACTED}", value)
        return _SENSITIVE_QUERY_PARAMETER.sub(rf"\g<1>{REDACTED}", value)
    return value


class JsonLogFormatter(logging.Formatter):
    """Write one JSON object per line, including the fields passed through ``extra``."""

    def format(self, record: logging.LogRecord) -> str:
        event: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": _redact(record.getMessage()),
        }
        for name, value in vars(record).items():
            if name in _OMITTED_ATTRIBUTES or name in event:
                continue
            event[name] = REDACTED if _SENSITIVE_FIELD.search(name) else _redact(value)
        if record.exc_info:
            event["exception"] = _redact(self.formatException(record.exc_info))
        return json.dumps(event, default=str)


def configure_logging(level: str) -> None:
    """Send the application's and the server's logs to stderr as JSON lines."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())
    if not any(isinstance(handler.formatter, JsonLogFormatter) for handler in root_logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        root_logger.addHandler(handler)
    for name in _REQUEST_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in _SERVER_LOGGERS:
        server_logger = logging.getLogger(name)
        server_logger.handlers = []
        server_logger.propagate = True
