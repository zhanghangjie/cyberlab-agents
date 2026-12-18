"""§3.10.1 synthetic disconnects. All labels are internal test identifiers."""

from runtime_event_outcome import matches_outcome


def _labels(row, size):
    return (type(row) is tuple and len(row) == size
            and all(type(value) is str and value.strip() for value in row))


def _observed(binding, observed, expected):
    """Each complete trace row carries its own original six-part binding."""
    if not _labels(binding, 6) or type(observed) is not tuple or len(observed) != len(expected):
        return False
    for row, step in zip(observed, expected):
        if (type(row) is not tuple or len(row) != 2 or not _labels(row[0], 6)
                or row[0] != binding or not _labels(row[1], len(step)) or row[1] != step):
            return False
    return True


def matches_http_discard(binding, target, observed):
    """The original response was buffered, then discarded before sending commit."""
    if not _labels(target, 3):
        return False
    request, connection, response = target
    return _observed(binding, observed, (
        ("buffered", request, connection, response),
        ("disconnected", request, connection),
        ("discarded", request, connection, response),
    ))


def matches_ws_unknown(binding, target, observed, retained, durable, events, transaction_trace):
    """A consumed terminal ticket stays spent even if activation durability is unknown."""
    if not _labels(target, 7):
        return False
    request, connection, ticket, nonce, nonce_tx, ticket_tx, activation_tx = target
    if len({nonce_tx, ticket_tx, activation_tx}) != 3:
        return False
    if not matches_outcome("activation", "unknown", retained, durable, events, transaction_trace):
        return False
    return _observed(binding, observed, (
        ("nonce_committed", request, nonce, nonce_tx),
        ("ticket_consumed", request, ticket, ticket_tx),
        ("attached", request, connection, ticket),
        ("commit_unknown", request, connection, activation_tx),
        ("closed", request, connection),
        ("reentry_denied", ticket, ticket_tx),
    ))
