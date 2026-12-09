"""End-to-end verification tests for TeamFlow MVP."""

from backend.config import settings
from backend.models import TranscriptSegment
from backend.services.meeting_service import verify_segment_citations


def test_seeded_empty_project_shell(client):
    resp = client.get("/api/projects")
    assert resp.status_code == 200
    projects = resp.json()
    assert len(projects) == 1
    p = projects[0]
    assert p["name"] == "支付网关 V2.0 架构重构"
    assert p["meeting_count"] == 0
    assert p["active_decision_count"] == 0
    assert p["open_task_count"] == 0
    assert p["open_question_count"] == 0


def test_full_three_meeting_continuity_flow(client):
    project_id = client.get("/api/projects").json()[0]["id"]

    # 1. Import Meeting 1 (Baseline)
    m1_transcript = (
        "[00:01:10] 张三: 大家讨论一下网关与风控系统的调用协议，我们决定第一阶段采用同步 HTTP REST 调用。\n"
        "[00:03:20] 李四: 我来负责本周五前完成风控网关压测脚本编写并输出基线报告。\n"
        "[00:05:00] 王五: 目前还不确定跨境渠道的手续费汇率缓存刷新周期，需要后续确认？"
    )
    m1_resp = client.post(
        f"/api/projects/{project_id}/meetings",
        json={
            "title": "第 1 场：支付网关 V2.0 方案启动会",
            "meeting_type": "new_meeting",
            "raw_transcript": m1_transcript,
            "auto_analyze": True,
        },
    )
    assert m1_resp.status_code == 201
    m1 = m1_resp.json()
    assert m1["status"] == "analyzed"
    assert len(m1["segments"]) == 3
    assert len(m1["candidates"]) >= 3
    assert all(c["verification_status"] == "verified" for c in m1["candidates"])

    # Unconfirmed meeting MUST NOT leak into formal Project Memory
    mem_before = client.get(f"/api/projects/{project_id}/memory").json()
    assert len(mem_before["decisions"]) == 0
    assert len(mem_before["tasks"]) == 0

    # Accept all candidates and confirm Meeting 1
    for c in m1["candidates"]:
        patch_resp = client.patch(
            f"/api/meetings/{m1['id']}/candidates/{c['id']}",
            json={"review_status": "accepted"},
        )
        assert patch_resp.status_code == 200

    confirm1 = client.post(f"/api/meetings/{m1['id']}/confirm", json={})
    assert confirm1.status_code == 200
    assert confirm1.json()["decisions_created"] >= 1
    assert confirm1.json()["tasks_created"] >= 1

    mem_after_1 = client.get(f"/api/projects/{project_id}/memory").json()
    assert any(d["status"] == "active" and d["version"] == 1 for d in mem_after_1["decisions"])
    assert any(t["status"] == "todo" for t in mem_after_1["tasks"])
    original_m1_task = mem_after_1["tasks"][0]
    original_m1_task_title = original_m1_task["title"]

    # 2. Import Meeting 2 (Supersedes HTTP decision & completes stress test task)
    m2_transcript = (
        "[00:02:00] 张三: 根据压测结果，同步 HTTP 延迟过高，我们决定推翻旧方案，改用异步 Kafka 消息队列对接风控系统。\n"
        "[00:04:15] 李四: 风控网关压测脚本编写并输出基线报告已经完成了，P99 指标已归档。\n"
        "[00:06:10] 王五: 我来负责下周三前完成 Kafka 死信队列重试机制开发。"
    )
    m2_resp = client.post(
        f"/api/projects/{project_id}/meetings",
        json={
            "title": "第 2 场：压测复盘与异步化改造",
            "meeting_type": "continue_previous",
            "parent_meeting_id": m1["id"],
            "raw_transcript": m2_transcript,
            "auto_analyze": True,
        },
    )
    assert m2_resp.status_code == 201
    m2 = m2_resp.json()

    supersede_cands = [
        c for c in m2["candidates"] if c["candidate_type"] == "decision" and c["action_type"] == "supersede"
    ]
    assert len(supersede_cands) >= 1, "Expected conflict/supersede detection against Meeting 1 HTTP decision"

    update_task_cands = [
        c
        for c in m2["candidates"]
        if c["candidate_type"] == "task" and c["action_type"] == "update" and c["target_status"] == "completed"
    ]
    assert len(update_task_cands) >= 1, "Expected completion detection for Meeting 1 task"

    # Simulate candidate title tampering on UPDATE_STATUS; confirm must preserve original task title
    client.patch(
        f"/api/meetings/{m2['id']}/candidates/{update_task_cands[0]['id']}",
        json={"title": "被大模型篡改后的任务标题"},
    )

    for c in m2["candidates"]:
        client.patch(f"/api/meetings/{m2['id']}/candidates/{c['id']}", json={"review_status": "accepted"})
    confirm2 = client.post(f"/api/meetings/{m2['id']}/confirm", json={})
    assert confirm2.status_code == 200
    assert confirm2.json()["decisions_superseded"] >= 1
    assert confirm2.json()["tasks_updated"] >= 1

    mem_after_2 = client.get(f"/api/projects/{project_id}/memory").json()
    superseded_list = [d for d in mem_after_2["decisions"] if d["status"] == "superseded"]
    active_list = [d for d in mem_after_2["decisions"] if d["status"] == "active"]
    assert len(superseded_list) >= 1
    assert any(d["version"] == 2 and "Kafka" in d["content"] for d in active_list)
    completed_tasks = [t for t in mem_after_2["tasks"] if t["status"] == "completed"]
    assert len(completed_tasks) >= 1
    assert any(t["id"] == original_m1_task["id"] and t["title"] == original_m1_task_title for t in completed_tasks)

    # 3. Generate Pre-meeting Briefing for Meeting 3
    bf_resp = client.post(
        f"/api/projects/{project_id}/briefings/generate",
        json={
            "target_meeting_title": "第 3 场：Kafka 上线前灰度评审",
            "target_topic": "验证异步风控链路与灰度切流",
            "include_raw_transcript": False,
        },
    )
    assert bf_resp.status_code == 201
    bf = bf_resp.json()
    assert bf["version"] == 1
    assert "Kafka" in bf["sections"]["active_decisions"]["content"]
    assert "v2" in bf["sections"]["active_decisions"]["content"]
    # Completed task must NOT be listed as pending action item in task_progress
    task_sec = bf["sections"]["task_progress"]["content"]
    assert "死信队列" in task_sec
    assert "[todo] 我来负责本周五前完成风控网关压测脚本" not in task_sec


