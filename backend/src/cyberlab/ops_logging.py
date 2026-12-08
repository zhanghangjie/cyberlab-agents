"""运维日志脱敏：阻止 uvicorn.error 记录未处理异常的完整消息/堆栈（R-031）。"""
from __future__ import annotations

import logging

_REDACTION_MARKER = "_cyberlab_exception_redaction"


def _exception_type_name(record: logging.LogRecord) -> str:
    """取异常类型名；无类型信息时退回 exc_text 首行，仍无则 ``Unknown``。"""
    exc_info = record.exc_info
    if exc_info and exc_info[0] is not None:
        exc_type = exc_info[0]
        return getattr(exc_type, "__name__", str(exc_type))
    if record.exc_text:
        return record.exc_text.split(":", 1)[0].strip() or "Unknown"
    return "Unknown"


class RedactExceptionFilter(logging.Filter):
    """带异常信息的记录改为 ``<message> [exception details redacted: <Type>]``。"""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info or record.exc_text:
            name = _exception_type_name(record)
            record.msg = f"{record.getMessage().rstrip()} [exception details redacted: {name}]"
            record.args = ()
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
            return True
        message = record.getMessage()
        if "Traceback (most recent call last):" in message:
            head = message.split("Traceback (most recent call last):", 1)[0].rstrip()
            record.msg = f"{head or 'uvicorn.error'} [traceback redacted]"
        elif "Error loading ASGI app." in message:
            head = message.split("Error loading ASGI app.", 1)[0] + "Error loading ASGI app."
            record.msg = f"{head} [exception details redacted]"
        else:
            return True
        record.args = ()
        return True


def install_exception_log_redaction() -> None:
    """给 ``uvicorn.error`` 安装过滤器；重复调用不重复添加（含模块重载场景）。"""
    logger = logging.getLogger("uvicorn.error")
    if any(getattr(f, _REDACTION_MARKER, False) for f in logger.filters):
        return
    redaction_filter = RedactExceptionFilter()
    setattr(redaction_filter, _REDACTION_MARKER, True)
    logger.addFilter(redaction_filter)
