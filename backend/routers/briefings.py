"""Pre-meeting briefing generation, lock-preserving regeneration, and snapshot confirmation endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import MeetingBriefing, Project
from backend.schemas import (
    BriefingGenerateRequest,
    BriefingOut,
    BriefingRegenerateRequest,
    BriefingUpdateRequest,
)
from backend.services.briefing_service import (
    confirm_briefing,
    generate_briefing,
    regenerate_briefing,
    serialize_briefing,
    update_briefing,
)

router = APIRouter(tags=["briefings"])


@router.get("/api/projects/{project_id}/briefings", response_model=list[BriefingOut])
def list_project_briefings(project_id: int, db: Session = Depends(get_db)) -> list[BriefingOut]:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    rows = (
        db.query(MeetingBriefing)
        .filter(MeetingBriefing.project_id == project_id)
        .order_by(MeetingBriefing.updated_at.desc(), MeetingBriefing.id.desc())
        .all()
    )
    return [serialize_briefing(b) for b in rows]


@router.post("/api/projects/{project_id}/briefings/generate", response_model=BriefingOut, status_code=201)
def create_briefing(
    project_id: int,
    payload: BriefingGenerateRequest,
    db: Session = Depends(get_db),
) -> BriefingOut:
    try:
        briefing = generate_briefing(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"会前简报生成失败：{exc}") from exc
    return serialize_briefing(briefing)


@router.patch("/api/briefings/{briefing_id}", response_model=BriefingOut)
def patch_briefing(
    briefing_id: int,
    payload: BriefingUpdateRequest,
    db: Session = Depends(get_db),
) -> BriefingOut:
    try:
        briefing = update_briefing(db, briefing_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return serialize_briefing(briefing)


@router.post("/api/briefings/{briefing_id}/regenerate", response_model=BriefingOut)
def regen_briefing(
    briefing_id: int,
    payload: BriefingRegenerateRequest | None = None,
    db: Session = Depends(get_db),
) -> BriefingOut:
    try:
        briefing = regenerate_briefing(db, briefing_id, payload or BriefingRegenerateRequest())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"简报重新生成失败：{exc}") from exc
    return serialize_briefing(briefing)


@router.post("/api/briefings/{briefing_id}/confirm", response_model=BriefingOut)
def confirm_briefing_endpoint(briefing_id: int, db: Session = Depends(get_db)) -> BriefingOut:
    try:
        briefing = confirm_briefing(db, briefing_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return serialize_briefing(briefing)
