"""Pre-meeting briefing generation, lock-preserving regeneration, and context snapshots."""

import json

from sqlalchemy.orm import Session

from backend.database import utc_now
from backend.models import MeetingBriefing, Project
from backend.schemas import (
    BriefingGenerateRequest,
    BriefingOut,
    BriefingOutput,
    BriefingRegenerateRequest,
    BriefingSection,
    BriefingUpdateRequest,
    ContextSnapshotOut,
)
from backend.services.llm_client import generate_briefing_with_llm
from backend.services.memory_service import assemble_four_layer_context

SECTION_TITLES: dict[str, str] = {
    "background_recap": "1. 项目背景与上次会议回顾",
    "active_decisions": "2. 当前有效的历史决策",
    "task_progress": "3. 当前任务进度",
    "open_questions": "4. 尚未解决的问题",
    "recommended_agenda": "5. AI 推荐本次会议议程",
    "sources": "6. 历史信息来源追溯",
}


def _output_to_sections(output: BriefingOutput) -> dict[str, dict]:
    raw = output.model_dump()
    sections: dict[str, dict] = {}
    for key, title in SECTION_TITLES.items():
        sections[key] = {
            "key": key,
            "title": title,
            "content": raw.get(key, ""),
            "locked": False,
            "user_edited": False,
        }
    return sections


def serialize_briefing(b: MeetingBriefing) -> BriefingOut:
    raw_sections = json.loads(b.sections_json or "{}")
    sections = {k: BriefingSection(**v) for k, v in raw_sections.items()}
    raw_snapshot = json.loads(b.snapshot_json or "{}")
    snapshot = ContextSnapshotOut(
        included_meeting_ids=raw_snapshot.get("included_meeting_ids", []),
        active_decision_ids=raw_snapshot.get("active_decision_ids", []),
        superseded_decision_ids=raw_snapshot.get("superseded_decision_ids", []),
        task_ids=raw_snapshot.get("task_ids", []),
        question_ids=raw_snapshot.get("question_ids", []),
        include_raw_transcript=raw_snapshot.get("include_raw_transcript", False),
        generated_at=raw_snapshot.get("generated_at", b.created_at.isoformat()),
    )
    return BriefingOut(
        id=b.id,
        project_id=b.project_id,
        target_meeting_title=b.target_meeting_title,
        target_topic=b.target_topic,
        version=b.version,
        status=b.status,
        generation_mode=b.generation_mode,
        sections=sections,
        snapshot=snapshot,
        created_at=b.created_at,
        updated_at=b.updated_at,
        confirmed_at=b.confirmed_at,
    )


def generate_briefing(db: Session, project_id: int, req: BriefingGenerateRequest) -> MeetingBriefing:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")

    context_payload, snapshot_meta = assemble_four_layer_context(
        db=db,
        project_id=project_id,
        included_meeting_ids=req.included_meeting_ids,
        include_raw_transcript=req.include_raw_transcript,
    )

    output, mode_used = generate_briefing_with_llm(
        project_name=project.name,
        target_meeting_title=req.target_meeting_title,
        target_topic=req.target_topic,
        context_payload=context_payload,
    )

    now = utc_now()
    snapshot_meta["generated_at"] = now.isoformat()
    sections = _output_to_sections(output)

    briefing = MeetingBriefing(
        project_id=project_id,
        target_meeting_title=req.target_meeting_title.strip(),
        target_topic=req.target_topic.strip(),
        version=1,
        status="draft",
        generation_mode=mode_used,
        sections_json=json.dumps(sections, ensure_ascii=False),
        snapshot_json=json.dumps(snapshot_meta, ensure_ascii=False),
        created_at=now,
        updated_at=now,
    )
    db.add(briefing)
    db.commit()
    db.refresh(briefing)
    return briefing


def update_briefing(db: Session, briefing_id: int, req: BriefingUpdateRequest) -> MeetingBriefing:
    briefing = db.query(MeetingBriefing).filter(MeetingBriefing.id == briefing_id).first()
    if not briefing:
        raise ValueError(f"Briefing {briefing_id} not found")

    if req.target_meeting_title is not None:
        briefing.target_meeting_title = req.target_meeting_title.strip()
    if req.target_topic is not None:
        briefing.target_topic = req.target_topic.strip()

    sections = json.loads(briefing.sections_json or "{}")
    for key, patch in req.sections.items():
        if key not in sections:
            continue
        if patch.content is not None and patch.content != sections[key]["content"]:
            sections[key]["content"] = patch.content
            sections[key]["user_edited"] = True
        if patch.locked is not None:
            sections[key]["locked"] = patch.locked

    briefing.sections_json = json.dumps(sections, ensure_ascii=False)
    briefing.updated_at = utc_now()
    db.commit()
    db.refresh(briefing)
    return briefing


def regenerate_briefing(
    db: Session,
    briefing_id: int,
    req: BriefingRegenerateRequest,
) -> MeetingBriefing:
    """Regenerate unlocked briefing sections while strictly preserving locked or user-edited sections."""
    briefing = db.query(MeetingBriefing).filter(MeetingBriefing.id == briefing_id).first()
    if not briefing:
        raise ValueError(f"Briefing {briefing_id} not found")

    project = db.query(Project).filter(Project.id == briefing.project_id).first()
    if not project:
        raise ValueError(f"Project {briefing.project_id} not found")

    old_snapshot = json.loads(briefing.snapshot_json or "{}")
    target_title = (
        req.target_meeting_title.strip()
        if req.target_meeting_title is not None
        else briefing.target_meeting_title
    )
    target_topic = req.target_topic.strip() if req.target_topic is not None else briefing.target_topic
    included_ids = (
        req.included_meeting_ids
        if req.included_meeting_ids is not None
        else old_snapshot.get("included_meeting_ids")
    )
    include_raw = (
        req.include_raw_transcript
        if req.include_raw_transcript is not None
        else old_snapshot.get("include_raw_transcript", False)
    )

    context_payload, snapshot_meta = assemble_four_layer_context(
        db=db,
        project_id=briefing.project_id,
        included_meeting_ids=included_ids,
        include_raw_transcript=include_raw,
    )
    output, mode_used = generate_briefing_with_llm(
        project_name=project.name,
        target_meeting_title=target_title,
        target_topic=target_topic,
        context_payload=context_payload,
    )

    new_sections = _output_to_sections(output)
    old_sections = json.loads(briefing.sections_json or "{}")

    # Preserve locked or user-edited sections verbatim
    for key, old_sec in old_sections.items():
        if old_sec.get("locked") or old_sec.get("user_edited"):
            new_sections[key] = old_sec

    now = utc_now()
    snapshot_meta["generated_at"] = now.isoformat()

    briefing.target_meeting_title = target_title
    briefing.target_topic = target_topic
    briefing.version += 1
    briefing.status = "draft"
    briefing.generation_mode = mode_used
    briefing.sections_json = json.dumps(new_sections, ensure_ascii=False)
    briefing.snapshot_json = json.dumps(snapshot_meta, ensure_ascii=False)
    briefing.updated_at = now
    db.commit()
    db.refresh(briefing)
    return briefing


def confirm_briefing(db: Session, briefing_id: int) -> MeetingBriefing:
    briefing = db.query(MeetingBriefing).filter(MeetingBriefing.id == briefing_id).first()
    if not briefing:
        raise ValueError(f"Briefing {briefing_id} not found")

    now = utc_now()
    briefing.status = "confirmed"
    briefing.confirmed_at = now
    briefing.updated_at = now
    db.commit()
    db.refresh(briefing)
    return briefing
