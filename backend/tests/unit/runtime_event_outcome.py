"""§2.5, §3.10.1, §5.4. Fixed synthetic business transactions, no SQL or delivery."""

_PLANS = {
    "class": (("class_change",), ("class.admin_mutation",), ()),
    "activation": (("consume", "running", "active", "result"),
                   ("sandbox.running", "session.activated"), ("nonce", "ticket")),
}


def matches_outcome(plan, fault, retained, durable, events, trace):
    """The independent scenario selects a class change or first terminal activation.

    Durable effects and (event, seq) rows exclude independent commits. None denotes
    unobserved durability. Trace starts at business execution and includes notices.
    """
    if type(plan) is not str or plan not in _PLANS or type(fault) is not str:
        return False
    effects, names, independent = _PLANS[plan]
    if (type(retained) is not tuple or not all(type(x) is str for x in retained)
            or retained != independent or type(trace) is not tuple or len(trace) < 2
            or type(trace[0]) is not str or trace[0] != "execute" or type(trace[1]) is not str):
        return False
    if fault == "unknown":
        return durable is None and events is None and trace == ("execute", "unknown")
    if type(durable) is not tuple or type(events) is not tuple:
        return False
    if fault != "none":
        failures = ("row_count", "first_event", "second_event", "result") if plan == "activation" else (
            "business", "first_event")
        return (fault in failures and not durable and not events and len(trace) == 3
                and type(trace[2]) is str and trace == ("execute", fault, "rollback"))
    if (trace[1] != "confirmed" or not all(type(x) is str for x in durable)
            or sorted(durable) != sorted(effects) or len(events) != len(names)):
        return False
    sequences = []
    for row, name in zip(events, names):
        if (type(row) is not tuple or len(row) != 2 or type(row[0]) is not str or row[0] != name
                or type(row[1]) is not int or row[1] <= (sequences[-1] if sequences else 0)):
            return False
        sequences.append(row[1])
    notified = []
    for notice in trace[2:]:
        if (type(notice) is not tuple or len(notice) != 2 or type(notice[0]) is not int
                or type(notice[1]) is not str or notice[1] not in ("notified", "missed")):
            return False
        notified.append(notice[0])
    return sorted(notified) == sequences
