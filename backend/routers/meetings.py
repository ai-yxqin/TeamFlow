"""Meeting import (paste or .txt/.md upload), single-call analysis, HITL review, and confirm commit."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Meeting, Project
from backend.schemas import (
    CandidateOut,
    CandidateUpdate,
    MeetingConfirmRequest,
    MeetingConfirmResultOut,
    MeetingCreate,
    MeetingDetailOut,
    MeetingListItemOut,
)
from backend.services.meeting_service import (
    analyze_meeting,
    confirm_meeting_review,
    create_meeting_with_segments,
    reopen_meeting_review,
    serialize_meeting_detail,
    serialize_meeting_list_item,
    update_candidate,
)

router = APIRouter(tags=["meetings"])


@router.get("/api/projects/{project_id}/meetings", response_model=list[MeetingListItemOut])
def list_project_meetings(project_id: int, db: Session = Depends(get_db)) -> list[MeetingListItemOut]:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    meetings = (
        db.query(Meeting)
        .filter(Meeting.project_id == project_id)
        .order_by(Meeting.sequence_num.asc())
        .all()
    )
    return [serialize_meeting_list_item(m) for m in meetings]


@router.post("/api/projects/{project_id}/meetings", response_model=MeetingDetailOut, status_code=201)
def create_meeting_from_text(
    project_id: int,
    payload: MeetingCreate,
    db: Session = Depends(get_db),
) -> MeetingDetailOut:
    try:
        meeting = create_meeting_with_segments(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI 分析调用失败：{exc}") from exc
    return serialize_meeting_detail(db, meeting)


@router.post("/api/projects/{project_id}/meetings/upload", response_model=MeetingDetailOut, status_code=201)
async def create_meeting_from_file(
    project_id: int,
    title: str = Form(...),
    meeting_type: str = Form("new_meeting"),
    parent_meeting_id: Optional[int] = Form(None),
    auto_analyze: bool = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> MeetingDetailOut:
    filename = (file.filename or "").lower()
    if filename and not (filename.endswith(".txt") or filename.endswith(".md")):
        raise HTTPException(status_code=400, detail="仅支持上传 .txt 或 .md 格式的会议转写文件。")

    raw_bytes = await file.read()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raw_text = raw_bytes.decode("gbk", errors="replace")

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="上传的转写文件内容为空。")

    m_type = "continue_previous" if meeting_type == "continue_previous" else "new_meeting"
    payload = MeetingCreate(
        title=title,
        meeting_type=m_type,
        parent_meeting_id=parent_meeting_id,
        raw_transcript=raw_text,
        auto_analyze=auto_analyze,
    )
    try:
        meeting = create_meeting_with_segments(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI 分析调用失败：{exc}") from exc
    return serialize_meeting_detail(db, meeting)


@router.get("/api/meetings/{meeting_id}", response_model=MeetingDetailOut)
def read_meeting_detail(meeting_id: int, db: Session = Depends(get_db)) -> MeetingDetailOut:
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    return serialize_meeting_detail(db, meeting)


@router.post("/api/meetings/{meeting_id}/analyze", response_model=MeetingDetailOut)
def run_meeting_analysis(meeting_id: int, db: Session = Depends(get_db)) -> MeetingDetailOut:
    try:
        meeting = analyze_meeting(db, meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI 分析调用失败：{exc}") from exc
    return serialize_meeting_detail(db, meeting)


@router.patch("/api/meetings/{meeting_id}/candidates/{candidate_id}", response_model=CandidateOut)
def patch_candidate(
    meeting_id: int,
    candidate_id: int,
    payload: CandidateUpdate,
    db: Session = Depends(get_db),
) -> CandidateOut:
    try:
        update_candidate(db, meeting_id, candidate_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    detail = serialize_meeting_detail(db, meeting)
    for c in detail.candidates:
        if c.id == candidate_id:
            return c
    raise HTTPException(status_code=404, detail="Candidate not found")


@router.post("/api/meetings/{meeting_id}/confirm", response_model=MeetingConfirmResultOut)
def confirm_meeting(
    meeting_id: int,
    payload: MeetingConfirmRequest | None = None,
    db: Session = Depends(get_db),
) -> MeetingConfirmResultOut:
    try:
        return confirm_meeting_review(db, meeting_id, summary_override=payload.summary if payload else None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/meetings/{meeting_id}/reopen", response_model=MeetingDetailOut)
def reopen_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
) -> MeetingDetailOut:
    try:
        meeting = reopen_meeting_review(db, meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serialize_meeting_detail(db, meeting)
