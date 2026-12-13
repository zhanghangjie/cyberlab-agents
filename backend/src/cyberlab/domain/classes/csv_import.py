"""Parse the full CSV before any membership or account changes (phase2 §5.14)."""

import asyncio
import re
import secrets
from dataclasses import dataclass

from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.domain.auth.password import hash_password_async

_HEADER = ["student_no", "display_name", "username", "email"]


class InvalidCSV(ValueError):
    """Reject the whole file without echoing its contents."""


@dataclass(repr=False)
class ImportRow:
    row_no: int
    student_no: str
    display_name: str
    username: str | None
    explicit_username: bool
    email: str | None
    code: str | None = None
    message: str | None = None
    status: str = "failed"
    initial_password: str | None = None


# Possessive runs prevent backtracking over long fields. Quotes inside quotes must double.
_FIELD = re.compile(r'(?:"((?:[^"]++|"")*+)"|([^",\r\n]*+))(,|\r\n?|\n|\Z)')


def _records(text: str):
    start = 0
    fields = []
    while start < len(text):
        match = _FIELD.match(text, start)
        if not match:
            raise InvalidCSV
        quoted, plain, separator = match.groups()
        fields.append(plain if quoted is None else quoted.replace('""', '"'))
        start = match.end()
        if separator != ",":
            yield fields
            fields = []
    if fields:  # Final comma without a record terminator.
        yield [*fields, ""]


def parse_csv(data: bytes, max_rows: int) -> list[ImportRow]:
    rows: list[ImportRow] = []
    seen: set[str] = set()
    header = False
    try:
        stream = _records(data.decode("utf-8-sig"))
        for number, fields in enumerate(stream, 1):
            if not header and fields and not (len(fields) == 1 and not fields[0].strip()):
                if fields != _HEADER:
                    raise InvalidCSV
                header = True
                continue
            if len(rows) >= max_rows:
                raise InvalidCSV
            student, name, login, email = (fields[:4] + [""] * 4)[:4]
            username = login or student or None
            row = ImportRow(number, student, name, username, bool(login), email or None)
            if student in seen:
                row.code = "DUPLICATE_STUDENT_NO"
            elif (len(fields) != 4 or any("\0" in field for field in fields)
                  or not 1 <= len(student) <= 32 or not 1 <= len(name) <= 64
                  or len(email) > 128 or not re.fullmatch("[0-9]{1,15}", username or "")):
                row.code = "VALIDATION_ERROR"
                if "E+" in login:
                    row.message = "疑似 Excel 科学计数法，请将该列设为文本后重新导出"
            if student:
                seen.add(student)
            rows.append(row)
    except UnicodeDecodeError:
        raise InvalidCSV from None
    if not header:
        raise InvalidCSV
    return rows


async def import_students(
    repo: ClassesRepository, class_id: str, rows: list[ImportRow], minimum_password_length: int,
) -> list[str]:
    valid = [row for row in rows if row.code is None]
    accounts = await repo.import_accounts([r.student_no for r in valid], [r.username for r in valid])
    numbers = {user.student_no: user for user in accounts}
    logins = {user.username: user for user in accounts}
    new = []
    targets = {}
    for row in valid:
        by_number, by_login = numbers.get(row.student_no), logins.get(row.username)
        account = by_number or by_login
        if account is None:
            new.append(row)
        elif (account.role != "student" or account.student_no not in (None, "", row.student_no)
              or (by_login and by_login is not account)
              or (row.explicit_username and row.username != account.username)):
            row.code = "USER_EXISTS"
        elif account.status != "active":
            row.code = "USER_DISABLED"
        elif account.user_id in targets:
            row.status, row.code = "skipped", "ALREADY_MEMBER"
        else:
            targets[account.user_id] = row

    new.sort(key=lambda row: row.username)  # Stable for repeated usernames.
    length = max(24, minimum_password_length)
    passwords = [secrets.token_urlsafe(96)[:length] for _ in new]
    hashes = await asyncio.gather(*(hash_password_async(value) for value in passwords))
    ids = await repo.insert_students(new, hashes) if new else []
    for row, password, student_id in zip(new, passwords, ids, strict=True):
        if student_id is None:
            row.code = "USER_EXISTS"
        else:
            row.initial_password = password
            targets[student_id] = row
    if not targets:
        return []
    ordered = sorted(targets, key=lambda key: targets[key].row_no)
    changed, _ = await repo.add_members(class_id, ordered)
    for student_id, row in targets.items():
        if student_id in changed:
            row.status = "created" if row.initial_password else "added"
        else:
            row.status, row.code = "skipped", "ALREADY_MEMBER"
    return changed
