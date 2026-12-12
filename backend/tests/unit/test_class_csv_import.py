import pytest

from cyberlab.domain.classes.csv_import import InvalidCSV, parse_csv

HEADER = b"student_no,display_name,username,email\n"


def test_csv_utf8_bom():
    assert parse_csv(b"\xef\xbb\xbf" + HEADER, 1) == []


def test_csv_preserves_leading_zero():
    row, other = parse_csv(HEADER + b'0231001,"A\nB",,\n002,C,010,c@example.com', 2)
    assert row.student_no == row.username == "0231001" and not row.explicit_username
    assert row.code is row.email is None and row.display_name == "A\nB"
    assert other.row_no == 3 and other.explicit_username and other.username == "010"


def test_csv_boundary_blank_rows_fail():
    rows = parse_csv(b"\n" + HEADER + b"\n", 2)
    assert [(r.row_no, r.code) for r in rows] == [(1, "VALIDATION_ERROR"), (3, "VALIDATION_ERROR")]


def test_csv_rejects_scientific_notation():
    row, dup = parse_csv(HEADER + b"01,A,1E+2,\n01,B,,", 2)
    assert row.code == "VALIDATION_ERROR" and dup.code == "DUPLICATE_STUDENT_NO"
    assert row.message == "疑似 Excel 科学计数法，请将该列设为文本后重新导出"


@pytest.mark.parametrize("data", [b"", b"name", HEADER + b"\xff", HEADER + b'"x', HEADER + b"\n\n"])
def test_bad_file(data):
    with pytest.raises(InvalidCSV):
        parse_csv(data, 1)


@pytest.mark.parametrize("record", ["1,A", "1,AB\0,,", "1,A, 1,", "1,A,１,", "1," + "名" * 65 + ",,"])
def test_invalid_row(record):
    assert parse_csv(HEADER + record.encode(), 1)[0].code == "VALIDATION_ERROR"


def test_strict_quotes_and_oversized_field():
    with pytest.raises(InvalidCSV):
        parse_csv(HEADER + b'1,A"B,,', 1)
    bad, good = parse_csv(HEADER + b"1," + b"x" * 140000 + b',,\r\n2,"A""B",,', 2)
    assert bad.code == "VALIDATION_ERROR" and good.code is None and good.display_name == 'A"B'
