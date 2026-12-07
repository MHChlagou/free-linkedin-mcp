import json
import logging
import sys
from collections.abc import Iterator

import pytest

from app.logging_config import REDACTED, JsonLogFormatter, configure_logging


def _formatted(record: logging.LogRecord) -> dict:
    return json.loads(JsonLogFormatter().format(record))


def _record(message: str, **extra: object) -> logging.LogRecord:
    return logging.makeLogRecord(
        {"name": "app.test", "levelname": "WARNING", "msg": message} | extra
    )


@pytest.fixture
def root_logger() -> Iterator[logging.Logger]:
    logger = logging.getLogger()
    handlers, level = list(logger.handlers), logger.level
    names = ("httpx", "httpcore", "uvicorn", "uvicorn.access")
    others = [logging.getLogger(name) for name in names]
    saved = [(other.level, list(other.handlers), other.propagate) for other in others]
    yield logger
    logger.handlers, logger.level = handlers, level
    for other, (other_level, other_handlers, propagate) in zip(others, saved, strict=True):
        other.level, other.handlers, other.propagate = other_level, other_handlers, propagate


def test_event_is_one_json_line_with_its_extra_fields() -> None:
    line = JsonLogFormatter().format(_record("Publish failed", draft_id="draft-1"))

    assert "\n" not in line
    event = json.loads(line)
    assert event["level"] == "warning"
    assert event["logger"] == "app.test"
    assert event["message"] == "Publish failed"
    assert event["draft_id"] == "draft-1"
    assert event["time"].endswith("+00:00")


def test_event_without_extra_fields_has_only_the_standard_ones() -> None:
    event = _formatted(_record("Started", color_message="\x1b[36mStarted\x1b[0m"))

    assert set(event) == {"time", "level", "logger", "message"}


@pytest.mark.parametrize(
    "field", ["access_token", "client_secret", "Authorization", "password", "cookie"]
)
def test_sensitive_fields_are_redacted(field: str) -> None:
    event = _formatted(_record("Request sent", **{field: "value-that-must-not-appear"}))

    assert event[field] == REDACTED


def test_bearer_tokens_are_redacted_wherever_they_appear() -> None:
    try:
        raise RuntimeError("Sent Authorization: Bearer abc.DEF-123 to the wrong host")
    except RuntimeError:
        record = _record(
            "Header was Bearer abc.DEF-123", detail="bearer abc.DEF-123", exc_info=sys.exc_info()
        )

    line = JsonLogFormatter().format(record)

    assert "abc.DEF-123" not in line
    event = json.loads(line)
    assert event["message"] == f"Header was Bearer {REDACTED}"
    assert "RuntimeError" in event["exception"]


def test_oauth_callback_parameters_are_redacted_in_the_access_log() -> None:
    record = logging.makeLogRecord(
        {
            "name": "uvicorn.access",
            "levelname": "INFO",
            "msg": '%s - "%s %s HTTP/%s" %d',
            "args": (
                "127.0.0.1:5000",
                "GET",
                "/oauth/linkedin/callback?code=AQT-secret-code&state=state-value",
                "1.1",
                200,
            ),
        }
    )

    line = JsonLogFormatter().format(record)

    assert "AQT-secret-code" not in line
    assert "state-value" not in line
    assert f"/oauth/linkedin/callback?code={REDACTED}&state={REDACTED}" in line


def test_values_that_are_not_json_are_written_as_text() -> None:
    assert _formatted(_record("Scopes read", scopes={"openid"}))["scopes"] == "{'openid'}"


def test_configure_logging_sets_the_level_and_adds_one_handler(
    root_logger: logging.Logger,
) -> None:
    root_logger.handlers = []

    configure_logging("debug")
    configure_logging("warning")

    assert root_logger.level == logging.WARNING
    assert len(root_logger.handlers) == 1
    assert isinstance(root_logger.handlers[0].formatter, JsonLogFormatter)


def test_configure_logging_keeps_request_urls_out_of_the_logs(
    root_logger: logging.Logger,
) -> None:
    configure_logging("debug")

    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
    assert not logging.getLogger("httpcore").isEnabledFor(logging.INFO)


def test_configure_logging_takes_over_the_server_loggers(root_logger: logging.Logger) -> None:
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.handlers = [logging.StreamHandler()]
    access_logger.propagate = False

    configure_logging("info")

    assert access_logger.handlers == []
    assert access_logger.propagate


def test_configure_logging_rejects_an_unknown_level(root_logger: logging.Logger) -> None:
    with pytest.raises(ValueError, match="Unknown level"):
        configure_logging("verbose")
