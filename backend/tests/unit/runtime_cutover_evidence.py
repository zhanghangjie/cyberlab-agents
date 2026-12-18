"""R-064 synthetic checkpoints for two provable rows and one quarantined old row."""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Cutover:
    outcome: str
    timeline: tuple  # (checkpoint, second)
    mappings: tuple  # (old id, generation, reverse id)
    grants: tuple  # (obligation, transaction)
    old_writer: str
    quarantined: tuple
    retained: tuple
    window_end: int
    rollback_window_end: int
    replay_preserved_until: int


def _pairs(rows):
    return all(type(row) is tuple and len(row) == 2 and type(row[0]) is str
               and row[0] and type(row[1]) is int and row[1] > 0 for row in rows)


def matches_cutover(c):
    if type(c) is not Cutover or any(type(getattr(c, f.name)) is not f.type for f in fields(c)):
        return False
    if not _pairs(c.timeline) or not _pairs(c.grants) or c.old_writer != "disabled":
        return False
    when = dict(c.timeline)
    if len(when) != len(c.timeline) or list(when.values()) != sorted(when.values()):
        return False
    if (not all(type(v) is str for v in c.quarantined + c.retained)
            or c.quarantined != ("legacy_c", "isolated", "charged")
            or len(c.retained) != 4 or set(c.retained) != {"loss", "event", "history", "slot"}):
        return False
    origins, generations = set(), set()
    for row in c.mappings:
        if type(row) is not tuple or len(row) != 3 or not all(type(x) is str and x for x in row):
            return False
        old, generation, reverse = row
        if old not in ("legacy_a", "legacy_b") or old != reverse:
            return False
        if old in origins or generation in generations:
            return False
        origins.add(old)
        generations.add(generation)
    if not origins or not 0 < c.window_end < c.replay_preserved_until:
        return False
    prefix = ("close", "drain", "fence_and_verify", "baseline", "approved_expand",
              "disable_old_writes", "backfill")
    if c.outcome == "interrupted_closed":
        return (len(origins) == 1 and not c.grants and c.rollback_window_end == 0
                and tuple(when) == prefix + ("interrupt",))
    obligations = {"create", "owner", "revoke_public", "revoke_others", "minimal", "validator_only"}
    if (len(origins) != 2 or len(c.grants) != len(obligations)
            or {op for op, _ in c.grants} != obligations or len({tx for _, tx in c.grants}) != 1):
        return False
    activation = ("rotate", "invalidate_old", "reject_old", "verified_links_and_quota",
                  "constraints", "grant_commit", "evidence_events_revokers", "recovery_proxy",
                  "approved_run", "open")
    if not (when.get("reject_old", c.window_end) < c.window_end
            < when.get("verified_links_and_quota", 0)):
        return False
    if c.outcome == "open":
        return c.rollback_window_end == 0 and tuple(when) == prefix + activation
    if c.outcome != "rollback_closed":
        return False
    rollback = ("close_and_stop_claims", "revoke_execute", "drain_reconcile", "invalidate",
                "incompatible_closed")
    return (tuple(when) == prefix + activation + rollback
            and when["invalidate"] < c.rollback_window_end < c.replay_preserved_until)


def matches_cutover_recovery(interrupted, readback, opened, rolled_back, writer_checks):
    """R-064 §3.10.1 synthetic committed readback and sampled old-writer denials.

    A readback is (source, second, snapshot). Ordered checkpoints can share
    a second. These samples do not establish actual provenance or grant access.
    """
    if type(readback) is not tuple or len(readback) != 3:
        return False
    source, second, observed = readback
    if (type(source) is not str or source != "independent_committed" or type(second) is not int
            or not all(matches_cutover(c) for c in (interrupted, observed, opened, rolled_back))
            or observed is interrupted or observed != interrupted
            or interrupted.outcome != "interrupted_closed"
            or opened.outcome != "open" or rolled_back.outcome != "rollback_closed"):
        return False

    prefix = interrupted.timeline[:-1]
    if (opened.timeline[:len(prefix)] != prefix
            or rolled_back.timeline[:len(opened.timeline)] != opened.timeline
            or not interrupted.timeline[-1][1] <= second <= dict(opened.timeline)["rotate"]
            or not set(interrupted.mappings) <= set(opened.mappings)
            or set(opened.mappings) != set(rolled_back.mappings)
            or set(opened.grants) != set(rolled_back.grants)):
        return False
    for earlier, later in ((interrupted, opened), (opened, rolled_back)):
        if (earlier.quarantined != later.quarantined or set(earlier.retained) != set(later.retained)
                or earlier.window_end != later.window_end
                or earlier.replay_preserved_until > later.replay_preserved_until):
            return False

    start = next(i for i, (name, _) in enumerate(prefix) if name == "disable_old_writes")
    expected = (interrupted.timeline[start:] + (("readback", second),)
                + rolled_back.timeline[len(prefix):])
    if type(writer_checks) is not tuple or len(writer_checks) != len(expected):
        return False
    for row, checkpoint in zip(writer_checks, expected):
        if (type(row) is not tuple or len(row) != 3 or type(row[0]) is not str
                or type(row[1]) is not int or type(row[2]) is not str
                or row[:2] != checkpoint or row[2] != "disabled"):
            return False
    return True
