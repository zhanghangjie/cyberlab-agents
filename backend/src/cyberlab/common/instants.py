"""ISO grammar and historical UTC conversion for persisted timestamps."""
import re
from datetime import datetime, timedelta, timezone

# fromisoformat normalizes invalid UTC offsets such as +01:70. Validate
# the offset before conversion, keeping both basic and extended ISO forms.
INSTANT = re.compile(
    r"[0-9]{4}-?(?:[0-9]{2}-?[0-9]{2}|W[0-9]{2}(?:-?[1-7])?)"
    r"[Tt ](?P<clock>[0-9]{2}(?::?[0-9]{2}(?::?[0-9]{2})?)?)(?:[.,](?P<fraction>[0-9]+))?"
    r"(?:Z|[+-](?:[01][0-9]|2[0-3])(?::?[0-5][0-9])?)"
)


def stored_instant(raw: str) -> datetime:
    if not isinstance(raw, str) or not INSTANT.fullmatch(raw):
        raise ValueError
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError
    return value.astimezone(timezone.utc)


def input_instant(raw: str) -> datetime:
    """An ISO fraction applies to the least significant supplied unit."""
    match = INSTANT.fullmatch(raw) if isinstance(raw, str) else None
    if not match:
        raise ValueError
    fraction = match["fraction"]
    clock_digits = len(match["clock"].replace(":", ""))
    if not fraction or clock_digits == 6:
        return stored_instant(raw)

    # fromisoformat reads even a fractional hour or minute as fractional seconds.
    whole = raw[:match.end("clock")] + raw[match.end("fraction"):]
    local = datetime.fromisoformat(whole)
    if local.tzinfo is None:
        raise ValueError
    unit_us = 3_600_000_000 if clock_digits == 2 else 60_000_000
    micros = 0
    # Multiply decimal digits from right to left, keeping only the integer carry.
    for digit in reversed(fraction):
        micros = (int(digit) * unit_us + micros) // 10
    return (local + timedelta(microseconds=micros)).astimezone(timezone.utc)
