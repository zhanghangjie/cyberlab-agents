"""Assignment reads with the migrated PostgreSQL API role."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from test_classes import classes_api as classes_api

from cyberlab.common.db.repositories.classes import ClassesRepository


@pytest.fixture
async def assignments(classes_api):
    _, engine, _ = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json) VALUES
              ('log1', 'logs_one', 'First', 'log_analysis', 'published', '{}'),
              ('log2', 'logs_two', 'Second', 'log_analysis', 'published', '{}')
        """))
        await conn.execute(text("""
            INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status) VALUES
              ('x4', 'a', 'log1', 't1', 'closed'),
              ('x1', 'a', 'log1', 't1', 'draft'),
              ('x3', 'a', 'log2', 't1', 'active'),
              ('x2', 'b', 'log1', 't2', 'active'),
              ('x5', 'a', 'log1', 't1', 'active')
        """))
    async with AsyncSession(engine) as reader:
        yield ClassesRepository(reader), engine


async def test_teacher_page_and_filters(assignments):
    repo, _ = assignments

    async def ids(**filters):
        rows = await repo.teacher_assignments("t1", "a", **filters)
        assert rows is not None
        return [row.assignment_id for row in rows]

    first = await ids(limit=2)
    assert first == ["x1", "x3"]
    second = await ids(after=first[-1], limit=2)
    assert second == ["x4", "x5"]
    assert await ids(after=second[-1]) == []
    assert await ids(status="draft") == ["x1"]
    assert await ids(status="closed") == ["x4"]
    assert await ids(status="active") == ["x3", "x5"]
    assert await ids(scenario_id="log1") == ["x1", "x4", "x5"]
    assert await ids(status="active", scenario_id="log1", after="x3", limit=1) == ["x5"]
    assert await ids(status="closed", scenario_id="log2") == []
    assert await ids(scenario_id="log1\0") == []
    assert await ids(after="x1\0") == []


async def test_teacher_scope_denies_other_roles_unknown_and_foreign_class(assignments):
    repo, _ = assignments
    for user in ("t2", "s1", "a1", "unknown", "t1\0"):
        for target in ("a", "missing", "a\0"):
            assert await repo.teacher_assignments(user, target) is None
    assert await repo.teacher_assignments("t1", "b") is None
    assert await repo.teacher_assignments("t1", "missing") is None


@pytest.mark.parametrize("revoke", [
    "UPDATE users SET status='disabled' WHERE user_id='t1'",
    "UPDATE users SET role='admin' WHERE user_id='t1'",
    "UPDATE classes SET teacher_id='t2' WHERE class_id='a'",
])
async def test_teacher_rechecked_on_next_page(assignments, revoke):
    repo, engine = assignments
    first = await repo.teacher_assignments("t1", "a", limit=1)
    assert first and first[0].assignment_id == "x1"
    async with engine.begin() as writer:
        result = await writer.execute(text(revoke))
        assert result.rowcount == 1
    assert await repo.teacher_assignments("t1", "a", after=first[0].assignment_id) is None


async def test_teacher_sees_committed_change_in_same_reader(assignments):
    repo, engine = assignments
    first = await repo.teacher_assignments("t1", "a", limit=1)
    assert first and first[0].status == "draft"
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET status='active' WHERE assignment_id='x1'"))
    current = await repo.teacher_assignments("t1", "a", limit=1)
    assert current and current[0].status == "active"


async def test_student_open_window_and_page_filters(assignments):
    repo, engine = assignments
    async with engine.begin() as writer:
        await writer.execute(text("""
            INSERT INTO assignments
              (assignment_id, class_id, scenario_id, assigned_by, status, start_at, due_at) VALUES
              ('past', 'a', 'log1', 't1', 'active', NULL, now() - interval '1 day'),
              ('later', 'a', 'log2', 't1', 'active', now() + interval '1 day', NULL),
              ('x6', 'a', 'log1', 't1', 'active', now() - interval '1 day', NULL),
              ('x7', 'a', 'log2', 't1', 'active', NULL, now() + interval '1 day')
        """))

    async def ids(**filters):
        rows = await repo.student_assignments("s1", "a", **filters)
        assert rows is not None
        return [row.assignment_id for row in rows]

    assert await ids() == ["x3", "x5", "x6", "x7"]
    assert await ids(status="draft") == []
    assert await ids(status="closed") == []
    assert await ids(status="active", scenario_id="log1", after="x5") == ["x6"]
    first = await ids(limit=2)
    assert first == ["x3", "x5"]
    assert await ids(limit=2, after=first[-1]) == ["x6", "x7"]
    assert await ids(after="x7") == []


