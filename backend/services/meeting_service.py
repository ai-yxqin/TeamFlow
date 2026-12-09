"""Meeting ingestion, single-call AI analysis, citation verification, and atomic memory commit."""

import json
import re
from typing import Iterable

from sqlalchemy.orm import Session

from backend.database import utc_now
from backend.models import (
    Meeting,
    MeetingCandidate,
    OpenQuestion,
    Project,
    ProjectDecision,
    ProjectTask,
    TranscriptSegment,
)
from backend.schemas import (
    CandidateOut,
    CandidateUpdate,
    MeetingConfirmResultOut,
    MeetingCreate,
    MeetingDetailOut,
    MeetingListItemOut,
    TranscriptSegmentOut,
)
from backend.services.llm_client import analyze_meeting_with_llm
from backend.services.transcript_parser import parse_transcript


def _sanitize_owner(owner: str | None) -> str | None:
    """Strip parenthetical role/title annotations from owner names."""
    if not owner:
        return None
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", owner).strip()
    return cleaned or None


def verify_segment_citations(
    claimed_ids: Iterable[int],
    valid_indices: set[int],
    segment_map: dict[int, TranscriptSegment],
    claimed_quote: str,
) -> tuple[list[int], str, str]:
    """Deterministic anti-hallucination guard on LLM citations.

    Filters out non-existent segment IDs and flags ungrounded claims as 'unverified'.
    """
    valid_ids = [idx for idx in claimed_ids if idx in valid_indices]
    # Deduplicate preserving order
    dedup_ids = list(dict.fromkeys(valid_ids))
    if not dedup_ids:
        return [], claimed_quote.strip(), "unverified"

    quote = claimed_quote.strip()
    if not quote:
        first_seg = segment_map[dedup_ids[0]]
        quote = first_seg.content
    return dedup_ids, quote, "verified"


