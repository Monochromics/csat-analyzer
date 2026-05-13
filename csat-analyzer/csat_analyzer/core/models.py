from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel


class NPSBucket(str, Enum):
    DETRACTOR = "detractor"
    PASSIVE = "passive"
    PROMOTER = "promoter"


class SurveyResponse(BaseModel):
    case_number: str
    question: str
    response: str
    numeric_response: int | None = None
    created_at: datetime | None = None


class SurveyExport(BaseModel):
    """A parsed survey CSV: per-row responses plus the case-level title/description
    that Salesforce includes once at the top of the export."""

    case_title: str | None = None
    case_description: str | None = None
    responses: list[SurveyResponse]


class FeedItem(BaseModel):
    case_number: str | None
    item_type: str
    body: str
    author_name: str
    author_role: str | None
    created_at: datetime | None = None


class HistoryEvent(BaseModel):
    case_number: str | None
    edited_by: str
    field: str
    old_value: str | None
    new_value: str | None
    edited_at: datetime | None = None


class TimelineEvent(BaseModel):
    timestamp: datetime
    kind: Literal["comment", "history"]
    actor: str
    actor_role: str | None
    summary: str
    body: str | None = None


class WaitingPeriod(BaseModel):
    state: str
    started_at: datetime
    ended_at: datetime | None
    duration_hours: float | None


class CaseDossier(BaseModel):
    case_number: str | None
    case_title: str | None = None
    case_description: str | None = None
    nps_score: int | None
    nps_bucket: NPSBucket | None
    survey_responses: list[SurveyResponse]
    timeline: list[TimelineEvent]
    waiting_periods: list[WaitingPeriod]
    first_contact_at: datetime | None
    last_contact_at: datetime | None


class CaseAnalysis(BaseModel):
    root_cause_theme: str
    sentiment_drivers: list[str]
    response_time_observations: str
    service_alignment: str
    recommendations: list[str]
    manager_attention_items: list[str]