async def test_student_scope_denies_foreign_active_class_and_unknown(assignments):
    repo, engine = assignments
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE classes SET status='active' WHERE class_id='b'"))
    for target in ("b", "missing"):
        assert await repo.student_assignments("s1", target) is None
    for user in ("s3", "t1", "a1"):
        assert await repo.student_assignments(user, "a") is None


@pytest.mark.parametrize("revoke,denied", [
    ("UPDATE users SET role='teacher' WHERE user_id='s1'", True),
    ("UPDATE users SET status='disabled' WHERE user_id='s1'", True),
    ("UPDATE classes SET status='archived' WHERE class_id='a'", True),
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", True),
    ("UPDATE scenarios SET status='retired' WHERE scenario_id='log1'", False),
    ("UPDATE assignments SET status='closed' WHERE assignment_id='x5'", False),
    ("UPDATE assignments SET due_at=now() WHERE assignment_id='x5'", False),
])
async def test_student_rechecks_access_on_next_page(assignments, revoke, denied):
    repo, engine = assignments
    first = await repo.student_assignments("s1", "a", limit=1)
    assert first and first[0].assignment_id == "x3"
    async with engine.begin() as writer:
        result = await writer.execute(text(revoke))
        assert result.rowcount == 1
    second = await repo.student_assignments("s1", "a", after=first[0].assignment_id)
    assert second == (None if denied else [])


async def test_assignment_api_authorized_views(assignments, classes_api):
    get, _, _ = classes_api
    path = "a/assignments"
    teacher = await get("t1", path)
    assert [row["assignment_id"] for row in teacher["items"]] == ["x1", "x3", "x4", "x5"]
    assert teacher["next_cursor"] is None
    row = teacher["items"][0]
    assert row["created_at"]
    assert row == dict(assignment_id="x1", class_id="a", scenario_id="log1", assigned_by="t1",
                       title=None, start_at=None, due_at=None, grading_deadline=None, max_attempts=3,
                       weight_config_id=None, status="draft", created_at=row["created_at"])
    assert (await get("t2", "b/assignments"))["items"][0]["assignment_id"] == "x2"
    assert (await get("t1", path, status="draft", scenario_id="log1"))["items"] == [row]
    assert await get("s1", path, status="draft") == {"items": [], "next_cursor": None}
    student = await get("s1", path, status="active", scenario_id="log1", limit=100)
    assert student == {"items": [teacher["items"][-1]], "next_cursor": None}


async def test_assignment_api_denial_and_validation(assignments, classes_api):
    get, _, _ = classes_api
    path = "a/assignments"
    await get(None, path, expected=401)
    for actor in ("t2", "s3", "a1"):
        errors = [(await get(actor, target, expected=403))["error"] for target in (path, "missing/assignments")]
        for error in errors:
            error.pop("request_id")
        assert errors[0] == errors[1] and errors[0]["code"] == "FORBIDDEN"
    for params in ({"limit": 0}, {"limit": 101}, {"cursor": "!"}, {"status": "invalid"}):
        assert (await get("s1", path, expected=400, **params))["error"]["code"] == "VALIDATION_ERROR"


async def test_assignment_api_rechecks_membership_on_continuation(assignments, classes_api):
    get, engine, _ = classes_api
    path = "a/assignments"
    first = await get("s1", path, limit=1)
    assert [row["assignment_id"] for row in first["items"]] == ["x3"]
    cursor = first["next_cursor"]
    assert cursor and cursor != "x3"
    second = await get("s1", path, limit=1, cursor=cursor)
    assert [row["assignment_id"] for row in second["items"]] == ["x5"]
    assert second["next_cursor"] is None
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    denied = await get("s1", path, limit=1, cursor=cursor, expected=403)
    assert denied["error"]["code"] == "FORBIDDEN"
