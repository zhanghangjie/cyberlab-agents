"""R-105 §3.3.17: offline ASGI and PostgreSQL compilation, no database or lifespan."""
from base64 import urlsafe_b64encode
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.dialects import postgresql

from cyberlab.api import deps
from cyberlab.common.db.repositories.sandboxes import AdminRevoked, list_admin_sandboxes
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.events import bus
from cyberlab.main_api import create_app

PATH = "/api/v1/admin/sandboxes"
NOW = datetime(2026, 1, 1, tzinfo=UTC)
DIGEST = "sha256:" + "a" * 64
MARK = "synthetic-private"
ID = "0" * 25


def row(n, kind="range"):
    sid = f"sbn_{ID}{n}"
    return {"sandbox_id": sid, "session_id": f"ses_{ID}1", "student_id": f"usr_{ID}1", "scenario_id": f"scn_{ID}1",
            "sandbox_kind": kind, "state": "running", "image_ref": f"{MARK}/lab:v1@{DIGEST}",
            "network_name": "none" if kind == "code_exec" else "range_internal_" + sid, "started_at": NOW,
            "lease_expires_at": None, "last_heartbeat_at": None, "destroyed_at": None, "created_at": NOW}


def encode(raw):
    return urlsafe_b64encode(raw.encode()).decode()


class Ledger:
    def __init__(self):
        self.actor = User(user_id="actor", username="0", display_name="A", status="active", role="admin",
                          auth_provider="local", password_hash="synthetic", must_change_password=False, created_at=NOW)
        self.rows = [row(2), row(1, "code_exec")]
        self.statements, self.lookups = [], []

    def __getattr__(self, name):
        if name in ("add", "add_all", "commit", "flush", "delete", "merge", "scalar", "scalars"):
            self.statements.append(name)
        raise AttributeError(name)

    async def get(self, model, key):
        self.lookups.append((model, key))
        return self.actor

    async def execute(self, statement):
        self.statements.append(statement)
        if self.rows is None:
            raise RuntimeError(MARK)
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: self.rows))

    def sql(self):
        compiled = self.statements[-1].compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
        return " ".join(str(compiled).split())


@pytest.fixture
async def api(monkeypatch, caplog):
    app, db, effects = create_app(), Ledger(), []
    app.dependency_overrides[deps.get_db_session] = lambda: db
    monkeypatch.setattr(bus, "notify_committed", effects.append)
    token = create_access_token("actor", "admin", 300, "synthetic")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        async def get(bearer=token, **params):
            headers = {"Authorization": "Bearer " + bearer} if bearer else {}
            response = await client.get(PATH, params=params, headers=headers)
            assert MARK not in response.text
            return response

        yield db, get
    assert MARK not in caplog.text and not effects and all(getattr(s, "is_select", False) for s in db.statements)
    assert all(pair == (User, "actor") for pair in db.lookups)


def test_schema():
    spec = create_app().openapi()
    op = spec["paths"][PATH]["get"]
    params = {p["name"]: p["schema"] for p in op["parameters"]}
    assert set(params) == {"state", "kind", "student_id", "session_id", "cursor", "limit"}
    assert [params["limit"][k] for k in ("minimum", "maximum", "default")] == [1, 100, 20]
    ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    items = spec["components"]["schemas"][ref.split("/")[-1]]["properties"]["items"]
    assert items["items"]["$ref"] == "#/components/schemas/SandboxView"


async def test_identity(api):
    db, get = api
    for bearer in ("", "invalid", create_access_token("actor", "admin", -1, "synthetic")):
        assert (await get(bearer)).status_code == 401
    assert not db.lookups
    assert (await get(create_access_token("actor", "admin", 300, "prior"))).status_code == 401
    for role, status, change, code in (
        ("teacher", "active", False, "FORBIDDEN"), ("student", "active", False, "FORBIDDEN"),
        ("admin", "disabled", False, "USER_DISABLED"), ("admin", "active", True, "PASSWORD_CHANGE_REQUIRED"),
    ):
        db.actor.role, db.actor.status, db.actor.must_change_password = role, status, change
        response = await get(session_id="unknown")
        assert response.status_code == 403 and response.json()["error"]["code"] == code
        if role != "admin":
            with pytest.raises(AdminRevoked):
                await list_admin_sandboxes(db, deps.to_user_view(db.actor), state=None, kind=None,
                                           student_id=None, session_id=None, after=None, limit=1)
    assert len(db.lookups) == 5 and not db.statements


