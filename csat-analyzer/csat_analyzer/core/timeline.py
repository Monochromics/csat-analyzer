from datetime import datetime, timezone

from .models import FeedItem, HistoryEvent, TimelineEvent, WaitingPeriod

STATUS_FIELDS = {"status", "case status"}


def _normalize(dt: datetime) -> datetime:
    """Ensure all timestamps are tz-aware so they can be sorted together."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def build_timeline(feed: list[FeedItem], history: list[HistoryEvent]) -> list[TimelineEvent]:
    events: list[TimelineEvent] = []
    for f in feed:
        if not f.created_at:
            continue
        events.append(
            TimelineEvent(
                timestamp=_normalize(f.created_at),
                kind="comment",
                actor=f.author_name or "Unknown",
                actor_role=f.author_role,
                summary=f"{f.item_type or 'Comment'} by {f.author_name or 'Unknown'}",
                body=f.body,
            )
        )
    for h in history:
        if not h.edited_at:
            continue
        events.append(
            TimelineEvent(
                timestamp=_normalize(h.edited_at),
                kind="history",
                actor=h.edited_by or "System",
                actor_role=None,
                summary=f"{h.field}: {h.old_value or '∅'} → {h.new_value or '∅'}",
                body=None,
            )
        )
    events.sort(key=lambda e: e.timestamp)
    return events


def extract_waiting_periods(history: list[HistoryEvent]) -> list[WaitingPeriod]:
    """Compute the duration the case spent in each status by walking status changes."""
    status_changes = [
        h for h in history
        if h.field.lower() in STATUS_FIELDS and h.edited_at and h.new_value
    ]
    status_changes.sort(key=lambda h: _normalize(h.edited_at))

    periods: list[WaitingPeriod] = []
    for i, change in enumerate(status_changes):
        started = _normalize(change.edited_at)
        ended = (
            _normalize(status_changes[i + 1].edited_at)
            if i + 1 < len(status_changes)
            else None
        )
        duration_hours = (
            (ended - started).total_seconds() / 3600 if ended is not None else None
        )
        periods.append(
            WaitingPeriod(
                state=change.new_value or "Unknown",
                started_at=started,
                ended_at=ended,
                duration_hours=duration_hours,
            )
        )
    return periods
