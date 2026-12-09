"""Deterministic SQL retrieval for Project Memory Board and 4-layer Briefing Context."""

import json
from typing import Any

from sqlalchemy.orm import Session

from backend.models import Meeting, OpenQuestion, Project, ProjectDecision, ProjectTask, TranscriptSegment
from backend.schemas import (
    MeetingListItemOut,
    OpenQuestionOut,
    ProjectDecisionOut,
    ProjectMemoryOut,
    ProjectOut,
    ProjectTaskOut,
)


def build_project_out(db: Session, project: Project) -> ProjectOut:
    meeting_count = db.query(Meeting).filter(Meeting.project_id == project.id).count()
    active_decision_count = (
        db.query(ProjectDecision)
        .filter(ProjectDecision.project_id == project.id, ProjectDecision.status == "active")
        .count()
    )
    open_task_count = (
        db.query(ProjectTask)
        .filter(
            ProjectTask.project_id == project.id,
            ProjectTask.status.in_(["todo", "in_progress", "blocked"]),
        )
        .count()
    )
    open_question_count = (
        db.query(OpenQuestion)
        .filter(OpenQuestion.project_id == project.id, OpenQuestion.status == "open")
        .count()
    )
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        current_stage=project.current_stage,
        meeting_count=meeting_count,
        active_decision_count=active_decision_count,
        open_task_count=open_task_count,
        open_question_count=open_question_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def get_project_memory(db: Session, project_id: int) -> ProjectMemoryOut:
    """Return full deterministic Project Memory state strictly scoped to project_id."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")

    meetings = (
        db.query(Meeting)
        .filter(Meeting.project_id == project_id)
        .order_by(Meeting.sequence_num.asc())
        .all()
    )
    meeting_map = {m.id: m for m in meetings}
    confirmed_meetings = [
        MeetingListItemOut(
            id=m.id,
            project_id=m.project_id,
            sequence_num=m.sequence_num,
            title=m.title,
            meeting_type=m.meeting_type,
            parent_meeting_id=m.parent_meeting_id,
            status=m.status,
            analysis_mode=m.analysis_mode,
            segment_count=len(m.segments),
            pending_candidate_count=sum(1 for c in m.candidates if c.review_status == "pending"),
            accepted_candidate_count=sum(1 for c in m.candidates if c.review_status == "accepted"),
            created_at=m.created_at,
            confirmed_at=m.confirmed_at,
        )
        for m in meetings
        if m.status == "confirmed"
    ]

    decisions_rows = (
        db.query(ProjectDecision)
        .filter(ProjectDecision.project_id == project_id)
        .order_by(ProjectDecision.confirmed_at.desc(), ProjectDecision.id.desc())
        .all()
    )
    decisions = [
        ProjectDecisionOut(
            id=d.id,
            project_id=d.project_id,
            source_meeting_id=d.source_meeting_id,
            source_meeting_title=meeting_map[d.source_meeting_id].title if d.source_meeting_id in meeting_map else "",
            source_meeting_seq=meeting_map[d.source_meeting_id].sequence_num if d.source_meeting_id in meeting_map else 0,
            version=d.version,
            title=d.title,
            content=d.content,
            status=d.status,
            supersedes_decision_id=d.supersedes_decision_id,
            superseded_by_decision_id=d.superseded_by_decision_id,
            source_segment_ids=json.loads(d.source_segment_ids_json or "[]"),
            source_quote=d.source_quote,
            verification_status=d.verification_status,
            confirmed_at=d.confirmed_at,
        )
        for d in decisions_rows
    ]

    tasks_rows = (
        db.query(ProjectTask)
        .filter(ProjectTask.project_id == project_id)
        .order_by(ProjectTask.updated_at.desc(), ProjectTask.id.desc())
        .all()
    )
    tasks = [
        ProjectTaskOut(
            id=t.id,
            project_id=t.project_id,
            source_meeting_id=t.source_meeting_id,
            source_meeting_title=meeting_map[t.source_meeting_id].title if t.source_meeting_id in meeting_map else "",
            last_updated_meeting_id=t.last_updated_meeting_id,
            last_updated_meeting_title=(
                meeting_map[t.last_updated_meeting_id].title if t.last_updated_meeting_id in meeting_map else ""
            ),
            title=t.title,
            description=t.description,
            owner=t.owner,
            due_date=t.due_date,
            status=t.status,
            source_segment_ids=json.loads(t.source_segment_ids_json or "[]"),
            source_quote=t.source_quote,
            verification_status=t.verification_status,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in tasks_rows
    ]

    questions_rows = (
        db.query(OpenQuestion)
        .filter(OpenQuestion.project_id == project_id)
        .order_by(OpenQuestion.updated_at.desc(), OpenQuestion.id.desc())
        .all()
    )
    open_questions = [
        OpenQuestionOut(
            id=q.id,
            project_id=q.project_id,
            source_meeting_id=q.source_meeting_id,
            source_meeting_title=meeting_map[q.source_meeting_id].title if q.source_meeting_id in meeting_map else "",
            resolved_meeting_id=q.resolved_meeting_id,
            question=q.question,
            context=q.context,
            resolution=q.resolution,
            status=q.status,
            source_segment_ids=json.loads(q.source_segment_ids_json or "[]"),
            source_quote=q.source_quote,
            verification_status=q.verification_status,
            created_at=q.created_at,
            updated_at=q.updated_at,
        )
        for q in questions_rows
    ]

    return ProjectMemoryOut(
        project=build_project_out(db, project),
        confirmed_meetings=confirmed_meetings,
        decisions=decisions,
        tasks=tasks,
        open_questions=open_questions,
    )


def assemble_four_layer_context(
    db: Session,
    project_id: int,
    included_meeting_ids: list[int] | None = None,
    include_raw_transcript: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Assemble deterministic 4-layer project memory and snapshot metadata."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")

    meetings_q = db.query(Meeting).filter(Meeting.project_id == project_id, Meeting.status == "confirmed")
    if included_meeting_ids is not None:
        meetings_q = meetings_q.filter(Meeting.id.in_(included_meeting_ids or [-1]))
    meetings = meetings_q.order_by(Meeting.sequence_num.asc()).all()
    selected_meeting_ids = [m.id for m in meetings]
    meeting_seq_map = {m.id: m.sequence_num for m in meetings}

    # Layer 1: Active Decisions
    active_decisions_rows = (
        db.query(ProjectDecision)
        .filter(ProjectDecision.project_id == project_id, ProjectDecision.status == "active")
        .order_by(ProjectDecision.id.asc())
        .all()
    )
    active_decisions = [
        {
            "id": d.id,
            "version": d.version,
            "title": d.title,
            "content": d.content,
            "source_meeting_id": d.source_meeting_id,
            "source_meeting_seq": meeting_seq_map.get(d.source_meeting_id, 0),
            "source_segment_ids": json.loads(d.source_segment_ids_json or "[]"),
            "source_quote": d.source_quote,
        }
        for d in active_decisions_rows
    ]

    # Layer 2: Unfinished tasks (exclude completed/cancelled) + Open Questions
    all_tasks = (
        db.query(ProjectTask)
        .filter(ProjectTask.project_id == project_id)
        .order_by(ProjectTask.id.asc())
        .all()
    )
    unfinished_tasks = [
        {
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "owner": t.owner,
            "due_date": t.due_date,
            "status": t.status,
            "source_meeting_id": t.source_meeting_id,
        }
        for t in all_tasks
        if t.status in ("todo", "in_progress", "blocked")
    ]
    completed_tasks = [
        {"id": t.id, "title": t.title, "status": t.status}
        for t in all_tasks
        if t.status == "completed"
    ]

    open_questions_rows = (
        db.query(OpenQuestion)
        .filter(OpenQuestion.project_id == project_id, OpenQuestion.status == "open")
        .order_by(OpenQuestion.id.asc())
        .all()
    )
    open_questions = [
        {
            "id": q.id,
            "question": q.question,
            "context": q.context,
            "source_meeting_id": q.source_meeting_id,
            "source_meeting_seq": meeting_seq_map.get(q.source_meeting_id, 0),
        }
        for q in open_questions_rows
    ]

    # Layer 3: Confirmed Meeting Summaries & Superseded Decisions
    superseded_rows = (
        db.query(ProjectDecision)
        .filter(ProjectDecision.project_id == project_id, ProjectDecision.status == "superseded")
        .order_by(ProjectDecision.id.asc())
        .all()
    )
    superseded_decisions = [
        {
            "id": d.id,
            "version": d.version,
            "title": d.title,
            "superseded_by_decision_id": d.superseded_by_decision_id,
        }
        for d in superseded_rows
    ]

    meetings_payload = []
    for m in meetings:
        item: dict[str, Any] = {
            "id": m.id,
            "sequence_num": m.sequence_num,
            "title": m.title,
            "status": m.status,
            "summary": m.summary or "",
        }
        # Layer 4: Raw transcript segments (optional)
        if include_raw_transcript:
            segs = (
                db.query(TranscriptSegment)
                .filter(TranscriptSegment.meeting_id == m.id)
                .order_by(TranscriptSegment.segment_index.asc())
                .all()
            )
            item["segments"] = [
                f"[S{s.segment_index}] ({s.timestamp}) {s.speaker}: {s.content}" for s in segs
            ]
        meetings_payload.append(item)

    context_payload = {
        "project_stage": project.current_stage,
        "meetings": meetings_payload,
        "active_decisions": active_decisions,
        "superseded_decisions": superseded_decisions,
        "unfinished_tasks": unfinished_tasks,
        "completed_tasks": completed_tasks,
        "open_questions": open_questions,
    }

    snapshot_meta = {
        "included_meeting_ids": selected_meeting_ids,
        "active_decision_ids": [d["id"] for d in active_decisions],
        "superseded_decision_ids": [d["id"] for d in superseded_decisions],
        "task_ids": [t["id"] for t in unfinished_tasks],
        "question_ids": [q["id"] for q in open_questions],
        "include_raw_transcript": include_raw_transcript,
    }
    return context_payload, snapshot_meta
