"""Single synthetic observations only. No runtime, cryptography or clock tests."""

# Session, sandbox, kind, owner, scenario version, generation, operation.
Binding = tuple[str, str, str, str, str, str, str]
Row = tuple[Binding, str, str | int]


def _http(facts: dict) -> bool:
    status = facts.get("status")
    if type(status) is not int or not 200 <= status <= 599:
        return False
    expected = dict(prepare="first_verified", forward="once", status=status,
                    upstream="complete_safe_origin")
    if status >= 300:
        expected.update(transaction="unchanged", response="withheld")
    elif facts.get("transaction") == "not_committed":
        expected.update(transaction="not_committed", activation="none", response="withheld")
    else:
        expected.update(transaction="committed", activation="both_states_and_events_once")
        if facts.get("commit_ack") == "lost":
            expected["commit_ack"] = "lost"
            if facts.get("result") == "unknown":
                expected.update(result="unknown", response="withheld")
            else:
                expected.update(result="verified_original", authorization="still_valid",
                                response="once")
        else:
            expected.update(commit_ack="verified", authorization="still_valid", response="once")
    return facts == expected and list(facts) == list(expected)


def _recovery(facts: dict) -> bool:
    # One interrupted range cleanup. Physical checks are independent.
    prefix = dict(stop="committed", restart="observed", old_executor="fenced",
                  intent="verified_current")
    resources = dict(container="absent", endpoint="absent", network="absent")
    if facts.get("container") == "remaining":
        resources["container"] = "remaining"
        suffix = dict(terminal="pending", slot="held")
    elif facts.get("terminal") == "unknown":
        suffix = dict(terminal="unknown", slot="held")
    else:
        suffix = dict(effects="settled", terminal="destroyed_event_visible", slot="returned_once")
    names = list(facts)
    return (facts == {**prefix, **resources, **suffix}
            and names[:len(prefix)] == list(prefix)
            and names[-len(suffix):] == list(suffix))


def matches_transition(binding: Binding, rows: tuple[Row, ...]) -> bool:
    """Match only the selected first-access or restart evidence, never execute it."""
    if (type(binding) is not tuple or len(binding) != 7
            or not all(type(x) is str for x in binding)
            or binding[:5] != ("session_a", "sandbox_a", "range", "owner_a", "version_a")
            or binding[5] not in ("generation_a", "generation_b")
            or binding[6] not in ("access_a", "cleanup_a")
            or type(rows) is not tuple):
        return False
    facts = {}
    for row in rows:
        if type(row) is not tuple or len(row) != 3:
            return False
        observed, name, value = row
        if (type(observed) is not tuple or not all(type(x) is str for x in observed)
                or observed != binding or type(name) is not str or name in facts
                or type(value) not in (str, int)):
            return False
        facts[name] = value
    return _http(facts) if binding[6] == "access_a" else _recovery(facts)