def create_meeting_with_segments(
    db: Session,
    project_id: int,
    payload: MeetingCreate,
) -> Meeting:
    """Create a meeting record and parse its raw transcript into numbered segments."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")

    max_seq = (
        db.query(Meeting.sequence_num)
        .filter(Meeting.project_id == project_id)
        .order_by(Meeting.sequence_num.desc())
        .first()
    )
    next_seq = (max_seq[0] + 1) if max_seq else 1

    meeting = Meeting(
        project_id=project_id,
        sequence_num=next_seq,
        title=payload.title.strip(),
        meeting_type=payload.meeting_type,
        parent_meeting_id=payload.parent_meeting_id,
        raw_transcript=payload.raw_transcript,
        status="draft",
    )
    db.add(meeting)
    db.flush()

    parsed = parse_transcript(payload.raw_transcript)
    for seg in parsed:
        db.add(
            TranscriptSegment(
                meeting_id=meeting.id,
                segment_index=seg.segment_index,
                speaker=seg.speaker,
                timestamp=seg.timestamp,
                content=seg.content,
            )
        )
    db.commit()
    db.refresh(meeting)

    if payload.auto_analyze and parsed:
        analyze_meeting(db, meeting.id)
        db.refresh(meeting)

    return meeting


def analyze_meeting(db: Session, meeting_id: int) -> Meeting:
    """Run Call 1 (1 LLM structured output call) against active project memory and save pending candidates."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise ValueError(f"Meeting {meeting_id} not found")

    segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.segment_index.asc())
        .all()
    )
    if not segments:
        raise ValueError("会议转写内容为空，无法执行 AI 分析。")

    # Query current confirmed project memory (strictly scoped by project_id)
    active_decisions_rows = (
        db.query(ProjectDecision)
        .filter(ProjectDecision.project_id == meeting.project_id, ProjectDecision.status == "active")
        .order_by(ProjectDecision.id.asc())
        .all()
    )
    unfinished_tasks_rows = (
        db.query(ProjectTask)
        .filter(
            ProjectTask.project_id == meeting.project_id,
            ProjectTask.status.in_(["todo", "in_progress", "blocked"]),
        )
        .order_by(ProjectTask.id.asc())
        .all()
    )
    open_questions_rows = (
        db.query(OpenQuestion)
        .filter(OpenQuestion.project_id == meeting.project_id, OpenQuestion.status == "open")
        .order_by(OpenQuestion.id.asc())
        .all()
    )

    segments_input = [
        {
            "segment_index": s.segment_index,
            "speaker": s.speaker,
            "timestamp": s.timestamp,
            "content": s.content,
        }
        for s in segments
    ]
    active_decisions_input = [
        {"id": d.id, "version": d.version, "title": d.title, "content": d.content}
        for d in active_decisions_rows
    ]
    unfinished_tasks_input = [
        {
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "owner": t.owner,
            "due_date": t.due_date,
            "status": t.status,
        }
        for t in unfinished_tasks_rows
    ]
    open_questions_input = [
        {"id": q.id, "question": q.question, "context": q.context}
        for q in open_questions_rows
    ]

    analysis_output, mode_used = analyze_meeting_with_llm(
        meeting_title=meeting.title,
        segments=segments_input,
        active_decisions=active_decisions_input,
        unfinished_tasks=unfinished_tasks_input,
        open_questions=open_questions_input,
    )

    # Clear previous unconfirmed candidates on re-analysis
    db.query(MeetingCandidate).filter(MeetingCandidate.meeting_id == meeting.id).delete()

    valid_seg_indices = {s.segment_index for s in segments}
    segment_map = {s.segment_index: s for s in segments}
    valid_decision_ids = {d.id for d in active_decisions_rows}
    unfinished_task_map = {t.id: t for t in unfinished_tasks_rows}
    valid_task_ids = set(unfinished_task_map.keys())
    valid_question_ids = {q.id for q in open_questions_rows}

    for d in analysis_output.decisions:
        seg_ids, quote, ver_status = verify_segment_citations(
            d.source_segment_ids, valid_seg_indices, segment_map, d.source_quote
        )
        rel_id = d.supersedes_decision_id if d.supersedes_decision_id in valid_decision_ids else None
        action = "supersede" if (d.action_type == "supersede" and rel_id is not None) else "new"
        db.add(
            MeetingCandidate(
                meeting_id=meeting.id,
                project_id=meeting.project_id,
                candidate_type="decision",
                action_type=action,
                title=d.title.strip(),
                content=d.content.strip(),
                related_entity_id=rel_id,
                conflict_reason=d.conflict_reason if action == "supersede" else None,
                source_segment_ids_json=json.dumps(seg_ids),
                source_quote=quote,
                verification_status=ver_status,
                review_status="pending",
            )
        )

    for t in analysis_output.tasks:
        seg_ids, quote, ver_status = verify_segment_citations(
            t.source_segment_ids, valid_seg_indices, segment_map, t.source_quote
        )
        rel_id = t.related_task_id if t.related_task_id in valid_task_ids else None
        action = "update" if (t.action_type == "update" and rel_id is not None) else "new"
        locked_title = (
            unfinished_task_map[rel_id].title
            if action == "update" and rel_id is not None
            else t.title.strip()
        )
        db.add(
            MeetingCandidate(
                meeting_id=meeting.id,
                project_id=meeting.project_id,
                candidate_type="task",
                action_type=action,
                title=locked_title,
                content=t.description.strip(),
                owner=_sanitize_owner(t.owner),
                due_date=t.due_date,
                target_status=t.target_status,
                related_entity_id=rel_id,
                source_segment_ids_json=json.dumps(seg_ids),
                source_quote=quote,
                verification_status=ver_status,
                review_status="pending",
            )
        )

    for q in analysis_output.open_questions:
        seg_ids, quote, ver_status = verify_segment_citations(
            q.source_segment_ids, valid_seg_indices, segment_map, q.source_quote
        )
        rel_id = q.related_question_id if q.related_question_id in valid_question_ids else None
        action = "resolve" if (q.action_type == "resolve" and rel_id is not None) else "new"
        db.add(
            MeetingCandidate(
                meeting_id=meeting.id,
                project_id=meeting.project_id,
                candidate_type="question",
                action_type=action,
                title=q.question.strip(),
                content=(q.resolution or q.context).strip(),
                related_entity_id=rel_id,
                source_segment_ids_json=json.dumps(seg_ids),
                source_quote=quote,
                verification_status=ver_status,
                review_status="pending",
            )
        )

    meeting.summary = analysis_output.summary
    meeting.key_topics_json = json.dumps(analysis_output.key_topics, ensure_ascii=False)
    meeting.status = "analyzed"
    meeting.analysis_mode = mode_used
    db.commit()
    db.refresh(meeting)
    return meeting


