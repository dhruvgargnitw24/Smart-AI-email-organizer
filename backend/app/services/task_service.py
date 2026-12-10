from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models.history import TaskEventHistory
from backend.app.models.task import Task
from backend.app.schemas.task_event import TaskUpdateRequest


def task_snapshot(task: Task) -> Dict[str, Any]:
    """Serialize task fields into a JSON-safe snapshot for TaskEventHistory."""
    return {
        "title": task.title,
        "description": task.description,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "priority": task.priority,
        "status": task.status,
        "review_status": task.review_status,
    }


def list_tasks(
    db: Session,
    review_status: str = "approved",
    status_filter: Optional[str] = None,
    priority_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[Task]:
    """List tasks filtered by review_status, status, and priority."""
    filters = [Task.review_status == review_status]
    if status_filter:
        filters.append(Task.status == status_filter)
    if priority_filter:
        filters.append(Task.priority == priority_filter)

    return (
        db.execute(
            select(Task)
            .options(joinedload(Task.source_email))
            .where(*filters)
            .order_by(Task.deadline.asc().nulls_last(), Task.task_id.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )


def get_task_by_id(db: Session, task_id: int, include_history: bool = False) -> Optional[Task]:
    """Fetch a single task by ID, optionally preloading source email and history."""
    stmt = select(Task).options(joinedload(Task.source_email)).where(Task.task_id == task_id)
    if include_history:
        stmt = stmt.options(joinedload(Task.history_entries))
    return db.execute(stmt).unique().scalar_one_or_none()


def update_task(
    db: Session,
    task: Task,
    updates: TaskUpdateRequest,
    change_type: str = "updated",
) -> Task:
    """Apply partial updates to a task and record an audit history entry."""
    patch = updates.model_dump(exclude_unset=True)
    if not patch:
        return task

    old_snap = task_snapshot(task)
    for field, value in patch.items():
        setattr(task, field, value)

    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="task",
            task_id=task.task_id,
            source_email_id=task.source_email_id,
            change_type=change_type,
            old_value=old_snap,
            new_value=task_snapshot(task),
        )
    )
    db.commit()
    db.refresh(task)
    return task


def complete_task(db: Session, task: Task) -> Task:
    """Mark an approved task as completed and log the change."""
    old_snap = task_snapshot(task)
    task.status = "completed"
    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="task",
            task_id=task.task_id,
            source_email_id=task.source_email_id,
            change_type="completed",
            old_value=old_snap,
            new_value=task_snapshot(task),
        )
    )
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, task: Task) -> None:
    """Delete a task record (cascading its history entries)."""
    db.delete(task)
    db.commit()


def approve_task_suggestion(
    db: Session,
    task: Task,
    edits: Optional[TaskUpdateRequest] = None,
) -> Task:
    """Approve a pending task suggestion, optionally applying human edits first."""
    if task.review_status != "pending":
        raise ValueError(f"Task {task.task_id} has already been reviewed ({task.review_status}).")

    old_snap = task_snapshot(task)
    edited = False
    if edits is not None:
        patch = edits.model_dump(exclude_unset=True)
        for field, value in patch.items():
            setattr(task, field, value)
            edited = True

    task.review_status = "approved"
    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="task",
            task_id=task.task_id,
            source_email_id=task.source_email_id,
            change_type="edited_and_approved" if edited else "approved",
            old_value=old_snap,
            new_value=task_snapshot(task),
        )
    )
    db.commit()
    db.refresh(task)
    return task


def reject_task_suggestion(db: Session, task: Task) -> Task:
    """Reject a pending task suggestion and log the decision."""
    if task.review_status != "pending":
        raise ValueError(f"Task {task.task_id} has already been reviewed ({task.review_status}).")

    old_snap = task_snapshot(task)
    task.review_status = "rejected"
    db.flush()
    db.add(
        TaskEventHistory(
            entity_type="task",
            task_id=task.task_id,
            source_email_id=task.source_email_id,
            change_type="rejected",
            old_value=old_snap,
            new_value=task_snapshot(task),
        )
    )
    db.commit()
    db.refresh(task)
    return task
