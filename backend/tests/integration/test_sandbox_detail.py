"""R-106 §3.3.18: offline ASGI, evaluating the actual query predicates on one row per table."""
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import (
    BinaryExpression,
    BindParameter,
    BooleanClauseList,
    False_,
    Grouping,
)
from sqlalchemy.sql.selectable import Exists, Join
from test_admin_sandboxes import DIGEST, MARK, Ledger, row

from cyberlab.api import deps
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.events import bus
from cyberlab.main_api import create_app

PATH = "/api/v1/sandboxes/"
SID = row(1)["sandbox_id"]


def _value(expr, tables):
    """Only the conjunctions, equalities and correlated EXISTS used by this read."""
    if isinstance(expr, Grouping):
        return _value(expr.element, tables)
    if isinstance(expr, BindParameter):
        return expr.value
    if isinstance(expr, False_) or str(expr) == "false":
        return False
    if isinstance(expr, BooleanClauseList):
        assert expr.operator is operators.and_
        return all(_value(term, tables) for term in expr.clauses)
    if isinstance(expr, BinaryExpression):
        assert expr.operator in (operators.eq, operators.is_)
        return _value(expr.left, tables) == _value(expr.right, tables)
    if isinstance(expr, Exists):
        inner = expr.element.element
        return all(_value(source, tables) for source in inner.get_final_froms()) and _value(inner.whereclause, tables)
    if isinstance(expr, Join):
        assert not expr.isouter
        return _value(expr.left, tables) and _value(expr.right, tables) and _value(expr.onclause, tables)
    if hasattr(expr, "table"):
        return tables[expr.table.name][expr.key]
    return expr.name in tables


class Detail(Ledger):
    def __init__(self):
        super().__init__()
        self.box = row(1)
        self.tables = {
            "sandbox_sessions": self.box,
            "sessions": {**self.box, "class_id": "c", "assignment_id": "a"},
            "assignments": {"assignment_id": "a", "class_id": "c", "scenario_id": self.box["scenario_id"]},
            "classes": {"class_id": "c", "teacher_id": "teacher", "status": "archived"},
        }
        self.changed = {}
        self.fail = False

    async def execute(self, statement):
        self.statements.append(statement)
        if self.fail:
            raise RuntimeError(MARK)
        self.tables["users"] = vars(self.actor) | self.changed
        join, = statement.get_final_froms()
        assert join.isouter and join.left.name == "users" and join.right.name == "sandbox_sessions"
        result = None
        if _value(statement.whereclause, self.tables):
            match = _value(join.onclause, self.tables)
            result = {c.key: self.box[c.key] if match else None for c in statement.selected_columns}
        return SimpleNamespace(mappings=lambda: SimpleNamespace(one_or_none=lambda: result))


@pytest.fixture
async def api(monkeypatch, caplog):
    app, db, effects = create_app(), Detail(), []
    app.dependency_overrides[deps.get_db_session] = lambda: db
    monkeypatch.setattr(bus, "notify_committed", effects.append)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        async def get(role="student", key=SID, actor=None, bearer=None):
            uid = actor or (row(1)["student_id"] if role == "student" else role)
            db.actor.role, db.actor.user_id = role, uid
            token = bearer or create_access_token(uid, "admin", 300, "synthetic")
            before = len(db.statements)
            res = await client.get(PATH + key, headers={"Authorization": "Bearer " + token})
            assert MARK not in res.text
            if not bearer and db.actor.status == "active" and not db.actor.must_change_password:
                assert len(db.statements) == before + 1 and db.lookups[-1] == (User, uid)
            return res

        yield db, get
    assert not effects and MARK not in caplog.text
    assert all(getattr(s, "is_select", False) for s in db.statements)


@pytest.mark.parametrize("role", ["student", "teacher", "admin"])
@pytest.mark.parametrize("kind", ["range", "code_exec"])
async def test_projection(api, role, kind):
    db, get = api
    db.box.update(row(1, kind))
    if role != "admin":
        db.box["image_ref"] = MARK
    for state in ("provisioning", "ready", "running", "stopping", "destroyed", "failed", "orphaned"):
        db.box["state"] = state
        res = await get(role)
        body = res.json()
        assert res.status_code == 200 and body["state"] == state and body["sandbox_kind"] == kind
        assert body["image_ref"] == (DIGEST if role == "admin" else "[REDACTED]")
        assert body["events_emitted"] == [] and all(body[k] is None for k in ("endpoint", "container_id", "error_code"))
    sql = db.sql()
    assert set(db.statements[-1].selected_columns.keys()) == set(row(1)) - ({"image_ref"} if role != "admin" else set())
    assert ("image_ref" in sql) == (role == "admin")
    assert ("EXISTS" in sql) == (role != "admin") and ", sandbox_sessions " not in sql
    assert not any(word in sql for word in ("class_members", "labels_json", "events", "tickets", "tasks", "FOR UPDATE"))


def forbidden(res):
    assert res.status_code == 403 and res.json()["error"]["code"] == "FORBIDDEN"


async def test_ownership_and_teacher_transfer(api):
    db, get = api
    forbidden(await get(actor="another"))
    forbidden(await get("teacher", actor="outside"))
    db.tables["classes"]["teacher_id"] = "next"
    forbidden(await get("teacher"))
    assert (await get("teacher", actor="next")).status_code == 200
    del db.tables["assignments"]
    forbidden(await get())
    forbidden(await get("teacher", actor="next"))
    assert (await get("admin")).status_code == 200


@pytest.mark.parametrize("table,field", [
    ("sessions", "session_id"), ("sessions", "student_id"), ("sessions", "scenario_id"),
    ("assignments", "assignment_id"), ("assignments", "scenario_id"), ("assignments", "class_id"),
])
async def test_mismatched_binding(api, table, field):
    db, get = api
    db.tables[table][field] = "different"
    forbidden(await get())
    forbidden(await get("teacher"))


async def test_unknown_and_revoked(api):
    db, get = api
    for key in ("unknown", "bad%00id"):
        forbidden(await get(key=key))
        forbidden(await get("teacher", key))
        res = await get("admin", key)
        assert res.status_code == 404 and res.json()["error"]["code"] == "SANDBOX_NOT_FOUND"
    for changed in ({"role": "teacher"}, {"must_change_password": True}, {"status": "disabled"}, {"user_id": "other"}):
        db.changed = changed
        forbidden(await get("admin"))
        forbidden(await get("admin", "unknown"))


async def test_auth_failure(api):
    db, get = api
    assert (await get(bearer="invalid")).status_code == 401
    db.actor.status = "disabled"
    assert (await get()).json()["error"]["code"] == "USER_DISABLED"
    db.actor.status, db.actor.must_change_password = "active", True
    assert (await get()).json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert not db.statements


async def test_corrupt_row(api):
    db, get = api
    db.fail = True
    assert (await get()).status_code == 500
    db.fail = False
    db.box = row(2)  # The predicate still matches SID, but the returned record belongs to another sandbox.
    res = await get()
    assert res.status_code == 500 and db.box["sandbox_id"] not in res.text
    db.box = db.tables["sandbox_sessions"]
    db.box["image_ref"] = MARK
    assert (await get("admin")).status_code == 500
    db.box["network_name"] = MARK
    forbidden(await get(actor="another"))
    for role in ("student", "teacher", "admin"):
        res = await get(role)
        assert res.status_code == 500 and set(res.json()) == {"error"}
        error = res.json()["error"]
        assert (error["code"], error["message"], error["details"]) == ("INTERNAL_ERROR", "Internal server error", {})