async def test_page_and_revocation(api):
    db, get = api
    response = await get(limit=1)
    first, cursor = response.json()["items"][0], response.json()["next_cursor"]
    assert set(first) == set(row(2)) | {"endpoint", "error_code", "container_id", "events_emitted"}
    assert first["sandbox_kind"] == "range" and first["image_ref"] == DIGEST
    assert first["events_emitted"] == [] and all(first[k] is None for k in ("endpoint", "error_code", "container_id"))
    assert cursor == encode(f":{NOW.isoformat()}|{row(2)['sandbox_id']}")
    db.rows = db.rows[1:]
    second = (await get(cursor=cursor, limit=1)).json()
    assert second["items"][0]["network_name"] == "none" and second["items"][0]["sandbox_kind"] == "code_exec"
    assert second["next_cursor"] is None and row(2)["sandbox_id"] in db.sql()
    assert "(sandbox_sessions.created_at, sandbox_sessions.sandbox_id) <" in db.sql()
    db.rows = []
    denied = await get(cursor=cursor)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "FORBIDDEN"
    assert len(db.lookups) == len(db.statements) == 3


async def test_scope_columns_filters_and_empty_page(api):
    db, get = api
    db.rows = [dict.fromkeys(row(1))]
    result = await get(kind="code_exec", state="failed", student_id=" a ", session_id="unknown")
    assert result.json() == {"items": [], "next_cursor": None}
    assert set(db.statements[0].selected_columns.keys()) == set(row(1))
    sql = db.sql()
    for part in ("FROM users LEFT OUTER JOIN sandbox_sessions ON", "sandbox_sessions.student_id = ' a '",
                 "sandbox_sessions.session_id = 'unknown'", "sandbox_sessions.sandbox_kind = 'code_exec'",
                 "sandbox_sessions.state = 'failed'", "users.user_id = 'actor'", "users.role = 'admin'",
                 "users.status = 'active'", "users.must_change_password IS false",
                 "ORDER BY sandbox_sessions.created_at DESC, sandbox_sessions.sandbox_id DESC LIMIT 21"):
        assert part in sql
    assert sql.count("JOIN") == 1 and " FOR UPDATE" not in sql
    assert (await get(limit=100)).status_code == 200 and "LIMIT 101" in db.sql()
    assert len(db.statements) == len(db.lookups) == 2


async def test_fractional_minute_cursor_sql_boundary(api):
    db, get = api
    sid = row(2)["sandbox_id"]
    cursor = encode(f":2026-01-01T00:01.5Z|{sid}")
    assert (await get(cursor=cursor)).status_code == 200
    assert len(db.statements) == 1
    boundary = f"('2026-01-01 00:01:30+00:00', '{sid}')"
    assert f"(sandbox_sessions.created_at, sandbox_sessions.sandbox_id) < {boundary}" in db.sql()


async def test_invalid_filters(api):
    db, get = api
    prefix = f":{NOW.isoformat()}|"
    bad = ["!", encode(prefix), encode(prefix+"s|x"), encode(prefix+"s\0"), encode(":2026-01-01T00:00|s"),
           encode(":2026-01-01T00:01.5+01:60|s"), encode(":2026-01-01T00:01.Z|s")]
    for params in [{"state": "live"}, {"kind": "web"}, {"session_id": ""}, {"student_id": "  "},
                   {"session_id": "a\0b"}, {"limit": 0}, {"limit": 101}, *[{"cursor": c} for c in bad]]:
        response = await get(**params)
        assert response.status_code == 400 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not db.statements


async def test_corrupt_projection_and_read_failure(api):
    db, get = api
    for field, value in [
        ("sandbox_id", "sbn_"+"8"*26), ("student_id", row(1)["session_id"]), ("session_id", MARK),
        ("scenario_id", MARK), ("image_ref", DIGEST+MARK), ("image_ref", DIGEST.upper()),
        ("network_name", "none"), ("created_at", None), ("started_at", NOW.replace(tzinfo=None)),
        ("state", MARK), ("sandbox_kind", MARK), ("read", None),
    ]:
        db.rows = [row(2), dict(row(1), **{field: value})]
        assert (await get(limit=1)).status_code == 200
        db.rows = None if field == "read" else db.rows
        response = await get()
        assert response.status_code == 500 and set(response.json()) == {"error"}
        error = response.json()["error"]
        assert (error["code"], error["message"], error["details"]) == ("INTERNAL_ERROR", "Internal server error", {})
