"""Synthetic isolation of old HTTP cleanup from an independently admitted successor."""

from dataclasses import dataclass, fields

from runtime_activation_evidence import Access, matches_activation
from runtime_retention_evidence import matches_retention


@dataclass(frozen=True)
class GenerationView:
    at: int
    binding: tuple
    credential: str
    history: tuple
    remaining: tuple
    refusal: tuple
    writes: tuple = ()
    sends: tuple = ()


def _labels(row):
    return type(row) is tuple and all(type(v) is str and v.strip() for v in row)


def matches_generation_retention(binding, pending, target, deadline, lookup, closed, expected,
                                 messages, snapshots, successor, credentials, views):
    """§5.7.2: admission and prior release are preconditions, never inferred from deletion.

    Each old cleanup step has a paired observation of the current active generation.
    Credentials are distinct synthetic labels. No ticket, signature or payload is read.
    """
    if not matches_retention(binding, pending, target, deadline, lookup, closed, expected, messages, snapshots):
        return False
    if (type(successor) is not Access or not matches_activation(successor.issued, (successor,))
            or successor.channel != "range" or successor.outcome != "first"
            or not _labels(credentials) or len(credentials) != 2 or credentials[0] == credentials[1]
            or type(views) is not tuple or len(views) != len(snapshots)):
        return False
    current = successor.issued
    if (current[3] != binding[3] or any(current[i] == binding[i] for i in range(3))
            or successor.request == pending.request or successor.reference == pending.reference
            or successor.nonce in {row[1] for row in messages}
            or {successor.transaction, successor.nonce_commit}
            & {pending.transaction, pending.nonce_commit, lookup.nonce_commit}
            or successor.prepared_at < lookup.checked_at):
        return False
    history = tuple(row for row in successor.writes if row[1] not in ("consume", "result"))
    remaining = (("proof", successor.reference), ("preparation", successor.request))
    refusal = ("denied", pending.request, credentials[0], *binding)
    for old, view in zip(snapshots, views):
        if (type(view) is not GenerationView
                or any(type(getattr(view, f.name)) is not f.type for f in fields(view))
                or view.at != old.at or not successor.result_time <= view.at < successor.proof_exp
                or not _labels(view.binding) or view.binding != current or view.credential != credentials[1]
                or not _labels(view.refusal) or view.refusal != refusal or view.writes or view.sends
                or not all(_labels(row) for row in view.history + view.remaining)
                or view.history != history or view.remaining != remaining):
            return False
    return True