def update_candidate(
    db: Session,
    meeting_id: int,
    candidate_id: int,
    patch: CandidateUpdate,
) -> MeetingCandidate:
    candidate = (
        db.query(MeetingCandidate)
        .filter(MeetingCandidate.id == candidate_id, MeetingCandidate.meeting_id == meeting_id)
        .first()
    )
    if not candidate:
        raise ValueError(f"Candidate {candidate_id} in meeting {meeting_id} not found")

    data = patch.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(candidate, field, value)
    db.commit()
    db.refresh(candidate)
    return candidate


def confirm_meeting_review(
    db: Session,
    meeting_id: int,
    summary_override: str | None = None,
) -> MeetingConfirmResultOut:
    """Atomically commit ONLY accepted candidates to formal Project Memory."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise ValueError(f"Meeting {meeting_id} not found")
    if meeting.status == "confirmed":
        raise ValueError("该会议已经确认入库，请勿重复提交。")

    if summary_override is not None:
        meeting.summary = summary_override.strip()

    accepted = (
        db.query(MeetingCandidate)
        .filter(
            MeetingCandidate.meeting_id == meeting_id,
            MeetingCandidate.review_status == "accepted",
        )
        .order_by(MeetingCandidate.id.asc())
        .all()
    )

    decisions_created = 0
    decisions_superseded = 0
    tasks_created = 0
    tasks_updated = 0
    questions_created = 0
    questions_resolved = 0

    now = utc_now()

    for cand in accepted:
        if cand.candidate_type == "decision":
            old_decision = None
            new_version = 1
            if cand.action_type == "supersede" and cand.related_entity_id:
                old_decision = (
                    db.query(ProjectDecision)
                    .filter(
                        ProjectDecision.id == cand.related_entity_id,
                        ProjectDecision.project_id == meeting.project_id,
                    )
                    .first()
                )
                if old_decision:
                    new_version = old_decision.version + 1

            new_dec = ProjectDecision(
                project_id=meeting.project_id,
                source_meeting_id=meeting.id,
                version=new_version,
                title=cand.title,
                content=cand.content,
                status="active",
                supersedes_decision_id=old_decision.id if old_decision else None,
                source_segment_ids_json=cand.source_segment_ids_json,
                source_quote=cand.source_quote,
                verification_status=cand.verification_status,
                confirmed_at=now,
            )
            db.add(new_dec)
            db.flush()
            decisions_created += 1

            if old_decision and old_decision.status == "active":
                old_decision.status = "superseded"
                old_decision.superseded_by_decision_id = new_dec.id
                decisions_superseded += 1

        elif cand.candidate_type == "task":
            updated_existing = False
            if cand.action_type == "update" and cand.related_entity_id:
                existing_task = (
                    db.query(ProjectTask)
                    .filter(
                        ProjectTask.id == cand.related_entity_id,
                        ProjectTask.project_id == meeting.project_id,
                    )
                    .first()
                )
                if existing_task:
                    # Deterministic anti-tamper guard: UPDATE_STATUS only updates status, locking original title/fields
                    existing_task.status = cand.target_status or existing_task.status
                    existing_task.last_updated_meeting_id = meeting.id
                    existing_task.updated_at = now
                    tasks_updated += 1
                    updated_existing = True

            if not updated_existing:
                db.add(
                    ProjectTask(
                        project_id=meeting.project_id,
                        source_meeting_id=meeting.id,
                        last_updated_meeting_id=meeting.id,
                        title=cand.title,
                        description=cand.content,
                        owner=cand.owner,
                        due_date=cand.due_date,
                        status=cand.target_status or "todo",
                        source_segment_ids_json=cand.source_segment_ids_json,
                        source_quote=cand.source_quote,
                        verification_status=cand.verification_status,
                        created_at=now,
                        updated_at=now,
                    )
                )
                tasks_created += 1

        elif cand.candidate_type == "question":
            resolved_existing = False
            if cand.action_type == "resolve" and cand.related_entity_id:
                existing_q = (
                    db.query(OpenQuestion)
                    .filter(
                        OpenQuestion.id == cand.related_entity_id,
                        OpenQuestion.project_id == meeting.project_id,
                    )
                    .first()
                )
                if existing_q:
                    existing_q.status = "resolved"
                    existing_q.resolution = cand.content
                    existing_q.resolved_meeting_id = meeting.id
                    existing_q.updated_at = now
                    questions_resolved += 1
                    resolved_existing = True

            if not resolved_existing:
                db.add(
                    OpenQuestion(
                        project_id=meeting.project_id,
                        source_meeting_id=meeting.id,
                        question=cand.title,
                        context=cand.content,
                        status="open",
                        source_segment_ids_json=cand.source_segment_ids_json,
                        source_quote=cand.source_quote,
                        verification_status=cand.verification_status,
                        created_at=now,
                        updated_at=now,
                    )
                )
                questions_created += 1

    meeting.status = "confirmed"
    meeting.confirmed_at = now
    db.commit()

    return MeetingConfirmResultOut(
        meeting_id=meeting.id,
        status=meeting.status,
        decisions_created=decisions_created,
        decisions_superseded=decisions_superseded,
        tasks_created=tasks_created,
        tasks_updated=tasks_updated,
        questions_created=questions_created,
        questions_resolved=questions_resolved,
    )


def reopen_meeting_review(db: Session, meeting_id: int) -> Meeting:
    """Rollback formal memory changes from the latest confirmed meeting so it can be re-reviewed."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise ValueError(f"Meeting {meeting_id} not found")
    if meeting.status != "confirmed":
        raise ValueError("仅已确认入库的会议支持撤回重审。")

    later_confirmed = (
        db.query(Meeting)
        .filter(
            Meeting.project_id == meeting.project_id,
            Meeting.status == "confirmed",
            Meeting.sequence_num > meeting.sequence_num,
        )
        .first()
    )
    if later_confirmed:
        raise ValueError("仅允许撤回最新一场已确认的会议，请先撤回后续已确认会议。")

    now = utc_now()

    # 1. Rollback decisions created by this meeting and restore superseded prior decisions
    created_decisions = (
        db.query(ProjectDecision)
        .filter(
            ProjectDecision.project_id == meeting.project_id,
            ProjectDecision.source_meeting_id == meeting.id,
        )
        .all()
    )
    for dec in created_decisions:
        if dec.supersedes_decision_id:
            prior = (
                db.query(ProjectDecision)
                .filter(
                    ProjectDecision.id == dec.supersedes_decision_id,
                    ProjectDecision.project_id == meeting.project_id,
                )
                .first()
            )
            if prior:
                prior.status = "active"
                prior.superseded_by_decision_id = None
        db.delete(dec)

    # 2. Delete tasks created by this meeting, and revert status updates made by this meeting
    created_tasks = (
        db.query(ProjectTask)
        .filter(
            ProjectTask.project_id == meeting.project_id,
            ProjectTask.source_meeting_id == meeting.id,
        )
        .all()
    )
    for t in created_tasks:
        db.delete(t)

    updated_tasks = (
        db.query(ProjectTask)
        .filter(
            ProjectTask.project_id == meeting.project_id,
            ProjectTask.source_meeting_id != meeting.id,
            ProjectTask.last_updated_meeting_id == meeting.id,
        )
        .all()
    )
    for t in updated_tasks:
        t.status = "todo"
        t.last_updated_meeting_id = t.source_meeting_id
        t.updated_at = now

    # 3. Delete questions created by this meeting, and revert resolved questions
    created_questions = (
        db.query(OpenQuestion)
        .filter(
            OpenQuestion.project_id == meeting.project_id,
            OpenQuestion.source_meeting_id == meeting.id,
        )
        .all()
    )
    for q in created_questions:
        db.delete(q)

    resolved_questions = (
        db.query(OpenQuestion)
        .filter(
            OpenQuestion.project_id == meeting.project_id,
            OpenQuestion.resolved_meeting_id == meeting.id,
        )
        .all()
    )
    for q in resolved_questions:
        q.status = "open"
        q.resolution = None
        q.resolved_meeting_id = None
        q.updated_at = now

    meeting.status = "analyzed"
    meeting.confirmed_at = None
    db.commit()
    db.refresh(meeting)
    return meeting


