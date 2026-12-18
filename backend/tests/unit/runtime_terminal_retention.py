"""§3.10.1 synthetic terminal cleanup with one signed attach and no HTTP preparation."""

from dataclasses import dataclass, fields

from runtime_activation_evidence import matches_activation


@dataclass(frozen=True)
class TerminalPlan:
    request: str
    connection: str
    ticket_ref: str
    ticket_tx: str
    issued_at: int
    consumed_at: int
    connection_end: int
    nonce: str
    signed_at: int


@dataclass(frozen=True)
class TerminalView:
    at: int
    binding: tuple
    consumption: tuple
    history: tuple
    action: tuple
    remaining: tuple
    usable: bool


def _same(row, expected):
    return (type(row) is tuple and len(row) == len(expected)
            and all(type(a) is type(b) and a == b for a, b in zip(row, expected)))


def matches_terminal_retention(binding, access, plan, views):
    """Before cleanup, after proof deletion, then after restart and denied ticket reuse."""
    if (not matches_activation(binding, (access,)) or access.channel != "terminal"
            or access.outcome != "first" or type(plan) is not TerminalPlan
            or any(type(getattr(plan, f.name)) is not f.type for f in fields(plan))
            or not plan.connection.strip() or type(views) is not tuple or len(views) != 3):
        return False
    expiry = plan.issued_at + 60
    if (plan.request != access.request or plan.ticket_ref != access.ticket
            or plan.ticket_tx != access.ticket_commit or plan.nonce != access.nonce
            or plan.signed_at != access.signed_at or expiry != access.credential_exp
            or not 0 <= plan.issued_at <= access.verified_at <= plan.consumed_at <= access.lock_time
            or access.proof_exp != min(expiry, plan.connection_end)):
        return False
    cutoff = max(access.proof_exp, plan.signed_at + 30)
    spent = (plan.ticket_ref, plan.ticket_tx, plan.consumed_at)
    proof = ("terminal", access.reference, plan.ticket_ref, plan.connection)
    history = tuple(row for row in access.writes if row[1] not in ("consume", "result"))
    stages = (((), proof), (("delete_proof", access.reference), ()),
              (("restart_reentry_denied", plan.ticket_ref, plan.ticket_tx), ()))
    previous = access.proof_exp
    for view, (action, remaining) in zip(views, stages):
        if (type(view) is not TerminalView or view.usable is not False
                or type(view.at) is not int or view.at < previous or (action and view.at <= cutoff)
                or not _same(view.binding, binding) or not _same(view.consumption, spent)
                or not _same(view.action, action) or not _same(view.remaining, remaining)
                or type(view.history) is not tuple or len(view.history) != len(history)
                or not all(_same(a, b) for a, b in zip(view.history, history))):
            return False
        previous = view.at
    return True
