"""R-132 E2: check request parsing only. No endpoint, authorization or database execution."""
import json
import sys
from urllib.parse import urlencode

from fastapi import Request

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.events import _event_boundary
from cyberlab.realtime.sse import last_id

EDGE = 2**53


def require(ok):
    if not ok:
        raise ValueError


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def history(queries):
    positions = {"start": 0, "page": EDGE - 1, "retry": EDGE}
    require(queries.keys() == positions.keys())
    token = None
    for key, position in positions.items():
        raw = queries[key]
        req = Request({"type": "http", "query_string": raw.encode("ascii")})
        args = req.query_params
        require(args["session_id"] == "s" and args["after_seq"] == str(position))
        names = {"session_id", "after_seq"} if key == "start" else {"session_id", "after_seq", "cursor"}
        require(set(args) == names and len(args.multi_items()) == len(names))
        require(urlencode(args.multi_items()) == raw)
        cursor = args.get("cursor")
        if key == "page":
            require(cursor.endswith("=") and "%3D" in raw)
            require(_event_boundary("0", cursor) == EDGE - 1)
            token = cursor
        if key == "retry":
            require(cursor == token)
        require(_event_boundary(args["after_seq"], cursor) == position)
    return token


def stream(fields):
    headers = [(name.lower().encode("ascii"), value.encode("ascii")) for name, value in fields]
    return last_id(Request({"type": "http", "headers": headers}))


def verify(data):
    require(data.keys() == {"queries", "headers"})
    token = history(data["queries"])
    headers = data["headers"]
    positions = {"absent": None, "zero": 0, "edge": EDGE, "adjacent": EDGE + 1, "maximum": 2**63 - 1}
    require(headers.keys() == positions.keys())
    for key, position in positions.items():
        supplied = headers[key]
        require(supplied == ({} if position is None else {"Last-Event-ID": str(position)}))
        require(stream(supplied.items()) == position)
    duplicate = list(headers["edge"].items()) * 2
    for invalid in [[("Last-Event-ID", token)], duplicate]:
        try:
            stream(invalid)
        except PlatformError as error:
            require((error.status_code, error.code) == (400, "INVALID_LAST_EVENT_ID"))
        else:
            raise ValueError


if __name__ == "__main__":
    try:
        verify(json.loads(sys.stdin.buffer.read(), object_pairs_hook=unique))
    except Exception:
        sys.exit("Invalid resume exchange")
    print("E2 verified: 3 history queries, 5 stream positions, 2 rejected headers")
