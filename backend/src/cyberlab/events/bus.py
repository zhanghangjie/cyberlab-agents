import logging
from typing import Literal

from sqlalchemy import text

from cyberlab.db.session import SessionFactory


async def notify_committed(seq: int) -> Literal["notified", "missed"]:
    committed = False
    try:
        async with SessionFactory() as session:
            await session.execute(text("SELECT pg_notify('cyberlab_events', :seq)"), {"seq": str(seq)})
            await session.commit()
            committed = True
    except Exception:
        logging.getLogger(__name__).warning("Event notification database operation failed")
    return "notified" if committed else "missed"
