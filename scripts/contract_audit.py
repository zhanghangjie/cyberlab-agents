"""契约审计脚本（E-01 / D-07 落地，只读 docs/，标准库实现）。

检查项：
1. SQL 表计数与文档声明一致；
2. 路由表（§3.3）引用的类型在 TS/Pydantic 契约中均有定义；
3. 路由表"主要错误"列引用的错误码均已登记在 §3.2；
4. M-01~M-08 锁死的关键字段名在 TS 契约中真实存在；
5. 事件类型枚举与事件 payload schema 表覆盖一致；
6. system_config 种子覆盖关键默认参数（S-15 + 评分/Elo 系数）；
7. DoR 检查表存在且 P0 项标记 [x]。

用法：python scripts/contract_audit.py  （退出码 0=全部通过）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "phase2-architecture.md"

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def fences(text: str, lang: str) -> list[str]:
    out, i = [], 0
    for m in re.finditer(rf"```{lang}\n(.*?)```", text, re.S):
        out.append(m.group(1))
    return out


def section(text: str, start: str, end: str | None = None) -> str:
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    text = DOC.read_text(encoding="utf-8")

    # 1. 表计数
    tables = re.findall(r"^CREATE TABLE (\w+)", text, re.M)
    declared = re.search(r"共 \*\*(\d+) 张表\*\*", text)
    if declared:
        check("SQL 表计数与文档声明一致",
              int(declared.group(1)) == len(tables),
              f"DDL={len(tables)} 声明={declared.group(1)}")
    else:
        check("文档声明了表总数", False, "未找到'共 **N 张表**'声明")

    # 2. 路由表引用的类型都有定义
    ts_all = "\n".join(fences(text, "ts"))
    py_all = "\n".join(fences(text, "python"))
    route_sec = section(text, "### 3.3", "### 3.4")
    referenced: set[str] = set()
    for m in re.finditer(r"`([A-Z][A-Za-z0-9_]*)`", route_sec):
        referenced.add(m.group(1))
    defined = set(re.findall(r"(?:export interface|export type|class)\s+(\w+)", ts_all))
    defined |= set(re.findall(r"class\s+(\w+)", py_all))
    missing = sorted(n for n in referenced if n not in defined)
    check("路由表引用的类型全部有定义", not missing,
          f"缺失: {missing}" if missing else f"{len(referenced)} 个引用全部命中")

    # 3. 错误码登记
    code_table = section(text, "### 3.2", "### 3.3")
    registered = set(re.findall(r"`([A-Z][A-Z0-9_]{2,})`", code_table))
    used = set(re.findall(r"`?([A-Z][A-Z0-9_]{2,})`?", route_sec))
    used = {c for c in used if "_" in c or c in ("POLICY_BLOCKED",)}
    unregistered = sorted(c for c in used if c not in registered and not c.startswith("Page"))
    check("路由表引用的错误码均已登记", not unregistered, f"未登记: {unregistered}")

    # 4. M-01~M-08 锁死字段在契约（TS 或 DDL）中真实存在
    sql_all = " ".join(fences(text, "sql"))
    locked = ["session_id", "sandbox_id", "lease_expires_at", "artifact_status", "report_status",
              "weights_snapshot", "config_json", "hint_level_granted", "client_seq", "process_penalty",
              "sandbox_kind", "grading_deadline", "student_no", "missing_evidence", "revision_kind",
              "must_change_password", "end_reason"]
    absent = [k for k in locked
              if not (re.search(rf"\b{k}\b", ts_all) or re.search(rf"\b{k}\b", sql_all))]
    check("M-01~M-08 与决议锁死字段在契约中存在", not absent, f"缺失: {absent}")

    # 5. 事件枚举与 payload schema 表覆盖
    ev_sec = section(text, "### 3.8", "### 3.9")
    union = "\n".join(fences(ev_sec, "ts"))
    members = set(re.findall(r"'([a-z][a-z0-9_.]*)'", union))
    covered = set(re.findall(r"`([a-z][a-z0-9_.]*)`", ev_sec))
    uncovered = sorted(m for m in members if m not in covered)
    check("事件类型枚举均有 payload schema 定义", not uncovered, f"未覆盖: {uncovered}")

    # 6. system_config 种子覆盖关键默认参数
    seed_text = " ".join(fences(text, "sql"))
    required_keys = [
        ("evaluation.web_weights", "0.40"),
        ("evaluation.engagement", "artifact_target"),
        ("evaluation.min_available_components", "2"),
        ("elo.k_factor", "32"),
        ("elo.hint_multiplier", "0.5"),
        ("scenario.default_difficulty_elo", "1500"),
        ("session.max_active_per_student", "2"),
        ("sandbox.start_timeout_seconds", "120"),
        ("sandbox.lease_ttl_seconds", "3600"),
        ("sandbox.heartbeat_grace_seconds", "180"),
        ("llm.token_budget_per_session", "10000"),
        ("terminal.ticket_ttl_seconds", "60"),
        ("range.cookie_ttl_seconds", "1800"),
        ("rate_limit.login_per_minute", "5"),
    ]
    missing_keys = [k for k, v in required_keys
                    if k not in seed_text or not re.search(re.escape(v), seed_text)]
    check("system_config 种子覆盖关键默认参数（S-15/A-02/A-03）", not missing_keys, f"缺失: {missing_keys}")

    # 7. DoR 检查表
    dor = section(text, "Definition of Ready", None) if "Definition of Ready" in text else ""
    p0 = ["A-01", "A-02", "A-04", "A-05", "A-06", "A-07"]
    unchecked = [p for p in p0 if p in dor and f"`[ ]`" in dor] if dor else p0
    check("DoR 检查表存在且 P0 项标记 [x] 已闭合", dor != "" and not unchecked,
          f"存在: {bool(dor)}; 未闭合: {unchecked}")

    print(f"\n{'=' * 50}\n共 {len(FAILURES)} 项未通过")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
