from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.task_event import TaskDetailOut, TaskOut, TaskUpdateRequest
from backend.app.services import task_service

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=List[TaskOut], summary="List confirmed tasks")
def list_confirmed_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority_filter: Optional[str] = Query(default=None, alias="priority"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[TaskOut]:
    """Retrieve approved tasks, optionally filtered by status and priority."""
    tasks = task_service.list_tasks(
        db=db,
        review_status="approved",
        status_filter=status_filter,
        priority_filter=priority_filter,
        limit=limit,
        offset=offset,
    )
    return [TaskOut.model_validate(t) for t in tasks]


@router.get("/{task_id}", response_model=TaskDetailOut, summary="Get task details and history")
def get_task(task_id: int, db: Session = Depends(get_db)) -> TaskDetailOut:
    """Retrieve an approved task with its full change history."""
    task = task_service.get_task_by_id(db=db, task_id=task_id, include_history=True)
    if task is None or task.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    return TaskDetailOut.model_validate(task)


@router.patch("/{task_id}", response_model=TaskOut, summary="Edit a confirmed task")
def edit_task(
    task_id: int,
    payload: TaskUpdateRequest,
    db: Session = Depends(get_db),
) -> TaskOut:
    """Update fields on an approved task and log the change."""
    task = task_service.get_task_by_id(db=db, task_id=task_id)
    if task is None or task.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    updated = task_service.update_task(db=db, task=task, updates=payload)
    return TaskOut.model_validate(updated)


@router.post("/{task_id}/complete", response_model=TaskOut, summary="Mark a task as completed")
def mark_task_completed(task_id: int, db: Session = Depends(get_db)) -> TaskOut:
    """Mark an approved task as completed."""
    task = task_service.get_task_by_id(db=db, task_id=task_id)
    if task is None or task.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    completed = task_service.complete_task(db=db, task=task)
    return TaskOut.model_validate(completed)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task",
)
def remove_task(task_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete an approved task."""
    task = task_service.get_task_by_id(db=db, task_id=task_id)
    if task is None or task.review_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    task_service.delete_task(db=db, task=task)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
