import asyncio

import asyncpg
import pytest

from cyberlab.common import config

@pytest.fixture
async def lab(migrated_database):
    service = config.ConfigService(migrated_database.role_urls["cyberlab_api"])
    writer = await asyncpg.connect(**migrated_database.role_connect_kwargs["cyberlab_api"])
    try:
        yield service, writer
    finally:
        assert await asyncio.gather(service.stop(), writer.close(), return_exceptions=True) == [None, None]

async def _change(writer, value=1, *, event="system.config_updated"):
    await writer.execute("UPDATE system_config SET config_json = $1::jsonb WHERE config_key = 'elo.k_factor'", str(value))
    if event:
        return await writer.fetchval(
            "INSERT INTO events (event_id, event_type, aggregate_type, aggregate_id, visibility, payload_json) "
            "VALUES (gen_random_uuid()::text, $1, 'system', 'elo.k_factor', 'admin', '{}') RETURNING seq", event,
        )

async def _wait_for(predicate):
    async with asyncio.timeout(6):
        while not predicate():
            await asyncio.sleep(0.02)

async def test_listen_reload(lab, monkeypatch):
    service, writer = lab
    monkeypatch.setattr(config, "_POLL_SECONDS", 60)
    await service.start()
    seq = await _change(writer)
    await writer.execute("SELECT pg_notify('cyberlab_events', 'wake')")
    await _wait_for(lambda: service._cursor == seq)
    assert service.get_int("elo.k_factor") == 1

async def test_polling_fallback(lab, monkeypatch):
    service, writer = lab
    fetchval = asyncpg.Connection.fetchval
    before = after = 0
    async def commit_across_watermark(conn, query):
        nonlocal before, after
        monkeypatch.setattr(asyncpg.Connection, "fetchval", fetchval)
        assert await fetchval(conn, "SELECT pg_listening_channels()") == "cyberlab_events"
        before = await _change(writer)
        async with writer.transaction():
            after = await _change(writer, 2)
            await _change(writer, 2, event="test.unrelated")
            return await fetchval(conn, query)
    monkeypatch.setattr(asyncpg.Connection, "fetchval", commit_across_watermark)
    await service.start()
    assert service._cursor == before and service.get_int("elo.k_factor") == 2
    await _wait_for(lambda: service._cursor == after)

async def test_stop_cancels_listener(lab):
    service, _ = lab
    await service.start()
    task, conn = service._task, service._connection
    await service.stop()
    assert task.cancelled() and conn.is_closed()

@pytest.mark.parametrize("fault", ["reconnect", "incremental_read", "1.0", "1.5", "true"])
async def test_reconnect_reloads(lab, monkeypatch, caplog, fault):
    service, writer = lab
    monkeypatch.setattr(config._LOG, "disabled", False)
    await service.start()
    disconnect = fault == "reconnect"
    read_error = disconnect or fault == "incremental_read"
    fetch = asyncpg.Connection.fetch
    async def fail_read_once(conn, query):
        monkeypatch.setattr(asyncpg.Connection, "fetch", fetch)
        return await fetch(conn, "SELECT 1 / 0")
    if read_error:
        monkeypatch.setattr(asyncpg.Connection, "fetch", fail_read_once)
    seq = await _change(writer, 1 if read_error else fault, event=None if disconnect else "system.config_updated")
    if disconnect:
        service._connection.terminate()
    await _wait_for(lambda: ("数据库读取失败" if read_error else "配置重载失败") in caplog.text)
    assert service._cursor == 0 and service.get_int("elo.k_factor") == 32
    if not read_error:
        await _change(writer, event=None)
    await _wait_for(lambda: service.get_int("elo.k_factor") == 1)
    assert service._cursor == (seq or 0)


async def test_restart_after_listener_disconnect(lab):
    service, writer = lab
    count = "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND usename=current_user"
    baseline = await writer.fetchval(count)
    clock = asyncio.get_running_loop().time
    for value in (21, 22):
        await service.start()
        assert await writer.fetchval(count) == baseline + 1
        started = clock()
        service._connection.terminate()
        seq = await _change(writer, value)
        await _wait_for(lambda: service._cursor == seq)
        elapsed = clock() - started
        assert service.get_int("elo.k_factor") == value
        await service.stop()
        async with asyncio.timeout(3):
            while (remaining := await writer.fetchval(count)) != baseline:
                await asyncio.sleep(0.02)
        print(f"Config seq={seq} recovery_ms={elapsed*1000:.1f} connections={baseline}->{remaining}")
