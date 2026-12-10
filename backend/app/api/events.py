from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.task_event import EventDetailOut, EventOut, EventUpdateRequest
from backend.app.services import event_service

router = APIRouter(prefix="/events", tags=["Events"])


@router.get("", response_model=List[EventOut], summary="List confirmed events")
def list_confirmed_events(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    upcoming_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[EventOut]:
    """Retrieve approved events, optionally filtered by status or upcoming start time."""
    events = event_service.list_events(
        db=db,
        review_status="approved",
        status_filter=status_filter,
        upcoming_only=upcoming_only,
        limit=limit,
        offset=offset,
    )
    return [EventOut.model_validate(ev) for ev in events]


@router.get("/{event_id}", response_model=EventDetailOut, summary="Get event details and history")
def get_event(event_id: int, db: Session = Depends(get_db)) -> EventDetailOut:
    """Retrieve an approved event with its full change history."""
    ev = event_service.get_event_by_id(db=db, event_id=event_id, include_history=True)
    if ev is None or ev.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    return EventDetailOut.model_validate(ev)


@router.patch("/{event_id}", response_model=EventOut, summary="Edit a confirmed event")
def edit_event(
    event_id: int,
    payload: EventUpdateRequest,
    db: Session = Depends(get_db),
) -> EventOut:
    """Update fields on an approved event and log the change."""
    ev = event_service.get_event_by_id(db=db, event_id=event_id)
    if ev is None or ev.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    updated = event_service.update_event(db=db, ev=ev, updates=payload)
    return EventOut.model_validate(updated)


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an event",
)
def remove_event(event_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete an approved event."""
    ev = event_service.get_event_by_id(db=db, event_id=event_id)
    if ev is None or ev.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    event_service.delete_event(db=db, ev=ev)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
