import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.email import Email
from backend.app.models.event import Event
from backend.app.models.history import TaskEventHistory
from backend.app.models.task import Task
from backend.app.schemas.llm import LLMExtractionResult
from backend.app.llm import (
    LLMAPIError,
    LLMConfigurationError,
    extract_email_actions,
)
from backend.app.services.ml_service import classify_and_store_prediction, get_inference_service

logger = logging.getLogger(__name__)


@dataclass
class EmailProcessingOutcome:
    """Outcome summary for processing a single email."""

    email_id: int
    already_processed: bool
    ml_models_loaded: int
    llm_executed: bool
    tasks_affected: int
    events_affected: int
    processed_at: Optional[datetime]


def _task_snapshot(task: Task) -> Dict[str, Any]:
    return {
        "title": task.title,
        "description": task.description,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "priority": task.priority,
        "status": task.status,
        "review_status": task.review_status,
    }


def _event_snapshot(ev: Event) -> Dict[str, Any]:
    return {
        "title": ev.title,
        "start_time": ev.start_time.isoformat() if ev.start_time else None,
        "end_time": ev.end_time.isoformat() if ev.end_time else None,
        "location": ev.location,
        "meeting_link": ev.meeting_link,
        "status": ev.status,
        "review_status": ev.review_status,
    }


def _load_same_thread_context(
    db: Session, email: Email
) -> Tuple[List[Email], List[Task], List[Event]]:
    """Load prior messages, tasks, and events strictly within the same Gmail thread_id."""
    prior_messages = (
        db.execute(
            select(Email)
            .where(
                Email.user_id == email.user_id,
                Email.thread_id == email.thread_id,
                Email.email_id != email.email_id,
                Email.received_at <= email.received_at,
            )
            .order_by(Email.received_at.asc(), Email.email_id.asc())
        )
        .scalars()
        .all()
    )

    thread_tasks = (
        db.execute(
            select(Task)
            .join(Email, Task.source_email_id == Email.email_id)
            .where(
                Email.user_id == email.user_id,
                Email.thread_id == email.thread_id,
                Task.review_status != "rejected",
            )
            .order_by(Task.task_id.asc())
        )
        .scalars()
        .all()
    )

    thread_events = (
        db.execute(
            select(Event)
            .join(Email, Event.source_email_id == Email.email_id)
            .where(
                Email.user_id == email.user_id,
                Email.thread_id == email.thread_id,
                Event.review_status != "rejected",
            )
            .order_by(Event.event_id.asc())
        )
        .scalars()
        .all()
    )
    return list(prior_messages), list(thread_tasks), list(thread_events)


