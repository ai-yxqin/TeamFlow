"""Pydantic v2 schemas for API requests/responses and LLM structured outputs."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ============================================================
# LLM Structured Output Schemas (2 Core LLM Calls)
# ============================================================


class LLMDecisionCandidate(BaseModel):
    action_type: Literal["new", "supersede"] = "new"
    title: str
    content: str
    supersedes_decision_id: Optional[int] = None
    conflict_reason: Optional[str] = None
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str = ""


class LLMTaskCandidate(BaseModel):
    action_type: Literal["new", "update"] = "new"
    related_task_id: Optional[int] = None
    title: str
    description: str = ""
    owner: Optional[str] = None
    due_date: Optional[str] = None
    target_status: Literal["todo", "in_progress", "blocked", "completed", "cancelled"] = "todo"
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str = ""


class LLMQuestionCandidate(BaseModel):
    action_type: Literal["new", "resolve"] = "new"
    related_question_id: Optional[int] = None
    question: str
    context: str = ""
    resolution: Optional[str] = None
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str = ""


class MeetingAnalysisOutput(BaseModel):
    """Call 1 Structured Output: summary, topics, decisions/conflicts, tasks, open questions."""

    summary: str
    key_topics: list[str] = Field(default_factory=list)
    decisions: list[LLMDecisionCandidate] = Field(default_factory=list)
    tasks: list[LLMTaskCandidate] = Field(default_factory=list)
    open_questions: list[LLMQuestionCandidate] = Field(default_factory=list)


class BriefingOutput(BaseModel):
    """Call 2 Structured Output: 6 mandatory briefing sections."""

    background_recap: str
    active_decisions: str
    task_progress: str
    open_questions: str
    recommended_agenda: str
    sources: str


# ============================================================
# System & Project Schemas
# ============================================================


class SystemModeOut(BaseModel):
    mode: Literal["mock", "live"]
    has_api_key: bool
    model: str
    base_url: str


class SystemModeUpdate(BaseModel):
    mode: Literal["mock", "live"]


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    current_stage: str = "架构设计与方案评审期"


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    current_stage: str
    meeting_count: int = 0
    active_decision_count: int = 0
    open_task_count: int = 0
    open_question_count: int = 0
    created_at: datetime
    updated_at: datetime


# ============================================================
# Meeting & Candidate Schemas
# ============================================================


class MeetingCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    meeting_type: Literal["new_meeting", "continue_previous"] = "new_meeting"
    parent_meeting_id: Optional[int] = None
    raw_transcript: str = Field(..., min_length=1)
    auto_analyze: bool = True


class TranscriptSegmentOut(BaseModel):
    id: int
    segment_index: int
    speaker: str
    timestamp: str
    content: str


class CandidateOut(BaseModel):
    id: int
    meeting_id: int
    project_id: int
    candidate_type: Literal["decision", "task", "question"]
    action_type: str
    title: str
    content: str
    owner: Optional[str] = None
    due_date: Optional[str] = None
    target_status: Optional[str] = None
    related_entity_id: Optional[int] = None
    related_entity_title: Optional[str] = None
    conflict_reason: Optional[str] = None
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str = ""
    verification_status: Literal["verified", "unverified"]
    review_status: Literal["pending", "accepted", "ignored"]


class CandidateUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    owner: Optional[str] = None
    due_date: Optional[str] = None
    target_status: Optional[Literal["todo", "in_progress", "blocked", "completed", "cancelled"]] = None
    action_type: Optional[Literal["new", "supersede", "update", "resolve"]] = None
    related_entity_id: Optional[int] = None
    conflict_reason: Optional[str] = None
    review_status: Optional[Literal["pending", "accepted", "ignored"]] = None


class MeetingListItemOut(BaseModel):
    id: int
    project_id: int
    sequence_num: int
    title: str
    meeting_type: str
    parent_meeting_id: Optional[int] = None
    status: str
    analysis_mode: Optional[str] = None
    segment_count: int = 0
    pending_candidate_count: int = 0
    accepted_candidate_count: int = 0
    created_at: datetime
    confirmed_at: Optional[datetime] = None


class MeetingDetailOut(BaseModel):
    id: int
    project_id: int
    sequence_num: int
    title: str
    meeting_type: str
    parent_meeting_id: Optional[int] = None
    raw_transcript: str
    summary: Optional[str] = None
    key_topics: list[str] = Field(default_factory=list)
    status: str
    analysis_mode: Optional[str] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None
    segments: list[TranscriptSegmentOut] = Field(default_factory=list)
    candidates: list[CandidateOut] = Field(default_factory=list)


class MeetingConfirmRequest(BaseModel):
    summary: Optional[str] = None


class MeetingConfirmResultOut(BaseModel):
    meeting_id: int
    status: str
    decisions_created: int
    decisions_superseded: int
    tasks_created: int
    tasks_updated: int
    questions_created: int
    questions_resolved: int


# ============================================================
# Project Memory Schemas
# ============================================================


class ProjectDecisionOut(BaseModel):
    id: int
    project_id: int
    source_meeting_id: int
    source_meeting_title: str
    source_meeting_seq: int
    version: int
    title: str
    content: str
    status: str
    supersedes_decision_id: Optional[int] = None
    superseded_by_decision_id: Optional[int] = None
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str
    verification_status: str
    confirmed_at: datetime


class ProjectTaskOut(BaseModel):
    id: int
    project_id: int
    source_meeting_id: int
    source_meeting_title: str
    last_updated_meeting_id: int
    last_updated_meeting_title: str
    title: str
    description: str
    owner: Optional[str] = None
    due_date: Optional[str] = None
    status: str
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str
    verification_status: str
    created_at: datetime
    updated_at: datetime


class TaskStatusUpdate(BaseModel):
    status: Literal["todo", "in_progress", "blocked", "completed", "cancelled"]


class OpenQuestionOut(BaseModel):
    id: int
    project_id: int
    source_meeting_id: int
    source_meeting_title: str
    resolved_meeting_id: Optional[int] = None
    question: str
    context: str
    resolution: Optional[str] = None
    status: str
    source_segment_ids: list[int] = Field(default_factory=list)
    source_quote: str
    verification_status: str
    created_at: datetime
    updated_at: datetime


class ProjectMemoryOut(BaseModel):
    project: ProjectOut
    confirmed_meetings: list[MeetingListItemOut]
    decisions: list[ProjectDecisionOut]
    tasks: list[ProjectTaskOut]
    open_questions: list[OpenQuestionOut]


# ============================================================
# Briefing & Context Snapshot Schemas
# ============================================================


class BriefingSection(BaseModel):
    key: str
    title: str
    content: str
    locked: bool = False
    user_edited: bool = False


class ContextSnapshotOut(BaseModel):
    included_meeting_ids: list[int] = Field(default_factory=list)
    active_decision_ids: list[int] = Field(default_factory=list)
    superseded_decision_ids: list[int] = Field(default_factory=list)
    task_ids: list[int] = Field(default_factory=list)
    question_ids: list[int] = Field(default_factory=list)
    include_raw_transcript: bool = False
    generated_at: str


class BriefingGenerateRequest(BaseModel):
    target_meeting_title: str = Field(..., min_length=1, max_length=255)
    target_topic: str = ""
    included_meeting_ids: Optional[list[int]] = None
    include_raw_transcript: bool = False


class BriefingSectionPatch(BaseModel):
    content: Optional[str] = None
    locked: Optional[bool] = None


class BriefingUpdateRequest(BaseModel):
    target_meeting_title: Optional[str] = None
    target_topic: Optional[str] = None
    sections: dict[str, BriefingSectionPatch] = Field(default_factory=dict)


class BriefingRegenerateRequest(BaseModel):
    target_meeting_title: Optional[str] = None
    target_topic: Optional[str] = None
    included_meeting_ids: Optional[list[int]] = None
    include_raw_transcript: Optional[bool] = None


class BriefingOut(BaseModel):
    id: int
    project_id: int
    target_meeting_title: str
    target_topic: str
    version: int
    status: str
    generation_mode: str
    sections: dict[str, BriefingSection]
    snapshot: ContextSnapshotOut
    created_at: datetime
    updated_at: datetime
    confirmed_at: Optional[datetime] = None
