import csv
from datetime import datetime
from typing import IO

from dateutil import parser as dateparser

from .models import FeedItem, HistoryEvent, SurveyExport, SurveyResponse

# Salesforce report exports are UTF-8 with BOM when "Unicode (UTF-8)" is picked in
# the export dialog; otherwise they come out as CP1252 (Windows Western European),
# which is the default for the "ISO-8859-1" option and for older browsers.
CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


def decode_csv_bytes(data: bytes) -> str:
    """Decode raw CSV bytes, tolerating common Salesforce export encodings."""
    for encoding in CSV_ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


class CSVValidationError(ValueError):
    def __init__(self, report: str, missing: list[str], present: list[str]):
        self.report = report
        self.missing = missing
        self.present = present
        super().__init__(
            f"{report} report is missing required columns: {missing}. "
            f"Columns present: {present}"
        )


SURVEY_REQUIRED = [
    "Case: Case Number",
    "Case: Title",
    "Case: Description",
    "Question Name",
    "Response",
    "SurveyMonkey Response: Created Date",
]
FEED_REQUIRED = [
    "Feed Item Type",
    "Body",
    "Created By: Full Name",
    "Created By: Role: Name",
    "Created Date",
]
HISTORY_REQUIRED = [
    "Edited By",
    "Field / Event",
    "Old Value",
    "New Value",
    "Edit Date",
]


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    try:
        return dateparser.parse(stripped)
    except (ValueError, OverflowError, TypeError):
        return None


def _parse_numeric(value: str | None) -> int | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    # tolerate "10", "10.0", "10 / 10"
    head = stripped.split("/")[0].split()[0].strip()
    try:
        n = int(float(head))
    except ValueError:
        return None
    if 0 <= n <= 10:
        return n
    return None


def _validate_headers(report: str, headers: list[str], required: list[str]) -> None:
    missing = [c for c in required if c not in headers]
    if missing:
        raise CSVValidationError(report, missing, headers)


def load_survey_export(stream: IO[str]) -> SurveyExport:
    """Parse the SurveyMonkey Responses with Case CSV.

    Salesforce reports populate Case: Title and Case: Description on the first
    row only (grouped layout); we capture the first non-empty values we see.
    """
    reader = csv.DictReader(stream)
    _validate_headers("SurveyMonkey Responses", list(reader.fieldnames or []), SURVEY_REQUIRED)
    responses: list[SurveyResponse] = []
    case_title: str | None = None
    case_description: str | None = None
    for row in reader:
        if case_title is None:
            t = (row.get("Case: Title") or "").strip()
            if t:
                case_title = t
        if case_description is None:
            d = (row.get("Case: Description") or "").strip()
            if d:
                case_description = d
        response_text = (row.get("Response") or "").strip()
        if not response_text:
            continue
        responses.append(
            SurveyResponse(
                case_number=(row.get("Case: Case Number") or row.get("Case") or "").strip(),
                question=(row.get("Question Name") or "").strip(),
                response=response_text,
                numeric_response=_parse_numeric(response_text),
                created_at=_parse_date(row.get("SurveyMonkey Response: Created Date")),
            )
        )
    return SurveyExport(
        case_title=case_title,
        case_description=case_description,
        responses=responses,
    )


def load_feed_items(stream: IO[str]) -> list[FeedItem]:
    reader = csv.DictReader(stream)
    headers = list(reader.fieldnames or [])
    _validate_headers("Cases with Case Feed Items", headers, FEED_REQUIRED)
    rows: list[FeedItem] = []
    for row in reader:
        body = (row.get("Body") or "").strip()
        if not body:
            continue
        rows.append(
            FeedItem(
                case_number=(row.get("Case: Case Number") or row.get("Case") or "").strip() or None,
                item_type=(row.get("Feed Item Type") or "").strip(),
                body=body,
                author_name=(row.get("Created By: Full Name") or "").strip(),
                author_role=(row.get("Created By: Role: Name") or "").strip() or None,
                created_at=_parse_date(row.get("Created Date")),
            )
        )
    return rows


def load_history_events(stream: IO[str]) -> list[HistoryEvent]:
    reader = csv.DictReader(stream)
    _validate_headers("Case History", list(reader.fieldnames or []), HISTORY_REQUIRED)
    rows: list[HistoryEvent] = []
    for row in reader:
        field = (row.get("Field / Event") or "").strip()
        if not field:
            continue
        rows.append(
            HistoryEvent(
                case_number=(row.get("Case: Case Number") or row.get("Case") or "").strip() or None,
                edited_by=(row.get("Edited By") or "").strip(),
                field=field,
                old_value=(row.get("Old Value") or "").strip() or None,
                new_value=(row.get("New Value") or "").strip() or None,
                edited_at=_parse_date(row.get("Edit Date")),
            )
        )
    return rows
