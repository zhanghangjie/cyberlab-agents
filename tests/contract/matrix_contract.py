"""解析 phase2 v1.6 §2.6 权限矩阵并与实际 DB 权限比对（R-019）。

governance §1.3.4 允许审计/契约测试专用路径运行期读取 docs/；本模块纯函数、不连 DB。
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PHASE2_DOC = REPO_ROOT / "docs" / "phase2-architecture.md"
SERVICES = ("api", "worker", "llm_gateway", "sandbox_manager")
ROLE_BY_SERVICE = {
    "api": "cyberlab_api", "worker": "cyberlab_worker",
    "llm_gateway": "cyberlab_llm_gateway", "sandbox_manager": "cyberlab_sandbox_manager"}
# §2.6 图例（R-017）：R=SELECT；W=INSERT；R+W=SELECT+INSERT；RW=四种 DML；-=空集。
SYMBOL_PRIVS = {"R": frozenset({"SELECT"}), "W": frozenset({"INSERT"}),
                "R+W": frozenset({"SELECT", "INSERT"}),
                "RW": frozenset({"SELECT", "INSERT", "UPDATE", "DELETE"}), "-": frozenset()}
GRANT_COUNTS = {"api": 25, "worker": 22, "llm_gateway": 3, "sandbox_manager": 8}
SEQUENCE_NAME, SEQUENCE_PRIVS = "events_seq_seq", frozenset({"USAGE", "SELECT"})
HEADER = ["表", "api", "worker", "llm_gateway", "sandbox_manager", "migrate"]


class MatrixError(ValueError):
    """§2.6 结构或计数不符合契约。"""


class MatrixMismatchError(AssertionError):
    """期望矩阵与实际数据库权限不一致。"""


@dataclass(frozen=True)
class Matrix:
    tables: Mapping[str, Mapping[str, frozenset[str]]]; schema_privs: Mapping[str, frozenset[str]]
    sequence_privs: Mapping[str, frozenset[str]]; sequence_name: str = SEQUENCE_NAME


@dataclass(frozen=True)
class Diff:
    service: str; scope: str; expected: frozenset[str]; actual: frozenset[str]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_matrix(path: Path | None = None) -> Matrix:
    """解析 §2.6 并校验 25 表 / 58 授 / 42 撤 / events 序列规则。"""
    lines = (path or PHASE2_DOC).read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("### 2.6")), None)
    if start is None:
        raise MatrixError("未找到 §2.6")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("### ")), len(lines))
    section = lines[start:end]
    header = next((i for i, line in enumerate(section)
                   if line.lstrip().startswith("|") and _cells(line) == HEADER), None)
    if header is None:
        raise MatrixError("§2.6 未找到矩阵表头")
    tables: dict[str, dict[str, frozenset[str]]] = {}
    for line in section[header + 1:]:
        if not line.lstrip().startswith("|"):
            break
        cells = _cells(line)
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        if len(cells) != 6:
            raise MatrixError(f"矩阵行列数应为 6：{line!r}")
        table, *symbols, migrate = cells
        if migrate != "DDL" or table in tables:
            raise MatrixError(f"migrate 列或表名异常：{line!r}")
        row: dict[str, frozenset[str]] = {}
        for service, symbol in zip(SERVICES, symbols):
            if symbol not in SYMBOL_PRIVS:
                raise MatrixError(f"{table}×{service} 未知符号 {symbol!r}")
            row[service] = SYMBOL_PRIVS[symbol]
        tables[table] = row
    if len(tables) != 25:
        raise MatrixError(f"§2.6 应解析 25 表，实际 {len(tables)}")
    counts = {s: sum(1 for row in tables.values() if row[s]) for s in SERVICES}
    dashes = sum(1 for row in tables.values() for s in SERVICES if not row[s])
    if counts != GRANT_COUNTS or sum(counts.values()) != 58 or dashes != 42:
        raise MatrixError(f"§2.6 计数漂移：{counts} / 撤 {dashes}")
    if "events" not in tables:
        raise MatrixError("§2.6 缺少 events 行")
    seq_roles = frozenset(s for s in SERVICES if "INSERT" in tables["events"][s])
    text = "\n".join(section)
    if (seq_roles != frozenset({"api", "worker", "sandbox_manager"})
            or SEQUENCE_NAME not in text or "USAGE, SELECT ON SEQUENCE" not in text):
        raise MatrixError(f"§2.6 序列规则不符：{seq_roles}")
    return Matrix(tables, {s: frozenset({"USAGE"}) for s in SERVICES},
                  {s: SEQUENCE_PRIVS if s in seq_roles else frozenset() for s in SERVICES})


def compare_matrix(expected: Matrix, actual_tables: Mapping[str, Mapping[str, Sequence[str]]],
                   actual_schema: Mapping[str, Sequence[str]],
                   actual_sequence: Mapping[str, Sequence[str]],
                   actual_catalog: Sequence[str] | None = None) -> list[Diff]:
    """逐格比较表权限、schema USAGE 与 events_seq_seq 权限，返回全部差异。"""
    diffs: list[Diff] = []
    if actual_catalog is not None:
        catalog = frozenset(actual_catalog)
        if catalog != frozenset(expected.tables):
            diffs.append(Diff("*", "catalog", frozenset(expected.tables), catalog))
    for service in SERVICES:
        actual_service = actual_tables.get(service, {})
        for table, cells in expected.tables.items():
            want, got = cells[service], frozenset(actual_service.get(table, ()))
            if got != want:
                diffs.append(Diff(service, f"table:{table}", want, got))
        if actual_catalog is None:
            for table in set(actual_service) - set(expected.tables):
                got = frozenset(actual_service[table])
                if got:
                    diffs.append(Diff(service, f"table:{table}", frozenset(), got))
        want, got = expected.schema_privs[service], frozenset(actual_schema.get(service, ()))
        if got != want:
            diffs.append(Diff(service, "schema:public", want, got))
        want = expected.sequence_privs[service]
        got = frozenset(actual_sequence.get(service, ()))
        if got != want:
            diffs.append(Diff(service, f"sequence:{expected.sequence_name}", want, got))
    return diffs


def format_diffs(diffs: Sequence[Diff]) -> str:
    return "; ".join(f"{d.service} {d.scope} 缺 {sorted(d.expected - d.actual)} "
                     f"多 {sorted(d.actual - d.expected)}" for d in diffs)


def assert_no_diffs(diffs: Sequence[Diff]) -> None:
    if diffs:
        raise MatrixMismatchError("§2.6 权限矩阵与实际数据库不一致：" + format_diffs(diffs))

