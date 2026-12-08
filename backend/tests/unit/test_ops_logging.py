"""ops_logging 脱敏过滤器单元测试（R-031；不连接数据库/lifespan）。"""
from __future__ import annotations

import io
import logging
from collections.abc import Iterator

import pytest

from cyberlab.ops_logging import (
    _REDACTION_MARKER,
    RedactExceptionFilter,
    install_exception_log_redaction,
)


@pytest.fixture()
def uvicorn_error() -> Iterator[logging.Logger]:
    """临时接管 uvicorn.error 的 handlers/filters/level，测试后原样恢复。"""
    logger = logging.getLogger("uvicorn.error")
    saved_handlers, saved_filters, saved_level = (
        list(logger.handlers), list(logger.filters), logger.level
    )
    saved_disabled = logger.disabled
    # alembic fileConfig 会 disable_existing_loggers，测试内恢复后再还原。
    logger.disabled = False
    try:
        yield logger
    finally:
        logger.handlers[:] = saved_handlers
        logger.filters[:] = saved_filters
        logger.setLevel(saved_level)
        logger.disabled = saved_disabled


def _error_record(message: str = "request failed") -> logging.LogRecord:
    exc_info = (RuntimeError, RuntimeError("secret-token=abc123"), None)
    return logging.LogRecord(
        "uvicorn.error", logging.ERROR, __file__, 1, message, (), exc_info
    )


def test_filter_redacts_exception_details() -> None:
    record = _error_record()
    assert RedactExceptionFilter().filter(record) is True
    assert record.getMessage().endswith("[exception details redacted: RuntimeError]")
    assert "secret-token" not in record.getMessage()
    assert (record.exc_info, record.exc_text, record.stack_info, record.args) == (
        None, None, None, ()
    )
    plain = logging.LogRecord(
        "uvicorn.error", logging.INFO, __file__, 1, "ok %s", ("value",), None
    )
    assert RedactExceptionFilter().filter(plain) is True
    assert (plain.msg, plain.args) == ("ok %s", ("value",))


def test_install_redacts_uvicorn_error_output(uvicorn_error: logging.Logger) -> None:
    stream = io.StringIO()
    uvicorn_error.addHandler(logging.StreamHandler(stream))
    uvicorn_error.setLevel(logging.ERROR)
    install_exception_log_redaction()
    try:
        raise RuntimeError("secret-token=abc123")
    except RuntimeError:
        uvicorn_error.error("Exception in ASGI application", exc_info=True)
    output = stream.getvalue()
    assert "secret-token=abc123" not in output
    assert "exception details redacted: RuntimeError" in output


def test_install_is_idempotent(uvicorn_error: logging.Logger) -> None:
    install_exception_log_redaction()
    install_exception_log_redaction()
    installed = [f for f in uvicorn_error.filters if getattr(f, _REDACTION_MARKER, False)]
    assert len(installed) == 1


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Exception in ASGI application\nTraceback (most recent call last):\n"
         "RuntimeError: secret-token=abc123", "Exception in ASGI application [traceback redacted]"),
        ("Error loading ASGI app. RuntimeError: secret-token=abc123",
         "Error loading ASGI app. [exception details redacted]"),
    ],
)
def test_filter_redacts_preformatted_output(message: str, expected: str) -> None:
    record = logging.makeLogRecord({"msg": message, "args": (), "exc_info": None})
    RedactExceptionFilter().filter(record)
    assert record.getMessage() == expected
    assert "secret-token" not in record.getMessage()
    assert "Traceback" not in record.getMessage()
