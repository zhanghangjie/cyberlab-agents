"""Read-only worker assessment. No task registration or state transitions."""
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.agents.evaluator import PracticalBreakdown, score_log
from cyberlab.common.db.repositories.evaluation import read_log_evidence


async def assess_log_session(db: AsyncSession, session_id: str) -> PracticalBreakdown:
    return score_log(*await read_log_evidence(db, session_id))