def test_anti_hallucination_citation_verification():
    seg1 = TranscriptSegment(meeting_id=1, segment_index=1, speaker="张三", timestamp="00:00:10", content="真实内容")
    valid_ids, quote, status = verify_segment_citations([99, 100], {1}, {1: seg1}, "编造引用")
    assert valid_ids == []
    assert status == "unverified"

    valid_ids2, quote2, status2 = verify_segment_citations([1, 99], {1}, {1: seg1}, "")
    assert valid_ids2 == [1]
    assert quote2 == "真实内容"
    assert status2 == "verified"


def test_briefing_edit_and_lock_preservation_on_regenerate(client):
    project_id = client.get("/api/projects").json()[0]["id"]
    bf = client.post(
        f"/api/projects/{project_id}/briefings/generate",
        json={"target_meeting_title": "第 1 场启动会", "target_topic": "架构对齐"},
    ).json()

    custom_agenda = "1. 人工定制议程：重点核对 SLA 指标\n2. 确定压测负责人"
    patched = client.patch(
        f"/api/briefings/{bf['id']}",
        json={
            "sections": {
                "recommended_agenda": {"content": custom_agenda, "locked": True},
            }
        },
    ).json()
    assert patched["sections"]["recommended_agenda"]["locked"] is True
    assert patched["sections"]["recommended_agenda"]["user_edited"] is True

    regen = client.post(
        f"/api/briefings/{bf['id']}/regenerate",
        json={"target_topic": "全新议题"},
    ).json()
    assert regen["version"] == 2
    assert regen["sections"]["recommended_agenda"]["content"] == custom_agenda
    assert regen["sections"]["recommended_agenda"]["locked"] is True

    confirmed = client.post(f"/api/briefings/{bf['id']}/confirm").json()
    assert confirmed["status"] == "confirmed"


def test_cross_project_isolation(client):
    p1_id = client.get("/api/projects").json()[0]["id"]
    p2 = client.post(
        "/api/projects",
        json={"name": "独立测试项目 B", "description": "隔离验证", "current_stage": "立项"},
    ).json()

    m1 = client.post(
        f"/api/projects/{p1_id}/meetings",
        json={
            "title": "项目 A 会议",
            "raw_transcript": "[00:01:00] 张三: 我们决定采用 Redis 分布式锁。",
            "auto_analyze": True,
        },
    ).json()
    for c in m1["candidates"]:
        client.patch(f"/api/meetings/{m1['id']}/candidates/{c['id']}", json={"review_status": "accepted"})
    client.post(f"/api/meetings/{m1['id']}/confirm", json={})

    mem_p2 = client.get(f"/api/projects/{p2['id']}/memory").json()
    assert len(mem_p2["decisions"]) == 0
    assert len(mem_p2["tasks"]) == 0
    assert len(mem_p2["confirmed_meetings"]) == 0


