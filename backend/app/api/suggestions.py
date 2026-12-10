from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.task_event import (
    EventOut,
    EventUpdateRequest,
    PendingSuggestionsResponse,
    TaskOut,
    TaskUpdateRequest,
)
from backend.app.services import event_service, task_service

router = APIRouter(prefix="/suggestions", tags=["Review Suggestions"])


@router.get("", response_model=PendingSuggestionsResponse, summary="List pending AI suggestions")
def list_pending_suggestions(db: Session = Depends(get_db)) -> PendingSuggestionsResponse:
    """Return all AI-extracted tasks and events awaiting human approval."""
    pending_tasks = task_service.list_tasks(db=db, review_status="pending", limit=200)
    pending_events = event_service.list_events(db=db, review_status="pending", limit=200)
    return PendingSuggestionsResponse(
        tasks=[TaskOut.model_validate(t) for t in pending_tasks],
        events=[EventOut.model_validate(ev) for ev in pending_events],
        total_pending=len(pending_tasks) + len(pending_events),
    )


@router.post(
    "/tasks/{task_id}/approve",
    response_model=TaskOut,
    summary="Approve (and optionally edit) a pending task suggestion",
)
def approve_task(
    task_id: int,
    edits: Optional[TaskUpdateRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> TaskOut:
    """Promote a pending task suggestion into a confirmed task."""
    task = task_service.get_task_by_id(db=db, task_id=task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task suggestion not found.")
    try:
        approved = task_service.approve_task_suggestion(db=db, task=task, edits=edits)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TaskOut.model_validate(approved)


@router.post(
    "/tasks/{task_id}/reject",
    response_model=TaskOut,
    summary="Reject a pending task suggestion",
)
def reject_task(task_id: int, db: Session = Depends(get_db)) -> TaskOut:
    """Reject a pending task suggestion so it never becomes a confirmed task."""
    task = task_service.get_task_by_id(db=db, task_id=task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task suggestion not found.")
    try:
        rejected = task_service.reject_task_suggestion(db=db, task=task)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TaskOut.model_validate(rejected)


@router.post(
    "/events/{event_id}/approve",
    response_model=EventOut,
    summary="Approve (and optionally edit) a pending event suggestion",
)
def approve_event(
    event_id: int,
    edits: Optional[EventUpdateRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> EventOut:
    """Promote a pending event suggestion into a confirmed event."""
    ev = event_service.get_event_by_id(db=db, event_id=event_id)
    if ev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event suggestion not found.")
    try:
        approved = event_service.approve_event_suggestion(db=db, ev=ev, edits=edits)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EventOut.model_validate(approved)


@router.post(
    "/events/{event_id}/reject",
    response_model=EventOut,
    summary="Reject a pending event suggestion",
)
def reject_event(event_id: int, db: Session = Depends(get_db)) -> EventOut:
    """Reject a pending event suggestion so it never becomes a confirmed event."""
    ev = event_service.get_event_by_id(db=db, event_id=event_id)
    if ev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event suggestion not found.")
    try:
        rejected = event_service.reject_event_suggestion(db=db, ev=ev)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EventOut.model_validate(rejected)