def serialize_meeting_list_item(m: Meeting) -> MeetingListItemOut:
    return MeetingListItemOut(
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


def serialize_meeting_detail(db: Session, meeting: Meeting) -> MeetingDetailOut:
    # Build lookup titles for related entities in the same project
    dec_titles = {
        d.id: d.title
        for d in db.query(ProjectDecision).filter(ProjectDecision.project_id == meeting.project_id).all()
    }
    task_titles = {
        t.id: t.title
        for t in db.query(ProjectTask).filter(ProjectTask.project_id == meeting.project_id).all()
    }
    q_titles = {
        q.id: q.question
        for q in db.query(OpenQuestion).filter(OpenQuestion.project_id == meeting.project_id).all()
    }

    candidates_out: list[CandidateOut] = []
    for c in meeting.candidates:
        rel_title = None
        if c.related_entity_id:
            if c.candidate_type == "decision":
                rel_title = dec_titles.get(c.related_entity_id)
            elif c.candidate_type == "task":
                rel_title = task_titles.get(c.related_entity_id)
            elif c.candidate_type == "question":
                rel_title = q_titles.get(c.related_entity_id)

        candidates_out.append(
            CandidateOut(
                id=c.id,
                meeting_id=c.meeting_id,
                project_id=c.project_id,
                candidate_type=c.candidate_type,  # type: ignore[arg-type]
                action_type=c.action_type,
                title=c.title,
                content=c.content,
                owner=c.owner,
                due_date=c.due_date,
                target_status=c.target_status,
                related_entity_id=c.related_entity_id,
                related_entity_title=rel_title,
                conflict_reason=c.conflict_reason,
                source_segment_ids=json.loads(c.source_segment_ids_json or "[]"),
                source_quote=c.source_quote,
                verification_status=c.verification_status,  # type: ignore[arg-type]
                review_status=c.review_status,  # type: ignore[arg-type]
            )
        )

    return MeetingDetailOut(
        id=meeting.id,
        project_id=meeting.project_id,
        sequence_num=meeting.sequence_num,
        title=meeting.title,
        meeting_type=meeting.meeting_type,
        parent_meeting_id=meeting.parent_meeting_id,
        raw_transcript=meeting.raw_transcript,
        summary=meeting.summary,
        key_topics=json.loads(meeting.key_topics_json or "[]"),
        status=meeting.status,
        analysis_mode=meeting.analysis_mode,
        created_at=meeting.created_at,
        confirmed_at=meeting.confirmed_at,
        segments=[
            TranscriptSegmentOut(
                id=s.id,
                segment_index=s.segment_index,
                speaker=s.speaker,
                timestamp=s.timestamp,
                content=s.content,
            )
            for s in meeting.segments
        ],
        candidates=candidates_out,
    )
