"""Student-scoped session request deduplication (phase2 §2.4.2)."""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE sessions ADD COLUMN client_request_digest VARCHAR(64);")
    op.execute("CREATE UNIQUE INDEX ux_sessions_student_request ON sessions (student_id, client_request_digest);")


def downgrade() -> None:
    # Keep writes out between the data-loss check and the transactional DDL.
    op.execute("LOCK TABLE sessions IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM sessions WHERE client_request_digest IS NOT NULL)"
    )):
        raise RuntimeError("Cannot discard existing session request digests")
    op.execute("DROP INDEX ux_sessions_student_request")
    op.execute("ALTER TABLE sessions DROP COLUMN client_request_digest")
