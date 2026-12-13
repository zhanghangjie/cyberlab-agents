"""Weight selection with migrated PostgreSQL and the API role."""
import asyncio
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_classes import classes_api as classes_api  # noqa: PLC0414

from cyberlab.api.schemas.weights import WeightConfigView
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.weight_configs import WeightConfigsRepository
from cyberlab.db.models.weight_configs import WeightConfig

VALUES = dict(practical=0.4, innovation=0.3, teamwork=0.1, literacy=0.2)
OTHER = dict(practical=0.3, innovation=0.4, teamwork=0.1, literacy=0.2)


async def test_class_weight_precedes_global(classes_api):
    _, engine, _ = classes_api
    async with async_sessionmaker(engine).begin() as db:
        repo = WeightConfigsRepository(db)
        seed = await repo.current("a")
        assert seed.scope == "global" and seed.version == 1
        assert await ClassesRepository(db).get("t1", "teacher", "a", for_update=True)
        first, created, wins = await repo.save_locked("a", "t1", seed.config_json, None)
        assert created and wins and first.version == 1
        assert await repo.save_locked("a", "t1", seed.config_json, None) == (first, False, True)
        assert await repo.current("b") is seed
        assert await repo.current("a") is first
        assert WeightConfigView.model_validate(first).created_at >= seed.created_at


async def test_future_weight_activation(classes_api):
    _, engine, _ = classes_api
    sessions = async_sessionmaker(engine)
    async with sessions.begin() as db:
        repo = WeightConfigsRepository(db)
        assert await repo.lock_global()
        now = await db.scalar(select(func.statement_timestamp()))
        future = now + timedelta(seconds=1)
        scheduled, created, wins = await repo.save_locked(None, "a1", VALUES, future)
        assert created and not wins
        assert (await repo.current(None)).version == 1
        assert await repo.save_locked(None, "a1", VALUES, future) == (scheduled, False, False)
        for values in (VALUES, OTHER):
            row, created, wins = await repo.save_locked(None, "a1", values, now)
            assert created and wins
        assert (await repo.current(None)).version == 4
    async with sessions.begin() as db:
        history = list(await db.scalars(select(WeightConfig).order_by(WeightConfig.version)))
        assert [r.is_active for r in history] == [False, False, False, True]
        assert history[1].config_json == VALUES and history[1].effective_from == future
        await db.scalar(select(func.pg_sleep(1)))
        repo = WeightConfigsRepository(db)
        assert await repo.current(None) is history[1]
        assert await repo.lock_global()
        immediate, created, wins = await repo.save_locked(None, "a1", VALUES, None)
        assert created and wins and immediate.version == 5


async def test_concurrent_global_versions(classes_api):
    _, engine, _ = classes_api
    sessions = async_sessionmaker(engine)

    async def write(values):
        async with sessions.begin() as db:
            repo = WeightConfigsRepository(db)
            assert await repo.lock_global()
            row, created, wins = await repo.save_locked(None, "a1", values, None)
            assert created and wins
            return row.version

    assert sorted(await asyncio.gather(write(VALUES), write(OTHER))) == [2, 3]
    async with sessions.begin() as db:
        assert (await WeightConfigsRepository(db).current(None)).version == 3
