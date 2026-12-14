"""Protect configuration history without changing the role matrix (phase2 §2.4.1)."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_BODY = """
BEGIN
    IF current_user <> 'cyberlab_api' THEN
        RAISE EXCEPTION 'configuration history requires API role' USING ERRCODE = '42501';
    END IF;
    RETURN NEW;
END;
"""
_PREDICATE = ("((((new.event_type)::text = 'system.config_revision'::text) OR "
              "(((new.event_type)::text = 'system.config_updated'::text) AND "
              "((new.aggregate_type)::text = 'system_config'::text))))")


def upgrade() -> None:
    db = op.get_bind()
    op.execute("LOCK TABLE public.events IN SHARE ROW EXCLUSIVE MODE")
    if db.scalar(sa.text("""
        SELECT EXISTS (SELECT 1 FROM public.events WHERE event_type='system.config_revision'
            OR (event_type='system.config_updated' AND aggregate_type='system_config'))
    """)):
        # Stamp/replay may already have the enabled BEFORE INSERT FOR EACH ROW guard.
        guarded = db.scalar(sa.text("""
            SELECT p.prosrc = :body AND NOT p.prosecdef AND t.tgenabled='O' AND t.tgtype=7
              AND t.tgfoid=to_regprocedure('public.guard_config_history()')
              AND split_part(split_part(pg_get_triggerdef(t.oid), ' WHEN ', 2), ' EXECUTE ', 1) = :predicate
            FROM pg_trigger t JOIN pg_proc p ON p.oid=t.tgfoid
            WHERE t.tgrelid='public.events'::regclass AND t.tgname='guard_config_history'
        """), {"body": _BODY, "predicate": _PREDICATE})
        if not guarded:
            raise RuntimeError("Cannot verify existing configuration history")
    op.execute(f"""
        CREATE OR REPLACE FUNCTION public.guard_config_history() RETURNS trigger
        LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog AS $${_BODY}$$
    """)
    op.execute("""
        CREATE OR REPLACE TRIGGER guard_config_history BEFORE INSERT ON public.events
        FOR EACH ROW WHEN (NEW.event_type = 'system.config_revision' OR
            (NEW.event_type = 'system.config_updated' AND NEW.aggregate_type = 'system_config'))
        EXECUTE FUNCTION public.guard_config_history()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER guard_config_history ON public.events")
    op.execute("DROP FUNCTION public.guard_config_history()")
