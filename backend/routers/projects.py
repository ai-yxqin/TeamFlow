"""Project CRUD, Project Memory Board, and task status endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db, utc_now
from backend.models import Project, ProjectTask
from backend.schemas import ProjectCreate, ProjectMemoryOut, ProjectOut, TaskStatusUpdate
from backend.services.memory_service import build_project_out, get_project_memory

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[ProjectOut]:
    projects = db.query(Project).order_by(Project.id.asc()).all()
    return [build_project_out(db, p) for p in projects]


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectOut:
    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        current_stage=payload.current_stage.strip() or "进行中",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return build_project_out(db, project)


@router.get("/{project_id}/memory", response_model=ProjectMemoryOut)
def read_project_memory(project_id: int, db: Session = Depends(get_db)) -> ProjectMemoryOut:
    try:
        return get_project_memory(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{project_id}/tasks/{task_id}")
def update_task_status(
    project_id: int,
    task_id: int,
    payload: TaskStatusUpdate,
    db: Session = Depends(get_db),
) -> dict:
    task = (
        db.query(ProjectTask)
        .filter(ProjectTask.id == task_id, ProjectTask.project_id == project_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found in project {project_id}")

    task.status = payload.status
    task.updated_at = utc_now()
    db.commit()
    db.refresh(task)
    return {"id": task.id, "status": task.status, "updated_at": task.updated_at.isoformat()}
