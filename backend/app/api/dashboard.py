from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.database import get_db
from backend.app.models.email import Email, EmailPrediction
from backend.app.models.event import Event
from backend.app.models.task import Task
from backend.app.schemas.email import EmailSummaryOut
from backend.app.schemas.task_event import DashboardSummaryResponse, EventOut, TaskOut
from backend.app.services import event_service, task_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse, summary="Get dashboard overview")
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    """Aggregate email, task, event, and pending suggestion statistics for the dashboard."""
    now = datetime.now(timezone.utc)

    total_emails = db.execute(select(func.count(Email.email_id))).scalar_one()
    unprocessed_emails = db.execute(
        select(func.count(Email.email_id)).where(Email.processed_at.is_(None))
    ).scalar_one()
    high_urgency_emails_count = db.execute(
        select(func.count(EmailPrediction.prediction_id)).where(EmailPrediction.urgency == "High")
    ).scalar_one()

    pending_task_suggestions = db.execute(
        select(func.count(Task.task_id)).where(Task.review_status == "pending")
    ).scalar_one()
    pending_event_suggestions = db.execute(
        select(func.count(Event.event_id)).where(Event.review_status == "pending")
    ).scalar_one()

    pending_tasks_count = db.execute(
        select(func.count(Task.task_id)).where(
            Task.review_status == "approved", Task.status != "completed", Task.status != "cancelled"
        )
    ).scalar_one()
    completed_tasks_count = db.execute(
        select(func.count(Task.task_id)).where(
            Task.review_status == "approved", Task.status == "completed"
        )
    ).scalar_one()
    upcoming_events_count = db.execute(
        select(func.count(Event.event_id)).where(
            Event.review_status == "approved",
            Event.start_time.is_not(None),
            Event.start_time >= now,
            Event.status != "cancelled",
        )
    ).scalar_one()

    pending_tasks = [
        t
        for t in task_service.list_tasks(db=db, review_status="approved", limit=10)
        if t.status not in {"completed", "cancelled"}
    ][:5]
    upcoming_events = event_service.list_events(
        db=db, review_status="approved", upcoming_only=True, limit=5
    )
    high_priority_emails = (
        db.execute(
            select(Email)
            .join(EmailPrediction, Email.email_id == EmailPrediction.email_id)
            .options(joinedload(Email.prediction))
            .where(EmailPrediction.urgency == "High")
            .order_by(Email.received_at.desc())
            .limit(5)
        )
        .scalars()
        .all()
    )

    return DashboardSummaryResponse(
        total_emails=total_emails,
        unprocessed_emails=unprocessed_emails,
        high_urgency_emails_count=high_urgency_emails_count,
        pending_suggestions_count=pending_task_suggestions + pending_event_suggestions,
        pending_tasks_count=pending_tasks_count,
        completed_tasks_count=completed_tasks_count,
        upcoming_events_count=upcoming_events_count,
        pending_tasks=[TaskOut.model_validate(t) for t in pending_tasks],
        upcoming_events=[EventOut.model_validate(ev) for ev in upcoming_events],
        high_priority_emails=[EmailSummaryOut.model_validate(e) for e in high_priority_emails],
    )
