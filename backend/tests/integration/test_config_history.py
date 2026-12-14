"""Role boundaries for the configuration event trigger (phase2 §2.4.1)."""
import asyncio

import asyncpg
import pytest

_INSERT = """
    INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, visibility, payload_json)
    VALUES (gen_random_uuid()::text, $1, $2, 'elo.k_factor', 'admin', '{}')
"""


def insert_as(db, role, event_type, aggregate="system_config"):
    async def write():
        conn = await asyncpg.connect(**db.role_connect_kwargs["cyberlab_" + role])
        try:
            assert await conn.fetchval("SELECT current_user") == "cyberlab_" + role
            return await conn.execute(_INSERT, event_type, aggregate)
        finally:
            await conn.close()

    assert asyncio.run(write()) == "INSERT 0 1"


@pytest.mark.parametrize("migration_target", ["0004"])
@pytest.mark.parametrize("revision", ["0004", "0005"])
def test_history_guard_replay_and_role_boundaries(migrated_database, query, alembic_runner, revision):
    db = migrated_database
    assert query("SELECT version_num FROM alembic_version")[0][0] == "0004"
    for kind in ("system.config_revision", "system.config_updated"):
        insert_as(db, "api", kind)
    alembic_runner(db.url, "stamp", "0003")
    alembic_runner(db.url, "upgrade", "0004")
    assert query("SELECT version_num FROM alembic_version")[0][0] == "0004"
    if revision == "0005":
        alembic_runner(db.url, "upgrade", revision)
        assert query("SELECT version_num FROM alembic_version")[0][0] == "0005"
    for role in ("worker", "sandbox_manager"):
        for kind, aggregate in (("system.config_revision", "system_config"),
                                ("system.config_revision", "system"), ("system.config_updated", "system_config")):
            with pytest.raises(asyncpg.InsufficientPrivilegeError, match="configuration history requires API role"):
                insert_as(db, role, kind, aggregate)
        insert_as(db, role, "system.config_updated", "system")
    assert len(query("SELECT seq FROM events")) == 4


@pytest.mark.parametrize("kind", ["system.config_revision", "system.config_updated"])
def test_history_guard_rejects_untrusted_records(migrated_database, query, alembic_runner, kind):
    db = migrated_database
    alembic_runner(db.url, "downgrade", "0003")
    insert_as(db, "worker", kind)
    with pytest.raises(RuntimeError, match="Cannot verify existing configuration history"):
        alembic_runner(db.url, "upgrade", "head")
    assert query("SELECT version_num FROM alembic_version")[0][0] == "0003"
    assert query("SELECT event_type FROM events")[0][0] == kind


def test_history_downgrade_preserves_events(migrated_database, query, alembic_runner):
    db = migrated_database
    insert_as(db, "api", "system.config_revision")
    alembic_runner(db.url, "downgrade", "0003")
    assert query("SELECT to_regprocedure('public.guard_config_history()') IS NULL")[0][0]
    assert query("SELECT event_type FROM events")[0][0] == "system.config_revision"
