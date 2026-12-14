"""Session creation transaction helpers (phase2 §2.3, R-045)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.config import ConfigService
from cyberlab.common.db.repositories.system_config import snapshot

_LIMIT = "session.max_active_per_student"
# The two-int key space is separate from the event store's bigint lock.
_LOCK = text("""
    SELECT current_setting('transaction_isolation'),
           pg_advisory_xact_lock(hashtext('sessions.student'), hashtext(:student))
""")
_ADMISSION = text("""
    SELECT count(*) FILTER (WHERE status IN ('provisioning', 'active', 'completing')) AS active_count,
           coalesce(max(attempt_no) FILTER (WHERE assignment_id = :assignment), 0) + 1 AS next_attempt
    FROM sessions WHERE student_id = :student
""")


async def next_attempt_if_capacity(
    db: AsyncSession, config: ConfigService, student_id: str, assignment_id: str,
) -> int | None:
    """Return None at capacity. The caller owns authorization and attempt eligibility.

    Keep the same transaction through eligibility checks, insert and event append.
    Historical numbers include aborted sessions regardless of attempt consumption.
    """
    if not db.in_transaction():
        raise RuntimeError("Session admission requires an open transaction")
    isolation = await db.scalar(_LOCK, {"student": student_id})
    if isolation != "read committed":
        raise RuntimeError("Session admission requires READ COMMITTED")

    # A separate statement after acquiring the lock sees the prior holder's commit.
    row = (await db.execute(_ADMISSION, {
        "student": student_id, "assignment": assignment_id,
    })).one()
    limit = config.get_int(_LIMIT)
    # The typed cache alone cannot prove provenance. Always verify this key's
    # revision chain and use the committed value if LISTEN has not caught up.
    verified = (await snapshot(db, {_LIMIT}))[_LIMIT].value
    if limit != verified:
        limit = verified
    return None if row.active_count >= limit else row.next_attempt
