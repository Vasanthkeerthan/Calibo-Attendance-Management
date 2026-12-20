"""Bounded import reader. Reject ambiguous identifier columns before authorization."""
import csv
import io
from datetime import datetime
from zipfile import ZipFile

from fastapi import HTTPException, UploadFile
from openpyxl import load_workbook


def _records(rows):
    headers = [str(value or "").strip().lower() for value in next(rows)]
    if not headers or len(headers) > 32 or not all(headers) or len(headers) != len(set(headers)):
        raise ValueError("Invalid columns")
    result = []
    for index, values in enumerate(rows):
        if index >= 10000 or len(values) != len(headers):
            raise ValueError("Invalid dimensions")
        if any(values):
            result.append({key: value.date().isoformat() if isinstance(value, datetime)
                           else str(value or "").strip() for key, value in zip(headers, values)})
    if not result:
        raise ValueError("Empty upload")
    return result


async def read_sheet(file: UploadFile) -> list[dict[str, str]]:
    limit = 5 * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "File too large")
    name = (file.filename or "").lower()
    if not name.endswith((".csv", ".xlsx")):
        raise HTTPException(400, "Upload a CSV or XLSX file")
    try:
        if name.endswith(".csv"):
            return _records(csv.reader(io.StringIO(content.decode("utf-8-sig")), strict=True))
        with ZipFile(io.BytesIO(content)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 25 * 1024 * 1024:
                raise ValueError("Expanded workbook too large")
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
        try:
            return _records(workbook.active.iter_rows(values_only=True))
        finally:
            workbook.close()
    except Exception:
        # Parser errors can contain private cell values or internal archive paths.
        raise HTTPException(422, "Check the file format, unique column headers and row sizes") from None
