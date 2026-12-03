"""Parse CSV / JSON / XML files into raw ticket records.

Parsers only turn a file into a list of plain dicts. Validating each record is
the service's job, so one bad row never stops the rest of the file from importing.
A file that can't be read at all raises :class:`ImportFileError` (HTTP 400).
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

import defusedxml.ElementTree as SafeET
from defusedxml import DefusedXmlException

MAX_IMPORT_BYTES = 5 * 1024 * 1024

METADATA_FIELDS = ("source", "browser", "device_type")
TICKET_FIELDS = {
    "customer_id", "customer_email", "customer_name", "subject", "description",
    "category", "priority", "status", "assigned_to", "tags", "metadata",
}


class ImportFileError(ValueError):
    """The file as a whole is unreadable (bad encoding, syntax, structure...)."""


@dataclass
class RawRecord:
    data: dict[str, Any]
    line: int | None = None  # CSV source line (header is line 1)
    errors: list[dict[str, str]] = field(default_factory=list)  # structural problems


def detect_format(filename: str | None, content_type: str | None, content: bytes) -> str:
    name = (filename or "").lower()
    for ext in ("csv", "json", "xml"):
        if name.endswith(f".{ext}"):
            return ext
    ctype = (content_type or "").lower()
    if "json" in ctype:
        return "json"
    if "xml" in ctype:
        return "xml"
    if "csv" in ctype:
        return "csv"
    head = content.lstrip()[:1]
    if head in (b"{", b"["):
        return "json"
    if head == b"<":
        return "xml"
    return "csv"


def _decode(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFileError(f"File is not valid UTF-8 text (byte {exc.start}).") from exc


def _clean(value: Any) -> Any:
    """Treat empty strings as missing so optional fields fall back to defaults."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _drop_empty(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}


# ---------------------------------------------------------------- CSV
def parse_csv(content: bytes) -> list[RawRecord]:
    text = _decode(content)
    if not text.strip():
        raise ImportFileError("CSV file is empty.")
    # Standard RFC 4180 CSV: comma-separated, double-quoted fields; tags use ';' inside a field.
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    try:
        header = [h.strip().lower() for h in (reader.fieldnames or [])]
    except csv.Error as exc:
        raise ImportFileError(f"Malformed CSV header: {exc}") from exc
    known = TICKET_FIELDS | {f"metadata_{f}" for f in METADATA_FIELDS}
    if not header or not (set(header) & known):
        raise ImportFileError(
            "CSV header does not contain any ticket columns "
            "(expected e.g. customer_email, subject, description)."
        )
    reader.fieldnames = header

    records: list[RawRecord] = []
    try:
        for row in reader:
            line = reader.line_num
            rec = RawRecord(data={}, line=line)
            extra = row.pop(None, None)  # more values than header columns
            if extra:
                rec.errors.append({"field": "row", "message": f"{len(extra)} more value(s) than header columns"})
            metadata: dict[str, Any] = {}
            for key, value in row.items():
                value = _clean(value)
                if key.startswith("metadata_"):
                    if value is not None:
                        metadata[key.removeprefix("metadata_")] = value
                elif key == "tags":
                    rec.data["tags"] = [t for t in (value or "").split(";") if t.strip()]
                else:
                    rec.data[key] = value
            if metadata:
                rec.data["metadata"] = metadata
            rec.data = _drop_empty(rec.data)
            if not rec.data and not rec.errors:
                continue  # skip blank lines
            records.append(rec)
    except csv.Error as exc:
        raise ImportFileError(f"Malformed CSV at line {reader.line_num}: {exc}") from exc
    if not records:
        raise ImportFileError("CSV file has a header but no data rows.")
    return records


# ---------------------------------------------------------------- JSON
def parse_json(content: bytes) -> list[RawRecord]:
    text = _decode(content)
    if not text.strip():
        raise ImportFileError("JSON file is empty.")
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportFileError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}.") from exc

    if isinstance(doc, dict) and "tickets" in doc:
        doc = doc["tickets"]
    elif isinstance(doc, dict):
        doc = [doc]  # a single ticket object
    if not isinstance(doc, list):
        raise ImportFileError('JSON must be an array of tickets or an object like {"tickets": [...]}.')
    if not doc:
        raise ImportFileError("JSON file contains no tickets.")

    records = []
    for item in doc:
        if isinstance(item, dict):
            records.append(RawRecord(data=item))
        else:
            records.append(RawRecord(data={}, errors=[
                {"field": "record", "message": f"expected an object, got {type(item).__name__}"}
            ]))
    return records


# ---------------------------------------------------------------- XML
def _xml_ticket_to_dict(elem) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for child in elem:
        tag = child.tag.strip().lower()
        if tag == "tags":
            data["tags"] = [(t.text or "").strip() for t in child if (t.text or "").strip()]
            if not len(child) and (child.text or "").strip():  # <tags>a;b</tags>
                data["tags"] = [t for t in child.text.split(";") if t.strip()]
        elif tag == "metadata":
            meta = {m.tag.strip().lower(): _clean(m.text) for m in child}
            data["metadata"] = _drop_empty(meta)
        else:
            data[tag] = _clean(child.text)
    return _drop_empty(data)


def parse_xml(content: bytes) -> list[RawRecord]:
    if not content.strip():
        raise ImportFileError("XML file is empty.")
    try:
        root = SafeET.fromstring(content)
    except DefusedXmlException as exc:
        raise ImportFileError(f"Unsafe XML rejected ({type(exc).__name__}): entities and DTDs are not allowed.") from exc
    except SafeET.ParseError as exc:
        line, col = exc.position
        raise ImportFileError(f"Invalid XML at line {line}, column {col}.") from exc

    if root.tag.lower() == "ticket":
        items = [root]
    else:
        items = [e for e in root if e.tag.lower() == "ticket"]
    if not items:
        raise ImportFileError("XML must contain <ticket> elements (e.g. <tickets><ticket>...</ticket></tickets>).")
    return [RawRecord(data=_xml_ticket_to_dict(e)) for e in items]


PARSERS = {"csv": parse_csv, "json": parse_json, "xml": parse_xml}


def parse_file(content: bytes, filename: str | None, content_type: str | None) -> tuple[str, list[RawRecord]]:
    if len(content) > MAX_IMPORT_BYTES:
        raise ImportFileError(f"File is larger than {MAX_IMPORT_BYTES // (1024 * 1024)} MB.")
    fmt = detect_format(filename, content_type, content)
    return fmt, PARSERS[fmt](content)
