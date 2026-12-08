"""§2.6 解析/比较纯单元自测（R-019，不连 DB）：缺/多授权与序列差异均须 FAIL。"""
from __future__ import annotations

import pytest
from conftest import assert_safe_test_cluster
from matrix_contract import (
    SERVICES, MatrixMismatchError, assert_no_diffs, compare_matrix, parse_matrix,
)


def _actuals(matrix):
    return ({s: {t: set(row[s]) for t, row in matrix.tables.items()} for s in SERVICES},
            {s: set(p) for s, p in matrix.schema_privs.items()},
            {s: set(p) for s, p in matrix.sequence_privs.items()})


def _diffs(matrix, actuals):
    return compare_matrix(matrix, *actuals, actual_catalog=matrix.tables)


def _assert_fail(matrix, actuals, service, scope, missing=(), extra=()):
    diffs = _diffs(matrix, actuals)
    assert any(d.service == service and d.scope == scope
               and d.expected - d.actual == set(missing)
               and d.actual - d.expected == set(extra) for d in diffs)
    with pytest.raises(MatrixMismatchError, match=scope.split(":")[0]):
        assert_no_diffs(diffs)


def test_parse_phase2_v16_matrix():
    matrix = parse_matrix()
    assert len(matrix.tables) == 25
    assert sum(1 for row in matrix.tables.values() for s in SERVICES if row[s]) == 58
    assert sum(1 for row in matrix.tables.values() for s in SERVICES if not row[s]) == 42
    events = matrix.tables["events"]
    assert (events["api"], events["worker"], events["llm_gateway"],
            events["sandbox_manager"]) == (
        frozenset({"SELECT", "INSERT"}), frozenset({"INSERT"}),
        frozenset(), frozenset({"INSERT"}))
    assert matrix.tables["evaluation_revisions"]["api"] == frozenset({"SELECT", "INSERT"})
    assert (matrix.tables["learning_signals"]["api"], matrix.tables["terminal_tickets"]["api"],
            matrix.tables["policy_events"]["llm_gateway"]) == (
        frozenset({"INSERT"}), frozenset({"INSERT"}), frozenset({"INSERT"}))
    assert matrix.sequence_privs["api"] == frozenset({"USAGE", "SELECT"})
    assert matrix.sequence_privs["llm_gateway"] == frozenset()


def test_identical_permissions_pass():
    matrix = parse_matrix()
    assert _diffs(matrix, _actuals(matrix)) == []
    assert_no_diffs([])


def test_missing_grant_fails():
    matrix = parse_matrix()
    actuals = _actuals(matrix)
    actuals[0]["api"]["events"].discard("SELECT")
    _assert_fail(matrix, actuals, "api", "table:events", missing={"SELECT"})


def test_extra_grant_fails():
    matrix = parse_matrix()
    actuals = _actuals(matrix)
    actuals[0]["api"]["learning_signals"].add("UPDATE")
    _assert_fail(matrix, actuals, "api", "table:learning_signals", extra={"UPDATE"})


def test_missing_sequence_privilege_fails():
    matrix = parse_matrix()
    actuals = _actuals(matrix)
    actuals[2]["worker"].discard("SELECT")
    _assert_fail(matrix, actuals, "worker", "sequence:events_seq_seq", missing={"SELECT"})


def test_extra_sequence_privilege_fails():
    matrix = parse_matrix()
    actuals = _actuals(matrix)
    actuals[2]["llm_gateway"].update({"USAGE", "SELECT"})
    _assert_fail(
        matrix, actuals, "llm_gateway", "sequence:events_seq_seq",
        extra={"USAGE", "SELECT"})


@pytest.mark.parametrize(("host", "database", "databases", "marker"), [
    ("localhost", "postgres", ["postgres", "template0", "template1"], "库名"),
    ("10.0.0.5", "cyberlab_test", ["postgres", "template0", "template1", "cyberlab_test"], "主机"),
    ("localhost", "cyberlab_test", ["postgres", "template0", "template1", "cyberlab_test", "shared_other"], "其他数据库"),
])
def test_cluster_guard_rejects_unsafe_targets(host, database, databases, marker):
    with pytest.raises(RuntimeError) as excinfo:
        assert_safe_test_cluster(host, database, databases)
    message = str(excinfo.value)
    assert marker in message
    assert "password" not in message.lower()
