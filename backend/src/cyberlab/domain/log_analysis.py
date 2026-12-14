"""Immutable synthetic campus records and deterministic v1 pages (R-051)."""
import json
from base64 import b64decode, urlsafe_b64encode
from datetime import UTC, datetime
from hashlib import sha256
from types import MappingProxyType
from typing import NamedTuple


class InvalidCursor(ValueError):
    pass


class _Row(NamedTuple):
    ts: datetime
    source_ip: str
    method: str
    path: str
    status: int
    ua: str
    bytes: int


def _row(minute, host, path, status, size):
    return _Row(datetime(2026, 3, 1, 1, minute, tzinfo=UTC), f"192.0.2.{host}",
                "GET", path, status, "CampusDemo/1.0", size)


class _Asset(NamedTuple):
    entries_count: int
    noise_ratio: float
    fixed: tuple[_Row, ...]
    templates: tuple[_Row, ...]


# Keys include the historical scenario version. Never substitute a newer asset.
_ASSETS = MappingProxyType({
    ("logs", 1, "ds_demo"): _Asset(8, 0.25, (
        _row(1, 12, "/library", 200, 930),
        _row(3, 14, "/calendar", 200, 420),
        _row(5, 15, "/courses", 503, 55),
        _row(5, 16, "/courses", 503, 55),
        _row(7, 12, "/library", 200, 930),
        _row(9, 15, "/courses", 200, 810),
    ), (_row(4, 19, "/news", 200, 750), _row(8, 20, "/map", 200, 300))),
})


def asset_for(key):
    asset = _ASSETS.get(key)
    if (not isinstance(asset, _Asset) or type(asset.entries_count) is not int
            or type(asset.noise_ratio) not in (int, float) or not 0 <= asset.noise_ratio <= 1
            or not isinstance(asset.fixed, tuple) or not isinstance(asset.templates, tuple) or not asset.templates):
        raise ValueError
    n = asset.entries_count
    if n <= 0 or len(asset.fixed) != n - int(n * asset.noise_ratio):
        raise ValueError
    for row in asset.fixed + asset.templates:
        if (not isinstance(row, _Row) or not isinstance(row.ts, datetime) or row.ts.tzinfo is not UTC
                or not all(isinstance(v, str) and v for v in (row.source_ip, row.method, row.path, row.ua))
                or type(row.status) is not int or not 100 <= row.status <= 599
                or type(row.bytes) is not int or row.bytes < 0):
            raise ValueError
    return asset


def _cursor(binding, offset):
    raw = json.dumps([*binding, offset], separators=(",", ":"), ensure_ascii=False)
    return urlsafe_b64encode(raw.encode()).decode()


def _offset(cursor, binding, total):
    if cursor is None:
        return 0
    try:
        data = json.loads(b64decode(cursor, altchars=b"-_", validate=True).decode())
        if isinstance(data, list) and len(data) == 7:
            offset = data[-1]
            if type(offset) is int and 0 < offset < total and _cursor(binding, offset) == cursor:
                return offset
    except (ValueError, RecursionError):
        pass
    raise InvalidCursor


def dataset_page(session_id, key, seed, cursor, limit):
    asset = asset_for(key)

    def digest(index):
        return int.from_bytes(sha256(f"v1:{seed}:{index}".encode()).digest(), "big")

    variant = "AB"[digest(0) % 2]
    binding = ("v1", session_id, *key, variant)
    offset = _offset(cursor, binding, asset.entries_count)
    rows = list(asset.fixed)
    for i in range(1, asset.entries_count - len(asset.fixed) + 1):
        delta, index = divmod(digest(i), len(asset.templates))
        template = asset.templates[index]
        rows.append(template._replace(bytes=template.bytes + delta % 1024))
    rows.sort(key=lambda row: row.ts)  # stable, including ties with fixed evidence
    end = offset + limit
    return dict(dataset_id=key[2], randomization_seed=seed, variant=variant, fields=list(_Row._fields),
                entries=[row._asdict() for row in rows[offset:end]],
                next_cursor=_cursor(binding, end) if end < len(rows) else None)