def test_multipart_file_upload_txt_and_md(client):
    project_id = client.get("/api/projects").json()[0]["id"]
    md_content = "# 会议记录\n- [00:01:00] 李四: 我们决定使用 FastAPI 作为后端框架。\n".encode("utf-8")
    resp = client.post(
        f"/api/projects/{project_id}/meetings/upload",
        data={"title": "上传测试会议", "meeting_type": "new_meeting", "auto_analyze": "true"},
        files={"file": ("meeting_note.md", md_content, "text/markdown")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["segments"]) == 1
    assert data["segments"][0]["speaker"] == "李四"

    bad_resp = client.post(
        f"/api/projects/{project_id}/meetings/upload",
        data={"title": "非法格式", "meeting_type": "new_meeting"},
        files={"file": ("bad.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert bad_resp.status_code == 400


def test_mock_and_live_mode_toggle(client):
    mode0 = client.get("/api/system/mode").json()
    assert mode0["mode"] == "mock"

    settings.llm_api_key = ""
    fail_resp = client.post("/api/system/mode", json={"mode": "live"})
    assert fail_resp.status_code == 400

    settings.llm_api_key = "demo-valid-test-key"
    ok_resp = client.post("/api/system/mode", json={"mode": "live"})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["mode"] == "live"

    back_resp = client.post("/api/system/mode", json={"mode": "mock"})
    assert back_resp.status_code == 200
    assert back_resp.json()["mode"] == "mock"



def test_reopen_confirmed_meeting_rollback(client):
    project_id = client.get("/api/projects").json()[0]["id"]

    # Meeting 1
    m1 = client.post(
        f"/api/projects/{project_id}/meetings",
        json={
            "title": "第 1 场：初始方案",
            "raw_transcript": (
                "[00:01:00] 张三: 我们决定第一阶段采用同步 HTTP 接口调用风控。\n"
                "[00:02:00] 李四: 我来负责本周五前完成风控压测脚本编写。"
            ),
            "auto_analyze": True,
        },
    ).json()
    for c in m1["candidates"]:
        client.patch(f"/api/meetings/{m1['id']}/candidates/{c['id']}", json={"review_status": "accepted"})
    assert client.post(f"/api/meetings/{m1['id']}/confirm", json={}).status_code == 200

    # Meeting 2 supersedes decision & completes task
    m2 = client.post(
        f"/api/projects/{project_id}/meetings",
        json={
            "title": "第 2 场：方案变更",
            "meeting_type": "continue_previous",
            "parent_meeting_id": m1["id"],
            "raw_transcript": (
                "[00:01:30] 张三: 我们决定推翻旧方案，改用异步 Kafka 队列调用风控。\n"
                "[00:02:30] 李四: 风控压测脚本编写已经完成了。\n"
                "[00:03:00] 王五: 我来负责下周三前完成 Kafka 幂等改造。"
            ),
            "auto_analyze": True,
        },
    ).json()
    for c in m2["candidates"]:
        client.patch(f"/api/meetings/{m2['id']}/candidates/{c['id']}", json={"review_status": "accepted"})
    assert client.post(f"/api/meetings/{m2['id']}/confirm", json={}).status_code == 200

    # Reopening Meeting 1 while Meeting 2 is confirmed must fail
    fail_m1 = client.post(f"/api/meetings/{m1['id']}/reopen")
    assert fail_m1.status_code == 400

    # Reopen Meeting 2
    reopen_m2 = client.post(f"/api/meetings/{m2['id']}/reopen")
    assert reopen_m2.status_code == 200
    m2_reopened = reopen_m2.json()
    assert m2_reopened["status"] == "analyzed"
    assert len(m2_reopened["candidates"]) == len(m2["candidates"])

    # Verify rollback on formal Project Memory
    mem = client.get(f"/api/projects/{project_id}/memory").json()
    assert len(mem["confirmed_meetings"]) == 1
    assert len(mem["decisions"]) == 1
    assert mem["decisions"][0]["status"] == "active"
    assert mem["decisions"][0]["superseded_by_decision_id"] is None
    assert len(mem["tasks"]) == 1
    assert mem["tasks"][0]["status"] == "todo"

    # Re-confirm Meeting 2 cleanly
    reconfirm_m2 = client.post(f"/api/meetings/{m2['id']}/confirm", json={})
    assert reconfirm_m2.status_code == 200
    assert reconfirm_m2.json()["decisions_superseded"] >= 1
