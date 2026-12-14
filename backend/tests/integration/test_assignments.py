"""Teacher assignment reads with the migrated PostgreSQL API role."""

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
