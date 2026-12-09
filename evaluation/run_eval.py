"""Lightweight evaluation script measuring TeamFlow continuity and anti-hallucination metrics."""

import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import settings
from backend.database import Base
from backend.models import Project
from backend.schemas import BriefingGenerateRequest, CandidateUpdate, MeetingCreate
from backend.services.briefing_service import generate_briefing, serialize_briefing
from backend.services.meeting_service import (
    confirm_meeting_review,
    create_meeting_with_segments,
    serialize_meeting_detail,
    update_candidate,
)
from backend.services.memory_service import get_project_memory


def run_evaluation() -> dict[str, float]:
    settings.llm_mode = "mock"
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.db"
        engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)

        try:
            with SessionLocal() as db:
                project = Project(name="评测项目：支付网关连续性", current_stage="评测")
                db.add(project)
                db.commit()
                db.refresh(project)

                # Meeting 1
                m1 = create_meeting_with_segments(
                    db,
                    project.id,
                    MeetingCreate(
                        title="第 1 场基准会",
                        raw_transcript=(
                            "[00:01:00] 张三: 我们决定一期采用同步 HTTP 接口调用风控中心。\n"
                            "[00:02:10] 李四: 我来负责本周五前完成网关路由压测报告。\n"
                            "[00:03:00] 王五: 熔断阈值设定为 500ms 还是 800ms 需要压测后确认？"
                        ),
                    ),
                )
                d1 = serialize_meeting_detail(db, m1)
                for c in d1.candidates:
                    update_candidate(db, m1.id, c.id, CandidateUpdate(review_status="accepted"))
                confirm_meeting_review(db, m1.id)

                # Meeting 2 (supersedes decision + completes task)
                m2 = create_meeting_with_segments(
                    db,
                    project.id,
                    MeetingCreate(
                        title="第 2 场架构调整会",
                        meeting_type="continue_previous",
                        parent_meeting_id=m1.id,
                        raw_transcript=(
                            "[00:01:30] 张三: 压测显示同步 HTTP 阻塞严重，我们决定推翻旧方案，改为异步 Kafka 消息对接风控中心。\n"
                            "[00:02:45] 李四: 网关路由压测报告已经完成了。\n"
                            "[00:04:00] 王五: 我来负责下周二前完成 Kafka 消费者幂等性改造。"
                        ),
                    ),
                )
                d2 = serialize_meeting_detail(db, m2)
                for c in d2.candidates:
                    update_candidate(db, m2.id, c.id, CandidateUpdate(review_status="accepted"))
                confirm_meeting_review(db, m2.id)

                # Briefing for Meeting 3
                bf = generate_briefing(
                    db,
                    project.id,
                    BriefingGenerateRequest(
                        target_meeting_title="第 3 场上线评审",
                        target_topic="Kafka 幂等改造验收",
                    ),
                )
                bf_out = serialize_briefing(bf)
                memory = get_project_memory(db, project.id)

                all_cands = d1.candidates + d2.candidates
                verified_count = sum(1 for c in all_cands if c.verification_status == "verified")
                citation_validity_rate = verified_count / max(len(all_cands), 1)

                superseded_detected = any(
                    c.candidate_type == "decision" and c.action_type == "supersede" for c in d2.candidates
                )
                conflict_detection_acc = 1.0 if superseded_detected else 0.0

                completed_titles = [t.title for t in memory.tasks if t.status == "completed"]
                task_progress_text = bf_out.sections["task_progress"].content
                leaked_completed = any(f"[todo] {title}" in task_progress_text for title in completed_titles)
                completed_non_dup_rate = 0.0 if leaked_completed else 1.0

                return {
                    "total_candidates": float(len(all_cands)),
                    "citation_validity_rate": citation_validity_rate,
                    "conflict_detection_accuracy": conflict_detection_acc,
                    "completed_task_non_duplication_rate": completed_non_dup_rate,
                }
        finally:
            engine.dispose()


if __name__ == "__main__":
    metrics = run_evaluation()
    print("=== TeamFlow Continuity Evaluation ===")
    print(f"Total Extracted Candidates        : {int(metrics['total_candidates'])}")
    print(f"Citation Validity Rate            : {metrics['citation_validity_rate']:.1%}")
    print(f"Decision Conflict Detection Acc   : {metrics['conflict_detection_accuracy']:.1%}")
    print(f"Completed Task Non-Duplication    : {metrics['completed_task_non_duplication_rate']:.1%}")
