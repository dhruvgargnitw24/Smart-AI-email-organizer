from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.event import Event
from backend.app.models.history import TaskEventHistory
from backend.app.schemas.task_event import EventUpdateRequest


def event_snapshot(ev: Event) -> Dict[str, Any]:
    """Serialize event fields into a JSON-safe snapshot for TaskEventHistory."""
    return {
        "title": ev.title,
        "start_time": ev.start_time.isoformat() if ev.start_time else None,
        "end_time": ev.end_time.isoformat() if ev.end_time else None,
        "location": ev.location,
        "meeting_link": ev.meeting_link,
        "status": ev.status,
        "review_status": ev.review_status,
    }


def list_events(
    db: Session,
    review_status: str = "approved",
    status_filter: Optional[str] = None,
    upcoming_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> List[Event]:
    """List events filtered by review_status, status, and optional upcoming window."""
    filters = [Event.review_status == review_status]
    if status_filter:
        filters.append(Event.status == status_filter)
    if upcoming_only:
        filters.append(Event.start_time.is_not(None))
        filters.append(Event.start_time >= datetime.now(timezone.utc))
        filters.append(Event.status != "cancelled")

    return (
        db.execute(
            select(Event)
            .options(joinedload(Event.source_email))
            .where(*filters)
            .order_by(Event.start_time.asc().nulls_last(), Event.event_id.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )


def get_event_by_id(db: Session, event_id: int, include_history: bool = False) -> Optional[Event]:
    """Fetch a single event by ID, optionally preloading source email and history."""
    stmt = select(Event).options(joinedload(Event.source_email)).where(Event.event_id == event_id)
    if include_history:
        stmt = stmt.options(joinedload(Event.history_entries))
    return db.execute(stmt).unique().scalar_one_or_none()


def update_event(
    db: Session,
    ev: Event,
    updates: EventUpdateRequest,
    change_type: str = "updated",
) -> Event:
    """Apply partial updates to an event and record an audit history entry."""
    patch = updates.model_dump(exclude_unset=True)
    if not patch:
        return ev

    old_snap = event_snapshot(ev)
    for field, value in patch.items():
        setattr(ev, field, value)

    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="event",
            event_id=ev.event_id,
            source_email_id=ev.source_email_id,
            change_type=change_type,
            old_value=old_snap,
            new_value=event_snapshot(ev),
        )
    )
    db.commit()
    db.refresh(ev)
    return ev


def delete_event(db: Session, ev: Event) -> None:
    """Delete an event record (cascading its history entries)."""
    db.delete(ev)
    db.commit()


def approve_event_suggestion(
    db: Session,
    ev: Event,
    edits: Optional[EventUpdateRequest] = None,
) -> Event:
    """Approve a pending event suggestion, optionally applying human edits first."""
    if ev.review_status != "pending":
        raise ValueError(f"Event {ev.event_id} has already been reviewed ({ev.review_status}).")

    old_snap = event_snapshot(ev)
    edited = False
    if edits is not None:
        patch = edits.model_dump(exclude_unset=True)
        for field, value in patch.items():
            setattr(ev, field, value)
            edited = True

    ev.review_status = "approved"
    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="event",
            event_id=ev.event_id,
            source_email_id=ev.source_email_id,
            change_type="edited_and_approved" if edited else "approved",
            old_value=old_snap,
            new_value=event_snapshot(ev),
        )
    )
    db.commit()
    db.refresh(ev)
    return ev


def reject_event_suggestion(db: Session, ev: Event) -> Event:
    """Reject a pending event suggestion and log the decision."""
    if ev.review_status != "pending":
        raise ValueError(f"Event {ev.event_id} has already been reviewed ({ev.review_status}).")

    old_snap = event_snapshot(ev)
    ev.review_status = "rejected"
    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="event",
            event_id=ev.event_id,
            source_email_id=ev.source_email_id,
            change_type="rejected",
            old_value=old_snap,
            new_value=event_snapshot(ev),
        )
    )
    db.commit()
    db.refresh(ev)
    return ev
