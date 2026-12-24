"""Turn an uploaded file into a header and rows of text. Uploaded files are not trusted."""

import csv
import io
import zipfile
from collections.abc import Iterable
from datetime import date, datetime

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from gradeorsell.core.errors import AppError

MAX_BYTES = 10_000_000
MAX_UNPACKED_BYTES = 200_000_000
MAX_ROWS = 10_000
MAX_COLUMNS = 100
MAX_CELL = 5_000


class UnreadableFileError(AppError):
    status = 422
    code = "unreadable_file"
    message = "This file could not be read as a spreadsheet."


class FileTooLargeError(AppError):
    status = 422
    code = "file_too_large"
    message = "The file is larger than 10 MB, 10,000 rows or 100 columns."


Lines = dict[int, list[str]]
"""The lines that are not empty, by the number that a spreadsheet program shows for them."""


def read_lines(content: bytes) -> Lines:
    """The type is decided by the content, because a file name proves nothing."""
    if len(content) > MAX_BYTES:
        raise FileTooLargeError
    lines = _read_xlsx(content) if content.startswith(b"PK") else _read_csv(content)
    if len(lines) < 2:
        raise UnreadableFileError("The file needs a header line and at least one row.")
    if max(len(line) for line in lines.values()) > MAX_COLUMNS:
        raise FileTooLargeError
    return lines


def _collect(source: Iterable[Iterable[str]]) -> Lines:
    lines: Lines = {}
    for number, cells in enumerate(source, start=1):
        line = [cell.strip()[:MAX_CELL] for cell in cells]
        while line and not line[-1]:
            line.pop()
        if line:
            lines[number] = line
        if len(lines) > MAX_ROWS + 1:
            raise FileTooLargeError
    return lines


def _read_csv(content: bytes) -> Lines:
    if b"\0" in content[:4096] and not content.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise UnreadableFileError
    text = _decode(content)
    first_line = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=first_line.count)
    try:
        return _collect(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as error:
        raise UnreadableFileError from error


def _decode(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ["utf-16"]
    else:
        # The second is what Excel on a Hebrew Windows writes. It covers English too.
        encodings = ["utf-8-sig", "cp1255"]
    for encoding in encodings:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnreadableFileError


def _read_xlsx(content: bytes) -> Lines:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            # A small file can unpack to one that fills the memory.
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise FileTooLargeError
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            sheet = workbook.worksheets[0]
            rows = sheet.iter_rows(values_only=True, max_col=MAX_COLUMNS + 1)
            return _collect((_text(cell) for cell in row) for row in rows)
        finally:
            workbook.close()
    except (
        zipfile.BadZipFile,
        InvalidFileException,
        KeyError,
        IndexError,
        ValueError,
        SyntaxError,  # what the XML parser raises for malformed XML
    ) as error:
        raise UnreadableFileError from error


def _text(cell: object) -> str:
    match cell:
        case None:
            return ""
        case datetime():
            return cell.date().isoformat()
        case date():
            return cell.isoformat()
        case float() if cell.is_integer():
            return str(int(cell))
        case _:
            return str(cell)