def apply_extraction_to_db(
    db: Session,
    email: Email,
    extraction: LLMExtractionResult,
    thread_tasks: List[Task],
    thread_events: List[Event],
) -> Tuple[int, int]:
    """Persist validated LLM tasks/events and thread-aware history in one transaction."""
    task_map = {t.task_id: t for t in thread_tasks}
    event_map = {ev.event_id: ev for ev in thread_events}
    tasks_affected = 0
    events_affected = 0

    try:
        for item in extraction.tasks:
            if item.action == "create":
                task = Task(
                    source_email_id=email.email_id,
                    title=item.title,
                    description=item.description,
                    deadline=item.deadline,
                    priority=item.priority,
                    status="pending",
                    review_status="pending",
                )
                db.add(task)
                db.flush()
                db.add(
                    TaskEventHistory(
                        entity_type="task",
                        task_id=task.task_id,
                        source_email_id=email.email_id,
                        change_type="created",
                        old_value=None,
                        new_value=_task_snapshot(task),
                    )
                )
                task_map[task.task_id] = task
                tasks_affected += 1
                continue

            target_task = task_map.get(item.target_task_id) if item.target_task_id else None
            if target_task is None:
                logger.warning(
                    "Ignoring task action '%s' with invalid or out-of-thread target_task_id=%s",
                    item.action,
                    item.target_task_id,
                )
                continue

            old_snap = _task_snapshot(target_task)
            if item.action == "cancel":
                target_task.status = "cancelled"
                change_type = "cancelled"
            elif item.action == "confirm":
                if target_task.status == "cancelled":
                    target_task.status = "pending"
                change_type = "confirmed"
            else:
                target_task.title = item.title or target_task.title
                if item.description is not None:
                    target_task.description = item.description
                if item.deadline is not None:
                    target_task.deadline = item.deadline
                target_task.priority = item.priority
                change_type = "updated"

            db.flush()
            db.add(
                TaskEventHistory(
                    entity_type="task",
                    task_id=target_task.task_id,
                    source_email_id=email.email_id,
                    change_type=change_type,
                    old_value=old_snap,
                    new_value=_task_snapshot(target_task),
                )
            )
            tasks_affected += 1

        for item in extraction.events:
            if item.action == "create":
                ev_status = (
                    "postponed"
                    if item.postponed_without_new_date
                    else "confirmed"
                )
                ev = Event(
                    source_email_id=email.email_id,
                    title=item.title,
                    start_time=None if item.postponed_without_new_date else item.start_time,
                    end_time=None if item.postponed_without_new_date else item.end_time,
                    location=item.location,
                    meeting_link=item.meeting_link,
                    status=ev_status,
                    review_status="pending",
                )
                db.add(ev)
                db.flush()
                db.add(
                    TaskEventHistory(
                        entity_type="event",
                        event_id=ev.event_id,
                        source_email_id=email.email_id,
                        change_type="created",
                        old_value=None,
                        new_value=_event_snapshot(ev),
                    )
                )
                event_map[ev.event_id] = ev
                events_affected += 1
                continue

            target_ev = event_map.get(item.target_event_id) if item.target_event_id else None
            if target_ev is None:
                logger.warning(
                    "Ignoring event action '%s' with invalid or out-of-thread target_event_id=%s",
                    item.action,
                    item.target_event_id,
                )
                continue

            old_snap = _event_snapshot(target_ev)
            if item.action == "cancel":
                target_ev.status = "cancelled"
                change_type = "cancelled"
            elif item.action == "postpone":
                if item.postponed_without_new_date or item.start_time is None:
                    # Do not continue displaying old date as confirmed when postponed without new date
                    target_ev.start_time = None
                    target_ev.end_time = None
                    target_ev.status = "postponed"
                else:
                    target_ev.start_time = item.start_time
                    target_ev.end_time = item.end_time
                    target_ev.status = "rescheduled"
                change_type = "postponed"
            elif item.action == "confirm":
                target_ev.status = "confirmed"
                if item.start_time is not None:
                    target_ev.start_time = item.start_time
                if item.end_time is not None:
                    target_ev.end_time = item.end_time
                change_type = "confirmed"
            else:
                target_ev.title = item.title or target_ev.title
                if item.start_time is not None:
                    target_ev.start_time = item.start_time
                if item.end_time is not None:
                    target_ev.end_time = item.end_time
                if item.location is not None:
                    target_ev.location = item.location
                if item.meeting_link is not None:
                    target_ev.meeting_link = item.meeting_link
                change_type = "updated"

            db.flush()
            db.add(
                TaskEventHistory(
                    entity_type="event",
                    event_id=target_ev.event_id,
                    source_email_id=email.email_id,
                    change_type=change_type,
                    old_value=old_snap,
                    new_value=_event_snapshot(target_ev),
                )
            )
            events_affected += 1

        email.processed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return tasks_affected, events_affected


def process_single_email(
    db: Session, email: Email, force: bool = False
) -> EmailProcessingOutcome:
    """Run ML classification and thread-aware LLM extraction on a single email."""
    if email.processed_at is not None and not force:
        return EmailProcessingOutcome(
            email_id=email.email_id,
            already_processed=True,
            ml_models_loaded=0,
            llm_executed=False,
            tasks_affected=0,
            events_affected=0,
            processed_at=email.processed_at,
        )

    service = get_inference_service()
    loaded_count = sum(1 for runner in service.tasks.values() if runner.is_loaded)
    classify_and_store_prediction(db=db, email=email, service=service)

    prior_messages, thread_tasks, thread_events = _load_same_thread_context(db, email)
    extraction = extract_email_actions(
        email=email,
        thread_messages=prior_messages,
        thread_tasks=thread_tasks,
        thread_events=thread_events,
    )
    tasks_affected, events_affected = apply_extraction_to_db(
        db=db,
        email=email,
        extraction=extraction,
        thread_tasks=thread_tasks,
        thread_events=thread_events,
    )
    return EmailProcessingOutcome(
        email_id=email.email_id,
        already_processed=False,
        ml_models_loaded=loaded_count,
        llm_executed=True,
        tasks_affected=tasks_affected,
        events_affected=events_affected,
        processed_at=email.processed_at,
    )


def process_unprocessed_emails(email_ids: List[int]) -> None:
    """
    Background task for processing newly synchronized emails in chronological order.

    Duplicate processing is prevented by filtering on `processed_at IS NULL`.
    """
    if not email_ids:
        return

    with SessionLocal() as db:
        pending_emails = (
            db.execute(
                select(Email)
                .where(Email.email_id.in_(email_ids), Email.processed_at.is_(None))
                .order_by(Email.received_at.asc(), Email.email_id.asc())
            )
            .scalars()
            .all()
        )
        if not pending_emails:
            logger.info("No unprocessed emails remaining for ids=%s", email_ids)
            return

        for email_obj in pending_emails:
            try:
                process_single_email(db=db, email=email_obj, force=False)
            except LLMConfigurationError as exc:
                logger.warning("LLM skipped for email_id=%s: %s", email_obj.email_id, exc)
                break
            except LLMAPIError as exc:
                logger.error("LLM extraction failed for email_id=%s: %s", email_obj.email_id, exc)
            except Exception as exc:
                logger.exception(
                    "Unexpected error processing email_id=%s: %s",
                    email_obj.email_id,
                    exc.__class__.__name__,
                )
