"""R-066: closed synthetic projection, not a SQL privilege parser.

Assumes a complete inventory and independent live controls for this fixed subset.
Each edge grants only the indicated option. Two edges may represent both options.
Labels denote capabilities, not SQL identifiers. No DB or credential access.
"""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Catalog:
    stamp: tuple  # commit, VM baseline, topology, policy, runtime version, image set digest
    grants: tuple  # principal, action, object or object.column
    links: tuple  # member, path (inherit/set), role
    owners: tuple  # fixed function signature, owner, search path class
    connections: tuple  # process, native login, pool, current authorization version
    controls: tuple  # login, observed allowed capability
    defaults: tuple  # future grants on this projection, expected empty
    stale: tuple  # surviving old rights/connections, expected empty


_VERIFY = ("nonce", "prepare", "ticket_consume", "register", "activate_range(uuid)",
           "result", "expiry_cleanup")
_REQUIRED = {
    "sm": {("execute", "lifecycle")},
    "api": {("execute", "admit"), ("execute", "issue"), ("select", "events")},
    "worker": {("execute", "handoff")},
    "validator": {("execute", name) for name in _VERIFY},
    "owner": {("execute", "activation_event_pair"), ("select", "users.access_version"),
              ("update", "sessions.status"), ("update", "sessions.started_at"),
              ("update", "sandbox_sessions.state"), ("update", "generation.state")},
}
_CONTROLS = {("sm", "lifecycle"), ("api", "admit"), ("api", "issue"),
             ("worker", "handoff"), ("validator", "activate_range(uuid)")}
_LOGINS = {"sm", "api", "worker", "validator"}
_GROUPS = {"group_a", "group_b"}


def _rows(rows, width):
    return (all(type(row) is tuple and len(row) == width
                and all(type(v) is str and v for v in row) for row in rows)
            and len(set(rows)) == len(rows))


def _closure(edges, starts):
    reachable = set(starts)
    pending = list(starts)
    while pending:
        extra = edges[pending.pop()] - reachable
        reachable.update(extra)
        pending.extend(extra)
    return reachable


def _valid_stamp(stamp):
    return (type(stamp) is tuple and len(stamp) == 6
            and all(type(value) is str and value for value in stamp))


def matches_catalog(approved, snapshot):
    """Require the same independent run stamp used for topology observations."""
    if (type(snapshot) is not Catalog or snapshot.defaults or snapshot.stale
            or any(type(getattr(snapshot, f.name)) is not tuple for f in fields(Catalog))
            or not _valid_stamp(approved) or not _valid_stamp(snapshot.stamp)
            or snapshot.stamp != approved):
        return False
    for rows, width in ((snapshot.grants, 3), (snapshot.links, 3), (snapshot.owners, 3),
                        (snapshot.connections, 4), (snapshot.controls, 2)):
        if not _rows(rows, width):
            return False
    if set(snapshot.controls) != _CONTROLS:
        return False
    if set(snapshot.owners) != {("activate_range(uuid)", "owner", "trusted_only")}:
        return False
    pools = set()
    if len(snapshot.connections) != len(_LOGINS):
        return False
    if {row[0] for row in snapshot.connections} != _LOGINS:
        return False
    for process, login, pool, version in snapshot.connections:
        if login != process or pool in pools or version != "current":
            return False
        pools.add(pool)

    rights = {name: set() for name in _REQUIRED.keys() | _GROUPS}
    for principal, action, target in snapshot.grants:
        # Reject PUBLIC, default and unlisted grants, including whole-table writes.
        if principal not in rights:
            return False
        rights[principal].add((action, target))
    links = {name: set() for name in rights}
    paths = {kind: {name: set() for name in rights} for kind in ("inherit", "set")}
    for member, path, role in snapshot.links:
        if (path not in paths or member not in links or role not in _GROUPS
                or member in ("owner", "validator") or member == role):
            return False
        links[member].add(role)
        paths[path][member].add(role)
    if "group_a" in links["group_b"] and "group_b" in links["group_a"]:
        return False
    seen = set()
    for actor, expected in _REQUIRED.items():
        # Conservative exposure screen. Mixed paths cannot prove positive controls.
        exposed = _closure(links, {actor})
        if any(not rights[r] <= expected for r in exposed):
            return False
        # SET follows only SET from the original login. Each such role (including
        # the login itself) can use its own rights and continuous INHERIT paths.
        selectable = _closure(paths["set"], {actor})
        usable = _closure(paths["inherit"], selectable)
        if set().union(*(rights[r] for r in usable)) != expected:
            return False
        seen.update(exposed)
    return all(not rights[r] and not links[r] for r in _GROUPS - seen)
