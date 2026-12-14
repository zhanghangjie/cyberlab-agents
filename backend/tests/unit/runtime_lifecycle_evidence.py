"""R-063 synthetic observations in integer seconds. No clock, database or runtime."""

# Fixed range fixture. Every observation carries its generation, intent and epoch.
def _facts(rows, intent):
    if type(rows) is not tuple:
        return {}
    facts = {}
    for row in rows:
        if type(row) is not tuple or len(row) != 5:
            return {}
        generation, operation, epoch, name, value = row
        if (not all(type(x) is str for x in (generation, operation, name))
                or type(epoch) is not int or (generation, operation, epoch) != ("g2", intent, 3)
                or name in facts or type(value) not in (str, int)):
            return {}
        facts[name] = value
    return facts


def timing(rows):
    """One ready check, credential check or heartbeat with a known prior snapshot."""
    data = _facts(rows, "time")
    request, lock = data.pop("arrived", None), data.pop("locked", None)
    if not (type(request) is type(lock) is int and 0 <= request <= lock):
        return False
    case = data.pop("case", None)
    if case == "start":  # intent at 900, watchdog 120, healthy with proxy
        return request >= 900 and data == dict(state="ready" if lock < 1020 else "failed")
    if case == "credential":  # independent security expiry at 1180
        return request >= 1000 and data == dict(valid=int(lock < 1180))
    # Ready at 1000. Original TTL 300, previous cap 600, grace 180.
    previous = data.pop("heartbeat", None)
    cap, grace = data.pop("cap", None), data.pop("grace", None)
    current_ttl = data.pop("current_ttl", None)
    if (not all(type(x) is int for x in (previous, cap, grace, current_ttl))
            or not 60 <= current_ttl <= cap <= 14400 or not 31 <= grace <= min(3600, current_ttl)
            or previous not in (0, 1150, 1300, 1450)
            or request < 1000 or lock < previous):
        return False
    h = previous or 1000
    expiry = min(h + 300, 1600)
    if case in ("stop_won", "replayed", "invalid"):
        reason = "original_stop" if case == "stop_won" else "none"
        return data == dict(reason=reason, expires=expiry, heartbeat_after=previous, renewed=0)
    if case not in ("renew", "scan"):
        return False
    stages = [(expiry, h + 180)]
    if case == "renew":
        stages.append((1000 + cap, h + grace))
    for deadline, limit in stages:
        if lock > min(deadline, limit):
            return data == dict(reason="ttl" if lock > deadline else "heartbeat",
                                expires=expiry, heartbeat_after=previous, renewed=0)
    if case == "scan":
        return data == dict(reason="none", expires=expiry, heartbeat_after=previous, renewed=0)
    return data == dict(reason="none", expires=min(lock + 300, 1000 + cap),
                        heartbeat_after=lock, renewed=1)


def backoff(history, rows):
    """Confirmed failed rounds (number, claim, failure, next due), then a restart."""
    if type(history) is not tuple or not 1 <= len(history) <= 4:
        return False
    due = 0
    for number, record in enumerate(history):
        if (type(record) is not tuple or len(record) != 6
                or any(type(x) is not str for x in record[:2])
                or record[:2] != ("g2", "cleanup")
                or any(type(x) is not int for x in record[2:])):
            return False
        index, claim, failed, planned = record[2:]
        if index != number or not due <= claim <= failed:
            return False
        due = failed + (1, 3, 9)[number] if number < 3 else -1
        if planned != due:
            return False
    data = _facts(rows, "cleanup")
    restart = data.pop("restart", None)
    if type(restart) is not int or restart < failed:
        return False
    if due == -1:
        return data == dict(state="orphaned", alert=1, claims=0, slot="held")
    if restart < due:
        return data == dict(wait=due - restart, claims=0, slot="held")
    return data == dict(round=len(history), claims=1, slot="held")


def recovered(rows):
    """Required positive proofs for resuming a step or reusing a released slot."""
    data = _facts(rows, "cleanup")
    proof = dict(old_issuer="disabled", independent="verified", revoked_epoch=2)
    if data.get("action") == "reclaim":
        return data == dict(proof, action="reclaim", external="never_executed",
                            step="pending", claims=1, slot="held")
    if data.get("action") == "hold":
        return (data.get("external") in ("pending", "unknown")
                and data == dict(proof, action="hold", external=data["external"],
                                 claims=0, slot="held"))
    if data.get("kind") not in ("range", "code_exec"):
        return False
    source = data.get("source")
    if source not in ("stopping", "failed", "orphaned"):
        return False
    resource = "absent" if data["kind"] == "range" else "not_applicable"
    return data == dict(proof, action="release", source=source, kind=data["kind"], external="settled",
                        claims=0, container="absent", network=resource, endpoint=resource,
                        pending=0, prior_release=0, terminal="event_and_release_visible",
                        releases=1)
