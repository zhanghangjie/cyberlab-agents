"""§2.7.1: validate a redacted scenario declaration without authorizing its use."""

from dataclasses import fields
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

_PortNumber = Annotated[int, Field(ge=1, le=65535)]
_Positive = Annotated[int, Field(ge=1)]
_STRICT = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


@dataclass(config=_STRICT, repr=False)
class _Healthcheck:
    type: Literal["http", "tcp"]
    port: _PortNumber
    timeout_seconds: _Positive
    path: str | None = None
    expect_status: int | None = None
    interval_seconds: _Positive | None = None


@dataclass(config=_STRICT, repr=False)
class _Port:
    name: str
    container_port: _PortNumber
    protocol: Literal["tcp"]
    proxy: bool


@dataclass(config=_STRICT, repr=False)
class _FlagFile:
    flag_id: str
    path: str
    owner: Literal["root"]
    group: Literal["root"]
    mode: Literal["0400"]


@dataclass(config=_STRICT, repr=False)
class _Runtime:
    healthcheck: _Healthcheck
    ports: Annotated[list[_Port], Field(min_length=1)]
    flag_files: list[_FlagFile]
    entrypoint_user: str
    runtime_user: str
    player_user: str
    app_base: str | None = None
    read_only_root: bool = True


@dataclass(config=_STRICT, repr=False)
class _Declaration:
    kind: Literal["web_attack", "log_analysis"]
    runtime: _Runtime | None = None

    @classmethod
    def model_validate(cls, value: object) -> Self:
        """Construct strict child declarations before validating the enclosing one."""
        return cls(**_snapshot(value, cls))


def _scalar(value: object) -> str | int | bool:
    # None is an internal default only. No input field accepts an explicit null.
    if type(value) is str:
        marker = value.find("flag{")
        if marker >= 0 and value.find("}", marker) >= 0:
            raise ValueError
        return value
    if type(value) is int or type(value) is bool:
        return value
    raise ValueError


def _snapshot(value: object, model: type) -> dict[str, object]:
    """Follow only declared fields and pass exact built-in scalar types to Pydantic."""
    allowed = {field.name for field in fields(model)}
    if type(value) is not dict or len(value) > len(allowed):
        raise ValueError
    result = {}
    for key, item in value.items():
        if type(key) is not str or key not in allowed:
            raise ValueError
        if key == "runtime":
            result[key] = _Runtime(**_snapshot(item, _Runtime))
        elif key == "healthcheck":
            result[key] = _Healthcheck(**_snapshot(item, _Healthcheck))
        elif key in ("ports", "flag_files"):
            if type(item) is not list:
                raise ValueError
            if key == "ports":
                result[key] = [_Port(**_snapshot(row, _Port)) for row in item]
            else:
                result[key] = [_FlagFile(**_snapshot(row, _FlagFile)) for row in item]
        else:
            result[key] = _scalar(item)
    return result


def is_valid_scenario_runtime(declaration: object) -> bool:
    """Report structural validity only. Never return a model or validation details."""
    try:
        parsed = _Declaration.model_validate(declaration)
        return (parsed.kind == "web_attack") == (parsed.runtime is not None)
    except Exception:  # noqa: BLE001 - §2.7.1 requires silent rejection of all validation failures.
        return False
