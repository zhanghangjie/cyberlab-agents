"""Isolated log worker entrypoint. No automatic restart takeover."""
import argparse
import asyncio
import signal

from cyberlab.db.session import SessionFactory, engine
from cyberlab.dispatcher.worker import run_worker


async def main(exclusive_restart):
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))
    try:
        await run_worker(SessionFactory, stop, exclusive_restart=exclusive_restart)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exclusive-restart", action="store_true", help="All prior workers must be stopped")
    asyncio.run(main(parser.parse_args().exclusive_restart))
