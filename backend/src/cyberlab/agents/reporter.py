"""Pure evidence-only log practice draft (R-057)."""
from datetime import datetime
from decimal import Decimal

from cyberlab.common.report_template import log_draft as render


def log_draft(ended_at: datetime, practical: Decimal | None, missing: list[str]) -> tuple[str, dict]:
    return render(ended_at, practical, missing)
