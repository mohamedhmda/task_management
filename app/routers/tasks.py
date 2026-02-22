from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import asc, desc, func, over
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Task, User
from app.schemas import TaskCreate, TaskListResponse, TaskResponse, TaskUpdate

router = APIRouter()

# Allowed sort columns to prevent arbitrary column access
SORT_COLUMNS = {
    "created_at": Task.created_at,
    "due_date": Task.due_date,
    "title": Task.title,
    "status": Task.status,
}


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    """Create a new task"""
    task = Task(
        title=task_in.title,
        description=task_in.description,
        due_date=task_in.due_date,
        status=task_in.status or "incomplete",
        owner_id=current_user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task  # type: ignore[return-value]


@router.get("", response_model=TaskListResponse)
def list_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    task_status: Optional[str] = Query(None, alias="status", pattern="^(incomplete|complete)$"),
    due_before: Optional[date] = Query(None),
    due_after: Optional[date] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|due_date|title|status)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
) -> TaskListResponse:
    """Retrieve a paginated, filtered, sorted list of the current user's tasks."""
    # Single query: select tasks + total count via window function
    total_count = over(func.count(Task.id))
    query = db.query(Task, total_count.label("total")).filter(
        Task.owner_id == current_user.id
    )

    # Apply optional filters
    if task_status is not None:
        query = query.filter(Task.status == task_status)
    if due_before is not None:
        query = query.filter(Task.due_date <= due_before)
    if due_after is not None:
        query = query.filter(Task.due_date >= due_after)

    # Apply sorting, pagination, and execute in one pass
    sort_column = SORT_COLUMNS[sort_by]
    order_func = asc if order == "asc" else desc
    rows = query.order_by(order_func(sort_column)).offset(skip).limit(limit).all()

    # Extract tasks and total from the result rows
    tasks = [row[0] for row in rows]
    total = rows[0][1] if rows else 0

    return TaskListResponse(total=total, skip=skip, limit=limit, tasks=tasks)  # type: ignore[arg-type]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    """Retrieve a specific task by ID. Returns 404 if not found or not owned."""
    task = (
        db.query(Task)
        .filter(Task.id == task_id, Task.owner_id == current_user.id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return task  # type: ignore[return-value]


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    """Update a task."""
    task = (
        db.query(Task)
        .filter(Task.id == task_id, Task.owner_id == current_user.id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    # Apply only the fields that were explicitly provided
    update_data = task_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task  # type: ignore[return-value]


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete a task permanently. Returns 204 on success."""
    task = (
        db.query(Task)
        .filter(Task.id == task_id, Task.owner_id == current_user.id)
        .first()
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
