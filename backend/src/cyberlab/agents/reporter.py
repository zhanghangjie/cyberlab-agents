"""Pure evidence-only log practice draft (R-057)."""
from datetime import UTC, datetime
from decimal import Decimal

_LABELS = {"submission": "提交", "suspicious_source": "可疑来源", "timeline": "时间线", "remediation": "处置建议"}


def log_draft(ended_at: datetime, practical: Decimal | None, missing: list[str]) -> tuple[str, dict]:
    stamp = ended_at.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    sections = (
        ("练习时间线", f"练习结束：{stamp}"),
        ("实战评价", "证据不足，待教师复核。" if practical is None else f"实战分：{practical:.2f}（待教师复核）"),
        ("缺失证据", "、".join(_LABELS[key] for key in missing) or "无"),
    )
    markdown = "\n\n".join(f"## {title}\n{body}" for title, body in sections)
    return markdown, {
        "sections": [{"heading": title, "source_refs": []} for title, _ in sections],
        "missing_evidence": list(missing),
        "degraded": True,
    }
