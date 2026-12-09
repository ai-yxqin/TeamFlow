"""Two-call LLM integration (OpenAI-compatible Live mode + Smart Grounded Mock mode)."""

import json
import re
from typing import Any

from openai import OpenAI

from backend.config import get_llm_mode, settings
from backend.schemas import (
    BriefingOutput,
    LLMDecisionCandidate,
    LLMQuestionCandidate,
    LLMTaskCandidate,
    MeetingAnalysisOutput,
)

# ============================================================
# Helper Utilities
# ============================================================


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _extract_tokens(text: str) -> set[str]:
    """Extract Chinese bigrams and alphanumeric words for lightweight similarity matching."""
    lower = text.lower()
    words = set(re.findall(r"[a-z0-9_\.\-]{2,}", lower))
    cn_runs = re.findall(r"[\u4e00-\u9fff]+", lower)
    bigrams: set[str] = set()
    for run in cn_runs:
        if len(run) == 1:
            bigrams.add(run)
        for i in range(len(run) - 1):
            bigrams.add(run[i : i + 2])
    return words | bigrams


def _overlap_score(a: str, b: str) -> float:
    ta = _extract_tokens(a)
    tb = _extract_tokens(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / min(len(ta), len(tb))


# ============================================================
# Live OpenAI-Compatible Client
# ============================================================


def _call_openai_json(system_prompt: str, user_prompt: str) -> str:
    client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
    response = client.chat.completions.create(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = response.choices[0].message.content or "{}"
    return _strip_code_fences(content)


def _live_analyze_meeting(
    meeting_title: str,
    segments: list[dict[str, Any]],
    active_decisions: list[dict[str, Any]],
    unfinished_tasks: list[dict[str, Any]],
    open_questions: list[dict[str, Any]],
) -> MeetingAnalysisOutput:
    schema_hint = json.dumps(MeetingAnalysisOutput.model_json_schema(), ensure_ascii=False, indent=2)
    system_prompt = (
        "你是 TeamFlow 的研发会议分析专家。你的任务是基于本次会议转写片段和项目当前有效记忆，"
        "完成：1）会议摘要与核心议题；2）提取新决策或识别对历史有效决策的推翻/替代（action_type='supersede' 并填入 supersedes_decision_id 和 conflict_reason）；"
        "3）提取新待办任务或识别历史未完成任务的进度/完成更新（action_type='update' 并填入 related_task_id 与最新 target_status）；"
        "4）提取新的未决问题或标记历史问题的解决（action_type='resolve'）。\n\n"
        "严格约束：\n"
        "- 每条决策、任务、问题必须标注真实存在的 source_segment_ids（整数列表，对应 [S编号]）和简短原文 source_quote；绝不允许编造不存在的编号。\n"
        "- ① 仅口头重申历史有效决策（current_active_decisions）、无实质方案增改时，严禁输出 AMEND/supersede 或重复决策；严禁将常规技术提醒、工程注意事项脑补为未决问题（open_questions），仅在存在明确未定方案或待确认阻塞项时才输出未决问题。\n"
        "- ② 当某条历史 OpenQuestion 被标记为已解决（action_type='resolve'）且会议中形成了明确拍板结论时，必须在 decisions 中同步生成一条 action_type='new' 的新决策（附带真实 source_segment_ids 与 source_quote）。\n"
        "- ③ 任务 owner 字段仅提取人名，必须去掉角色/职位括号（例如「李四（架构师）」仅保留「李四」）；严禁仅因负责人相同就将新任务用 action_type='update' 覆盖到旧任务的 related_task_id 上，仅当语义明确指向同一历史任务的状态变更时才允许使用 update。\n"
        "- 仅返回合法的 JSON 对象，必须严格符合以下 JSON Schema，不要输出任何额外解释：\n"
        f"{schema_hint}"
    )

    transcript_block = "\n".join(
        f"[S{seg['segment_index']}] ({seg['timestamp']}) {seg['speaker']}: {seg['content']}"
        for seg in segments
    )
    user_payload = {
        "meeting_title": meeting_title,
        "current_active_decisions": active_decisions,
        "current_unfinished_tasks": unfinished_tasks,
        "current_open_questions": open_questions,
        "transcript_segments": transcript_block,
    }
    raw_json = _call_openai_json(system_prompt, json.dumps(user_payload, ensure_ascii=False))
    return MeetingAnalysisOutput.model_validate_json(raw_json)


def _live_generate_briefing(
    project_name: str,
    target_meeting_title: str,
    target_topic: str,
    context_payload: dict[str, Any],
) -> BriefingOutput:
    schema_hint = json.dumps(BriefingOutput.model_json_schema(), ensure_ascii=False, indent=2)
    system_prompt = (
        "你是 TeamFlow 的项目连续性架构师。请根据传入的四层结构化项目记忆，"
        "生成结构清晰的会前简报（6 个必填板块）。\n"
        "严格约束：\n"
        "- 只能依据传入的真实项目记忆生成内容，绝不允许编造历史决策、任务或会议引用。\n"
        "- 如果某板块暂无历史数据，请明确写明「暂无相关历史记录（待本次会议补充/核实）」。\n"
        "- 仅返回符合以下 JSON Schema 的合法 JSON：\n"
        f"{schema_hint}"
    )
    user_payload = {
        "project_name": project_name,
        "target_meeting_title": target_meeting_title,
        "target_topic": target_topic,
        "four_layer_memory": context_payload,
    }
    raw_json = _call_openai_json(system_prompt, json.dumps(user_payload, ensure_ascii=False))
    return BriefingOutput.model_validate_json(raw_json)


# ============================================================
# Smart Grounded Mock Engine (Works with ANY user transcript)
# ============================================================

_DECISION_CUES = (
    "决定",
    "采用",
    "定下来",
    "拍板",
    "确认使用",
    "选择",
    "架构",
    "协议",
    "方案",
    "切换",
    "改用",
    "改为",
    "推翻",
    "替代",
    "废弃",
    "取消",
    "不再使用",
    "decide",
    "decision",
    "adopt",
    "replace",
    "switch",
)
_CONFLICT_CUES = (
    "推翻",
    "替代",
    "替换",
    "废弃",
    "放弃",
    "不再",
    "改用",
    "改为",
    "切换",
    "变更",
    "调整为",
    "换成",
    "否决",
    "取代",
    "replace",
    "supersede",
    "switch to",
    "instead of",
)
_TASK_CUES = (
    "负责",
    "跟进",
    "完成",
    "输出",
    "压测",
    "上线",
    "修复",
    "开发",
    "对接",
    "迁移",
    "整理",
    "编写",
    "联调",
    "验证",
    "下周",
    "本周",
    "周五",
    "周三",
    "周四",
    "周二",
    "周一",
    "明天",
    "之前",
    "todo",
    "action",
)
_TASK_DONE_CUES = ("已完成", "完成了", "搞定", "已上线", "已交付", "已关闭", "通过了", "done", "completed")
_TASK_BLOCKED_CUES = ("阻塞", "卡住", "等待", "卡在", "延期", "blocked")
_TASK_PROGRESS_CUES = ("正在", "进行中", "推进中", "已经开始", "in progress")
_QUESTION_CUES = ("？", "?", "待确认", "待定", "还没定", "不确定", "是否", "需评估", "需要确认", "风险", "怎么处理")
_RESOLVE_CUES = ("已确认", "明确了", "解决了", "结论是", "敲定了")

_DUE_RE = re.compile(r"(本周[一二三四五六日天]|下周[一二三四五六日天]|周[一二三四五六日天]|明天|月底|\d{1,2}月\d{1,2}日|\d{4}-\d{2}-\d{2})")


def _shorten(text: str, limit: int = 44) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def _extract_owner(segment: dict[str, Any]) -> str:
    content = segment["content"]
    m = re.search(r"(?:由|请|让|交给)\s*([\u4e00-\u9fffA-Za-z0-9_]{2,10}?)(?:负责|来|跟进|去|完成|处理)", content)
    if m:
        return m.group(1).strip()
    if any(w in content for w in ("我来", "我负责", "我去", "我这边")):
        return segment["speaker"]
    return segment["speaker"]


def _extract_due(text: str) -> str | None:
    m = _DUE_RE.search(text)
    return m.group(1) if m else None


def _mock_analyze_meeting(
    meeting_title: str,
    segments: list[dict[str, Any]],
    active_decisions: list[dict[str, Any]],
    unfinished_tasks: list[dict[str, Any]],
    open_questions: list[dict[str, Any]],
) -> MeetingAnalysisOutput:
    decisions: list[LLMDecisionCandidate] = []
    tasks: list[LLMTaskCandidate] = []
    questions: list[LLMQuestionCandidate] = []

    matched_decision_ids: set[int] = set()
    matched_task_ids: set[int] = set()
    matched_question_ids: set[int] = set()

    for seg in segments:
        idx = seg["segment_index"]
        text = seg["content"]
        speaker = seg["speaker"]

        # 1. Check updates on existing unfinished tasks first
        best_task = None
        best_task_score = 0.0
        for t in unfinished_tasks:
            if t["id"] in matched_task_ids:
                continue
            score = _overlap_score(text, f"{t['title']} {t.get('description', '')}")
            if score > best_task_score:
                best_task_score = score
                best_task = t

        has_done = any(c in text.lower() for c in _TASK_DONE_CUES)
        has_blocked = any(c in text.lower() for c in _TASK_BLOCKED_CUES)
        has_progress = any(c in text.lower() for c in _TASK_PROGRESS_CUES)

        if best_task and best_task_score >= 0.25 and (has_done or has_blocked or has_progress):
            target_status = "completed" if has_done else ("blocked" if has_blocked else "in_progress")
            matched_task_ids.add(best_task["id"])
            tasks.append(
                LLMTaskCandidate(
                    action_type="update",
                    related_task_id=best_task["id"],
                    title=best_task["title"],
                    description=f"[{speaker}] 同步最新进度：{text}",
                    owner=best_task.get("owner") or speaker,
                    due_date=best_task.get("due_date"),
                    target_status=target_status,
                    source_segment_ids=[idx],
                    source_quote=text,
                )
            )
            continue

        # 2. Check decision extraction & conflict detection against active decisions
        is_decision = any(c in text.lower() for c in _DECISION_CUES)
        has_conflict_cue = any(c in text.lower() for c in _CONFLICT_CUES)
        if is_decision or has_conflict_cue:
            best_dec = None
            best_dec_score = 0.0
            for d in active_decisions:
                if d["id"] in matched_decision_ids:
                    continue
                score = _overlap_score(text, f"{d['title']} {d['content']}")
                if score > best_dec_score:
                    best_dec_score = score
                    best_dec = d

            if best_dec and (best_dec_score >= 0.22 or (has_conflict_cue and best_dec_score >= 0.14)):
                matched_decision_ids.add(best_dec["id"])
                decisions.append(
                    LLMDecisionCandidate(
                        action_type="supersede",
                        title=_shorten(text, 36),
                        content=text,
                        supersedes_decision_id=best_dec["id"],
                        conflict_reason=f"检测到与当前有效决策「{best_dec['title']}」存在方案变更/替代关系",
                        source_segment_ids=[idx],
                        source_quote=text,
                    )
                )
            else:
                decisions.append(
                    LLMDecisionCandidate(
                        action_type="new",
                        title=_shorten(text, 36),
                        content=text,
                        source_segment_ids=[idx],
                        source_quote=text,
                    )
                )

        # 3. Check new tasks
        is_task = any(c in text.lower() for c in _TASK_CUES)
        if is_task and not has_done:
            # Avoid duplicating if it's purely a decision without action owner/deadline
            has_action_owner = bool(
                re.search(r"(?:负责|跟进|完成|输出|压测|上线|修复|开发|对接|迁移|编写|联调|我来|由|之前)", text)
            )
            if has_action_owner:
                tasks.append(
                    LLMTaskCandidate(
                        action_type="new",
                        title=_shorten(text, 38),
                        description=text,
                        owner=_extract_owner(seg),
                        due_date=_extract_due(text),
                        target_status="todo",
                        source_segment_ids=[idx],
                        source_quote=text,
                    )
                )

        # 4. Check open questions or resolutions
        if any(c in text.lower() for c in _QUESTION_CUES):
            best_q = None
            best_q_score = 0.0
            for q in open_questions:
                if q["id"] in matched_question_ids:
                    continue
                score = _overlap_score(text, f"{q['question']} {q.get('context', '')}")
                if score > best_q_score:
                    best_q_score = score
                    best_q = q

            if best_q and best_q_score >= 0.25 and any(c in text.lower() for c in _RESOLVE_CUES):
                matched_question_ids.add(best_q["id"])
                questions.append(
                    LLMQuestionCandidate(
                        action_type="resolve",
                        related_question_id=best_q["id"],
                        question=best_q["question"],
                        context=text,
                        resolution=text,
                        source_segment_ids=[idx],
                        source_quote=text,
                    )
                )
            else:
                questions.append(
                    LLMQuestionCandidate(
                        action_type="new",
                        question=_shorten(text, 44),
                        context=f"[{speaker}] 提出待确认事项：{text}",
                        source_segment_ids=[idx],
                        source_quote=text,
                    )
                )

    # Guarantee at least one grounded summary/topic even for short transcripts
    speakers = list(dict.fromkeys(seg["speaker"] for seg in segments))
    first_quotes = "；".join(_shorten(s["content"], 32) for s in segments[:3])
    summary = (
        f"本次「{meeting_title}」共有 {len(speakers)} 位参会人（{'、'.join(speakers[:5])}），"
        f"围绕 {first_quotes} 等核心议题展开讨论。"
        f"共提取出 {len(decisions)} 项决策候选（含 {sum(1 for d in decisions if d.action_type == 'supersede')} 项历史冲突）、"
        f"{len(tasks)} 项任务动态、{len(questions)} 项待决问题（Mock 规则引擎解析）。"
    )
    key_topics = []
    for d in decisions[:3]:
        key_topics.append(d.title)
    if not key_topics and segments:
        key_topics.append(_shorten(segments[0]["content"], 28))

    return MeetingAnalysisOutput(
        summary=summary,
        key_topics=key_topics,
        decisions=decisions,
        tasks=tasks,
        open_questions=questions,
    )


def _mock_generate_briefing(
    project_name: str,
    target_meeting_title: str,
    target_topic: str,
    context_payload: dict[str, Any],
) -> BriefingOutput:
    meetings = context_payload.get("meetings", [])
    active_decisions = context_payload.get("active_decisions", [])
    superseded_decisions = context_payload.get("superseded_decisions", [])
    unfinished_tasks = context_payload.get("unfinished_tasks", [])
    completed_tasks = context_payload.get("completed_tasks", [])
    open_questions = context_payload.get("open_questions", [])

    # 1. Background & Recap
    if meetings:
        recap_lines = [f"项目「{project_name}」已完成 {len(meetings)} 场正式确认的会议。"]
        for m in meetings[-2:]:
            recap_lines.append(f"- 第 {m['sequence_num']} 场《{m['title']}》：{m.get('summary') or '暂无摘要'}")
        background_recap = "\n".join(recap_lines)
    else:
        background_recap = f"项目「{project_name}」暂无已确认的历史会议记录，本次「{target_meeting_title}」将作为起始基准会议。"

    # 2. Active Decisions (+ recent superseded note)
    dec_lines: list[str] = []
    if active_decisions:
        for d in active_decisions:
            dec_lines.append(
                f"- [有效 v{d['version']}] {d['title']}：{d['content']}（来源：第 {d['source_meeting_seq']} 场 #S{','.join(map(str, d['source_segment_ids'])) or '?'}）"
            )
    else:
        dec_lines.append("- 当前暂无已确认的有效技术决策。")
    if superseded_decisions:
        dec_lines.append("\n已替代/废弃的历史决策（仅供背景参考，不再作为当前执行依据）：")
        for sd in superseded_decisions:
            dec_lines.append(f"- [已替代 v{sd['version']}] {sd['title']}（已被决策 #{sd.get('superseded_by_decision_id')} 替代）")
    active_decisions_text = "\n".join(dec_lines)

    # 3. Task Progress (completed tasks excluded from pending action items)
    task_lines: list[str] = []
    if unfinished_tasks:
        task_lines.append("当前仍需推进的未完成任务：")
        for t in unfinished_tasks:
            due_str = f" | 截止：{t['due_date']}" if t.get("due_date") else ""
            task_lines.append(f"- [{t['status']}] {t['title']}（负责人：{t.get('owner') or '待认领'}{due_str}）")
    else:
        task_lines.append("- 当前无未完成待办任务。")
    if completed_tasks:
        task_lines.append(f"\n（已过滤 {len(completed_tasks)} 项已完成任务，避免重复列为待办）")
    task_progress_text = "\n".join(task_lines)

    # 4. Open Questions
    if open_questions:
        q_lines = [
            f"- [待解决] {q['question']}（提出自第 {q['source_meeting_seq']} 场：{q.get('context') or ''}）"
            for q in open_questions
        ]
        open_questions_text = "\n".join(q_lines)
    else:
        open_questions_text = "- 暂无遗留未决问题。"

    # 5. Recommended Agenda
    agenda_lines = [f"围绕「{target_topic or target_meeting_title}」建议议程："]
    step = 1
    if open_questions:
        agenda_lines.append(f"{step}. 优先对齐 {len(open_questions)} 项历史遗留未决问题并拍板结论")
        step += 1
    if unfinished_tasks:
        blocked = [t for t in unfinished_tasks if t["status"] == "blocked"]
        if blocked:
            agenda_lines.append(f"{step}. 解除阻塞任务风险：{blocked[0]['title']}")
            step += 1
        agenda_lines.append(f"{step}. 同步 {len(unfinished_tasks)} 项进行中/待办任务的最新进展")
        step += 1
    agenda_lines.append(f"{step}. 讨论本次核心议题：{target_topic or target_meeting_title}，确认新增决策与责任人")
    recommended_agenda_text = "\n".join(agenda_lines)

    # 6. Sources
    src_lines: list[str] = []
    for m in meetings:
        src_lines.append(f"- 会议 #{m['sequence_num']}《{m['title']}》（ID: {m['id']}，状态：{m['status']}）")
    for d in active_decisions:
        src_lines.append(
            f"- 决策 #{d['id']}《{d['title']}》引用段落：第 {d['source_meeting_seq']} 场 {d['source_segment_ids']} 原文「{_shorten(d.get('source_quote', ''), 36)}」"
        )
    if not src_lines:
        src_lines.append("- 暂无历史引用来源（待首次会议确认后自动建立溯源链）。")
    sources_text = "\n".join(src_lines)

    return BriefingOutput(
        background_recap=background_recap,
        active_decisions=active_decisions_text,
        task_progress=task_progress_text,
        open_questions=open_questions_text,
        recommended_agenda=recommended_agenda_text,
        sources=sources_text,
    )


# ============================================================
# Public Entry Points (2 Core LLM Calls)
# ============================================================


def analyze_meeting_with_llm(
    meeting_title: str,
    segments: list[dict[str, Any]],
    active_decisions: list[dict[str, Any]],
    unfinished_tasks: list[dict[str, Any]],
    open_questions: list[dict[str, Any]],
) -> tuple[MeetingAnalysisOutput, str]:
    """Run Call 1 (single structured output call or mock fallback). Returns (output, mode_used)."""
    mode = get_llm_mode()
    if mode == "live":
        output = _live_analyze_meeting(
            meeting_title=meeting_title,
            segments=segments,
            active_decisions=active_decisions,
            unfinished_tasks=unfinished_tasks,
            open_questions=open_questions,
        )
        return output, "live"

    output = _mock_analyze_meeting(
        meeting_title=meeting_title,
        segments=segments,
        active_decisions=active_decisions,
        unfinished_tasks=unfinished_tasks,
        open_questions=open_questions,
    )
    return output, "mock"


def generate_briefing_with_llm(
    project_name: str,
    target_meeting_title: str,
    target_topic: str,
    context_payload: dict[str, Any],
) -> tuple[BriefingOutput, str]:
    """Run Call 2 (single briefing generation call or mock fallback). Returns (output, mode_used)."""
    mode = get_llm_mode()
    if mode == "live":
        output = _live_generate_briefing(
            project_name=project_name,
            target_meeting_title=target_meeting_title,
            target_topic=target_topic,
            context_payload=context_payload,
        )
        return output, "live"

    output = _mock_generate_briefing(
        project_name=project_name,
        target_meeting_title=target_meeting_title,
        target_topic=target_topic,
        context_payload=context_payload,
    )
    return output, "mock"
