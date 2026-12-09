"""JWT HS256 单元测试（W1-T01b；不连接数据库）。"""
from __future__ import annotations

import time

import jwt
import pytest

from cyberlab.domain.auth import jwt as auth_jwt

_PASSWORD_HASH = "argon2-hash-fixture"


def test_hs256_claims() -> None:
    token = auth_jwt.create_access_token("usr_t01b", "teacher", 60, _PASSWORD_HASH)
    payload = auth_jwt.decode_access_token(token)
    assert jwt.get_unverified_header(token)["alg"] == auth_jwt.JWT_ALGORITHM
    assert set(payload) == {"sub", "role", "exp", "jti", "pwd"}
    assert (payload["sub"], payload["role"]) == ("usr_t01b", "teacher")
    assert int(payload["exp"]) > time.time()
    assert isinstance(payload["jti"], str) and len(payload["jti"]) == 32


def test_reject_none_alg() -> None:
    token = jwt.encode({"sub": "usr_t01b", "role": "admin", "exp": int(time.time()) + 60, "jti": "x"},
                       None, algorithm="none")
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(token)
    assert exc_info.value.code == "UNAUTHENTICATED"


@pytest.mark.parametrize("bad_jti", [123, ["x"]], ids=["int", "list"])
def test_reject_non_string_jti(bad_jti: object) -> None:
    token = jwt.encode(
        {"sub": "usr_t01b", "role": "student", "exp": int(time.time()) + 60, "jti": bad_jti},
        auth_jwt.validate_jwt_key(), algorithm=auth_jwt.JWT_ALGORITHM)
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(token)
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_reject_missing_jti() -> None:
    token = jwt.encode(
        {"sub": "usr_t01b", "role": "student", "exp": int(time.time()) + 60},
        auth_jwt.validate_jwt_key(), algorithm=auth_jwt.JWT_ALGORITHM)
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(token)
    assert exc_info.value.code == "UNAUTHENTICATED"


@pytest.mark.parametrize("algorithm", ["HS384", "HS512"])
def test_reject_unexpected_algorithm(algorithm: str) -> None:
    token = jwt.encode(
        {"sub": "usr_t01b", "role": "student", "exp": int(time.time()) + 60, "jti": "x"},
        auth_jwt.validate_jwt_key(), algorithm=algorithm)
    assert jwt.get_unverified_header(token)["alg"] == algorithm
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(token)
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_expired_token() -> None:
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(auth_jwt.create_access_token("usr_t01b", "student", -1, _PASSWORD_HASH))
    assert exc_info.value.code == "TOKEN_EXPIRED"


def _claims(**overrides: object) -> dict[str, object]:
    return {"sub": "usr_t01b", "role": "student", "exp": int(time.time()) + 60, "jti": "x", **overrides}


def _sign(claims: dict[str, object], key: str | None = None) -> str:
    return jwt.encode(claims, key or auth_jwt.validate_jwt_key(), algorithm=auth_jwt.JWT_ALGORITHM)


def test_reject_wrong_signature() -> None:
    token = _sign(_claims(), key="w" * 32)  # 另一合法长度密钥签发，签名不匹配
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(token)
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_reject_tampered_payload() -> None:
    first = auth_jwt.create_access_token("usr_first", "student", 60, _PASSWORD_HASH)
    second = auth_jwt.create_access_token("usr_second", "student", 60, _PASSWORD_HASH)
    header, _, signature = first.split(".")
    tampered = ".".join((header, second.split(".")[1], signature))
    assert jwt.decode(tampered, options={"verify_signature": False})["sub"] == "usr_second"
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(tampered)
    assert exc_info.value.code == "UNAUTHENTICATED"


@pytest.mark.parametrize("claim", ["exp", "sub", "role"])
def test_reject_missing_required_claim(claim: str) -> None:
    claims = _claims()
    del claims[claim]
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(_sign(claims))
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_reject_empty_sub() -> None:
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(_sign(_claims(sub="")))
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_reject_non_string_role() -> None:
    with pytest.raises(auth_jwt.TokenError) as exc_info:
        auth_jwt.decode_access_token(_sign(_claims(role=123)))
    assert exc_info.value.code == "UNAUTHENTICATED"


def test_validate_jwt_key_rejects_missing_short_placeholder(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv(auth_jwt.JWT_KEY_ENV, raising=False)
    monkeypatch.setattr(auth_jwt, "JWT_KEY_FILE", str(tmp_path / "missing"))
    with pytest.raises(auth_jwt.JwtKeyError):
        auth_jwt.validate_jwt_key()
    for bad in ("short-key", "example-key-" + "0" * 32):
        monkeypatch.setenv(auth_jwt.JWT_KEY_ENV, bad)
        with pytest.raises(auth_jwt.JwtKeyError):
            auth_jwt.validate_jwt_key()

    key = "k" * 32
    monkeypatch.setenv(auth_jwt.JWT_KEY_ENV, key)
    assert auth_jwt.validate_jwt_key() == key
    secret = tmp_path / "jwt_key"
    secret.write_text(key, encoding="utf-8")
    monkeypatch.delenv(auth_jwt.JWT_KEY_ENV)
    monkeypatch.setattr(auth_jwt, "JWT_KEY_FILE", str(secret))
    assert auth_jwt.validate_jwt_key() == key
