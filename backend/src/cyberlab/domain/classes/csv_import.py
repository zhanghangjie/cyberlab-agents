"""Parse the full CSV before any membership or account changes (phase2 §5.14)."""

import re
from dataclasses import dataclass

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
