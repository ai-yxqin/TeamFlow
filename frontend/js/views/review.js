/**
 * Page 1: 会议导入与会后审核台 (Human-in-the-loop)
 */

import { api } from "../api.js";
import { closeModal, esc, MEETING_STATUS_BADGE, openModal, showToast, TASK_STATUS_LABEL } from "../utils.js";

const TYPE_LABEL = {
  decision: "决策",
  task: "任务",
  question: "未决问题",
};

const ACTION_LABEL = {
  new: "新增",
  supersede: "疑似冲突 · 替代旧决策",
  update: "历史任务进度更新",
  resolve: "解决历史问题",
};

export async function renderReviewPage(container, state, callbacks) {
  const projectId = state.currentProjectId;
  if (!projectId) {
    container.innerHTML = `<div class="empty-state"><h3>暂无项目</h3><p>请先创建一个项目。</p></div>`;
    return;
  }

  let meetings = [];
  try {
    meetings = await api.listMeetings(projectId);
  } catch (err) {
    container.innerHTML = `<div class="empty-state"><h3>加载会议列表失败</h3><p>${esc(err.message)}</p></div>`;
    return;
  }

  if (meetings.length > 0 && (!state.currentMeetingId || !meetings.some((m) => m.id === state.currentMeetingId))) {
    state.currentMeetingId = meetings[meetings.length - 1].id;
  }

  let detail = null;
  if (state.currentMeetingId) {
    try {
      detail = await api.getMeeting(state.currentMeetingId);
    } catch {
      detail = null;
    }
  }

  const filterType = state.reviewFilter || "all";

  container.innerHTML = `
    <div class="toolbar">
      <div class="meeting-pills">
        ${
          meetings.length === 0
            ? `<span style="color:var(--text-muted);font-size:13px;">当前项目暂无会议记录，请导入第 1 场会议转写稿开始闭环。</span>`
            : meetings
                .map((m) => {
                  const badge = MEETING_STATUS_BADGE[m.status] || { text: m.status, cls: "badge-neutral" };
                  const activeCls = detail && detail.id === m.id ? "active" : "";
                  return `
                    <button class="meeting-pill ${activeCls}" data-meeting-id="${m.id}">
                      <span>#${m.sequence_num} ${esc(m.title)}</span>
                      <span class="badge ${badge.cls}">${badge.text}</span>
                    </button>
                  `;
                })
                .join("")
        }
      </div>
      <div style="display:flex;gap:8px;">
        <button id="btn-open-import" class="btn btn-primary">+ 新建会议 / 导入转写稿</button>
      </div>
    </div>
    <div id="review-workspace"></div>
  `;

  container.querySelectorAll(".meeting-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.currentMeetingId = Number(btn.dataset.meetingId);
      state.editingCandidateId = null;
      renderReviewPage(container, state, callbacks);
    });
  });

  document.getElementById("btn-open-import").addEventListener("click", () => {
    openImportModal(projectId, meetings, async (createdMeeting) => {
      state.currentMeetingId = createdMeeting.id;
      state.editingCandidateId = null;
      await callbacks.refreshProjects();
      renderReviewPage(container, state, callbacks);
    });
  });

  const workspace = document.getElementById("review-workspace");
  if (!detail) {
    workspace.innerHTML = `
      <div class="empty-state">
        <h3>准备就绪：导入您的第 1 场会议转写稿</h3>
        <p style="max-width:560px;margin:0 auto 16px;">
          支持直接粘贴会议转写文本，或上传 <code>.txt</code> / <code>.md</code> 文件。系统将执行单次结构化分析，自动识别决策、历史冲突、任务与未决问题，并附带原文时间戳溯源。
        </p>
        <button id="btn-empty-import" class="btn btn-primary">+ 新建会议 / 导入转写稿</button>
      </div>
    `;
    document.getElementById("btn-empty-import").addEventListener("click", () => {
      document.getElementById("btn-open-import").click();
    });
    return;
  }

  const isLatestConfirmed =
    detail.status === "confirmed" &&
    !meetings.some((m) => m.status === "confirmed" && m.sequence_num > detail.sequence_num);
  renderSplitWorkspace(workspace, detail, filterType, state, container, callbacks, isLatestConfirmed);
}

function renderSplitWorkspace(workspace, detail, filterType, state, rootContainer, callbacks, isLatestConfirmed = false) {
  const isConfirmed = detail.status === "confirmed";
  const allCandidates = detail.candidates || [];
  const conflictCount = allCandidates.filter((c) => c.action_type === "supersede").length;
  const acceptedCount = allCandidates.filter((c) => c.review_status === "accepted").length;
  const pendingCount = allCandidates.filter((c) => c.review_status === "pending").length;
  const nonConflictPendingCount = allCandidates.filter(
    (c) => c.review_status === "pending" && c.action_type !== "supersede"
  ).length;
  const conflictPendingCount = allCandidates.filter(
    (c) => c.review_status === "pending" && c.action_type === "supersede"
  ).length;

  const filtered = allCandidates.filter((c) => {
    if (filterType === "all") return true;
    if (filterType === "conflict") return c.action_type === "supersede";
    return c.candidate_type === filterType;
  });

  workspace.innerHTML = `
    <div class="split-workspace">
      <!-- Left: AI Extraction & HITL Review -->
      <div>
        <div class="card" style="margin-bottom:14px;">
          <div class="card-header">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <h2 class="card-title">会议摘要与提取审核</h2>
              ${detail.analysis_mode ? `<span class="badge badge-neutral">引擎: ${detail.analysis_mode === "live" ? "Live LLM" : "Smart Mock"}</span>` : ""}
              ${conflictCount > 0 ? `<span class="badge badge-danger">发现 ${conflictCount} 项决策冲突</span>` : ""}
            </div>
            <div style="display:flex;gap:8px;align-items:center;">
              ${
                !isConfirmed
                  ? `<button id="btn-reanalyze" class="btn btn-sm">重新 AI 分析</button>`
                  : `<span class="badge badge-success">已确认入库</span>${
                      isLatestConfirmed
                        ? `<button id="btn-reopen-meeting" class="btn btn-sm btn-danger-ghost">撤回入库并重新审核</button>`
                        : ""
                    }`
              }
            </div>
          </div>
          <div class="card-body">
            <label class="form-label" for="meeting-summary-input">AI 会议摘要（入库前可人工微调）</label>
            <textarea id="meeting-summary-input" class="textarea-control" rows="3" ${isConfirmed ? "readonly" : ""}>${esc(detail.summary || "")}</textarea>
            ${
              detail.key_topics && detail.key_topics.length > 0
                ? `<div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;">
                    ${detail.key_topics.map((t) => `<span class="badge badge-primary">${esc(t)}</span>`).join("")}
                   </div>`
                : ""
            }
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button class="btn btn-sm ${filterType === "all" ? "btn-primary" : ""}" data-filter="all">全部 (${allCandidates.length})</button>
              <button class="btn btn-sm ${filterType === "conflict" ? "btn-primary" : ""}" data-filter="conflict">冲突 (${conflictCount})</button>
              <button class="btn btn-sm ${filterType === "decision" ? "btn-primary" : ""}" data-filter="decision">决策</button>
              <button class="btn btn-sm ${filterType === "task" ? "btn-primary" : ""}" data-filter="task">任务</button>
              <button class="btn btn-sm ${filterType === "question" ? "btn-primary" : ""}" data-filter="question">问题</button>
            </div>
            ${
              !isConfirmed && nonConflictPendingCount > 0
                ? `<button id="btn-accept-all-pending" class="btn btn-sm" title="自动跳过高危决策冲突卡片，冲突项需人工逐条确认">一键采纳常规项 (${nonConflictPendingCount})</button>`
                : ""
            }
          </div>
          <div class="card-body pane-scroll">
            ${
              filtered.length === 0
                ? `<div style="text-align:center;color:var(--text-muted);padding:24px;">当前筛选下暂无候选项。</div>`
                : `<div class="candidate-list">${filtered.map((c) => renderCandidateCard(c, state.editingCandidateId === c.id, isConfirmed)).join("")}</div>`
            }
          </div>
        </div>

        <div class="confirm-bar">
          <div style="font-size:13px;color:var(--text-secondary);">
            已采纳 <strong style="color:var(--success);">${acceptedCount}</strong> 项 · 待审 <strong>${pendingCount}</strong> 项
            <span style="color:var(--text-muted);margin-left:6px;">（仅“已采纳”项会写入正式项目记忆）</span>
          </div>
          <div style="display:flex;gap:8px;">
            ${
              isConfirmed
                ? `<button id="btn-goto-memory" class="btn btn-primary">查看项目记忆看板 →</button>`
                : `<button id="btn-confirm-memory" class="btn btn-success" ${acceptedCount === 0 ? "title='请至少采纳 1 项候选内容'" : ""}>确认入库到项目记忆 (${acceptedCount})</button>`
            }
          </div>
        </div>
      </div>

      <!-- Right: Timestamped Transcript Viewer -->
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">原始转写与时间戳定位</h2>
          <span style="font-size:12px;color:var(--text-muted);">共 ${(detail.segments || []).length} 段 · 点击左侧引用自动定位</span>
        </div>
        <div class="card-body pane-scroll" id="transcript-scroll-pane">
          <div class="transcript-list">
            ${(detail.segments || [])
              .map(
                (seg) => `
              <div class="segment-row" id="seg-row-${seg.segment_index}" data-seg-idx="${seg.segment_index}">
                <div class="segment-meta">
                  <span class="seg-id">[S${seg.segment_index}]</span>
                  <span class="seg-time">${esc(seg.timestamp)}</span>
                  <span class="seg-speaker">${esc(seg.speaker)}</span>
                </div>
                <p class="seg-text">${esc(seg.content)}</p>
              </div>
            `
              )
              .join("")}
          </div>
        </div>
      </div>
    </div>
  `;

  // Filter buttons
  workspace.querySelectorAll("[data-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.reviewFilter = btn.dataset.filter;
      renderSplitWorkspace(workspace, detail, state.reviewFilter, state, rootContainer, callbacks, isLatestConfirmed);
    });
  });

  // Reopen confirmed meeting button
  const reopenBtn = document.getElementById("btn-reopen-meeting");
  if (reopenBtn) {
    reopenBtn.addEventListener("click", async () => {
      if (!window.confirm("确认撤回本场会议的入库记录？本场写入项目记忆的决策/任务变更将被回滚，你可以重新调整采纳项后再次入库。")) {
        return;
      }
      reopenBtn.disabled = true;
      reopenBtn.textContent = "撤回中...";
      try {
        await api.reopenMeeting(detail.id);
        showToast("已撤回入库，可重新调整采纳项并再次入库", "success");
        await callbacks.refreshProjects();
        renderReviewPage(rootContainer, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
        reopenBtn.disabled = false;
        reopenBtn.textContent = "撤回入库并重新审核";
      }
    });
  }

  // Re-analyze button
  const reanalyzeBtn = document.getElementById("btn-reanalyze");
  if (reanalyzeBtn) {
    reanalyzeBtn.addEventListener("click", async () => {
      reanalyzeBtn.disabled = true;
      reanalyzeBtn.textContent = "分析中...";
      try {
        await api.analyzeMeeting(detail.id);
        showToast("已完成新一轮 AI 结构化提取", "success");
        renderReviewPage(rootContainer, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
        reanalyzeBtn.disabled = false;
        reanalyzeBtn.textContent = "重新 AI 分析";
      }
    });
  }

  // Accept all pending
  const acceptAllBtn = document.getElementById("btn-accept-all-pending");
  if (acceptAllBtn) {
    acceptAllBtn.addEventListener("click", async () => {
      acceptAllBtn.disabled = true;
      try {
        const pendings = allCandidates.filter(
          (c) => c.review_status === "pending" && c.action_type !== "supersede"
        );
        await Promise.all(pendings.map((c) => api.updateCandidate(detail.id, c.id, { review_status: "accepted" })));
        const msg =
          conflictPendingCount > 0
            ? `已一键采纳 ${pendings.length} 项常规候选（${conflictPendingCount} 项高危冲突已保留待人工核实）`
            : `已一键采纳 ${pendings.length} 项常规候选`;
        showToast(msg, "success");
        renderReviewPage(rootContainer, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
        acceptAllBtn.disabled = false;
      }
    });
  }

  // Confirm to Project Memory
  const confirmBtn = document.getElementById("btn-confirm-memory");
  if (confirmBtn) {
    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      confirmBtn.textContent = "入库中...";
      try {
        const summaryVal = document.getElementById("meeting-summary-input").value;
        const res = await api.confirmMeeting(detail.id, { summary: summaryVal });
        showToast(
          `入库成功！新增决策 ${res.decisions_created}（替代 ${res.decisions_superseded}），新增任务 ${res.tasks_created}（更新 ${res.tasks_updated}）`,
          "success"
        );
        await callbacks.refreshProjects();
        renderReviewPage(rootContainer, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
        confirmBtn.disabled = false;
        confirmBtn.textContent = `确认入库到项目记忆 (${acceptedCount})`;
      }
    });
  }

  const gotoMemBtn = document.getElementById("btn-goto-memory");
  if (gotoMemBtn) {
    gotoMemBtn.addEventListener("click", () => callbacks.switchTab("memory"));
  }

  // Citation & card highlight click
  workspace.querySelectorAll(".citation-link, .candidate-card").forEach((el) => {
    el.addEventListener("click", (e) => {
      // Ignore clicks on action buttons/inputs inside card
      if (e.target.closest("button:not(.citation-link), input, textarea, select")) return;
      const card = el.closest(".candidate-card");
      if (!card) return;
      const segIds = JSON.parse(card.dataset.segIds || "[]");
      highlightTranscriptSegments(segIds);
    });
  });

  // Candidate actions (Accept / Ignore / Edit / Save Edit / Cancel Edit)
  workspace.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const candId = Number(btn.dataset.candId);
      const action = btn.dataset.action;

      if (action === "edit") {
        state.editingCandidateId = candId;
        renderSplitWorkspace(workspace, detail, filterType, state, rootContainer, callbacks, isLatestConfirmed);
        return;
      }
      if (action === "cancel-edit") {
        state.editingCandidateId = null;
        renderSplitWorkspace(workspace, detail, filterType, state, rootContainer, callbacks, isLatestConfirmed);
        return;
      }
      if (action === "save-edit") {
        const card = btn.closest(".candidate-card");
        const payload = {
          title: card.querySelector(".edit-title").value,
          content: card.querySelector(".edit-content").value,
        };
        const ownerEl = card.querySelector(".edit-owner");
        if (ownerEl) payload.owner = ownerEl.value || null;
        const statusEl = card.querySelector(".edit-status");
        if (statusEl) payload.target_status = statusEl.value;
        try {
          await api.updateCandidate(detail.id, candId, payload);
          state.editingCandidateId = null;
          showToast("已保存修改", "success");
          renderReviewPage(rootContainer, state, callbacks);
        } catch (err) {
          showToast(err.message, "error");
        }
        return;
      }

      const nextReview = action === "accept" ? "accepted" : action === "ignore" ? "ignored" : "pending";
      try {
        await api.updateCandidate(detail.id, candId, { review_status: nextReview });
        renderReviewPage(rootContainer, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

function renderCandidateCard(c, isEditing, isConfirmed) {
  const isConflict = c.action_type === "supersede";
  const statusCls = c.review_status === "accepted" ? "is-accepted" : c.review_status === "ignored" ? "is-ignored" : "";
  const conflictCls = isConflict ? "is-conflict" : "";
  const typeBadgeCls =
    c.candidate_type === "decision" ? "badge-purple" : c.candidate_type === "task" ? "badge-primary" : "badge-warning";
  const verBadge =
    c.verification_status === "verified"
      ? `<span class="badge badge-success">✓ 原文已核实</span>`
      : `<span class="badge badge-danger">⚠ 待核实（无有效编号）</span>`;

  const segIds = c.source_segment_ids || [];

  return `
    <div class="candidate-card ${conflictCls} ${statusCls}" data-seg-ids='${JSON.stringify(segIds)}'>
      <div class="candidate-head">
        <div class="candidate-badges">
          <span class="badge ${typeBadgeCls}">${TYPE_LABEL[c.candidate_type] || c.candidate_type}</span>
          ${
            isConflict
              ? `<span class="badge badge-danger">⚡ ${ACTION_LABEL.supersede}</span>`
              : c.action_type !== "new"
              ? `<span class="badge badge-primary">${ACTION_LABEL[c.action_type] || c.action_type}</span>`
              : ""
          }
          ${c.target_status ? `<span class="badge badge-neutral">目标状态: ${TASK_STATUS_LABEL[c.target_status] || c.target_status}</span>` : ""}
          ${verBadge}
        </div>
        <div>
          ${
            c.review_status === "accepted"
              ? `<span class="badge badge-success">已采纳</span>`
              : c.review_status === "ignored"
              ? `<span class="badge badge-neutral">已忽略</span>`
              : `<span class="badge badge-warning">待审核</span>`
          }
        </div>
      </div>

      ${
        isConflict
          ? `<div class="conflict-callout">
              <strong>冲突说明：</strong>${esc(c.conflict_reason || "与历史有效决策存在冲突")}<br/>
              ${c.related_entity_title ? `<strong>将替代历史决策：</strong>「${esc(c.related_entity_title)}」` : ""}
             </div>`
          : c.action_type === "update" && c.related_entity_title
          ? `<div class="conflict-callout" style="background:var(--primary-soft);border-color:#bfdbfe;color:#1e40af;">
              <strong>关联历史任务：</strong>「${esc(c.related_entity_title)}」
             </div>`
          : ""
      }

      ${
        isEditing
          ? `
            <div class="form-group">
              <label class="form-label">标题</label>
              <input class="input-control edit-title" value="${esc(c.title)}" />
            </div>
            <div class="form-group">
              <label class="form-label">详细内容</label>
              <textarea class="textarea-control edit-content" rows="2">${esc(c.content)}</textarea>
            </div>
            ${
              c.candidate_type === "task"
                ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
                    <div>
                      <label class="form-label">负责人</label>
                      <input class="input-control edit-owner" value="${esc(c.owner || "")}" />
                    </div>
                    <div>
                      <label class="form-label">目标状态</label>
                      <select class="select-control edit-status" style="width:100%;">
                        ${["todo", "in_progress", "blocked", "completed", "cancelled"]
                          .map((st) => `<option value="${st}" ${c.target_status === st ? "selected" : ""}>${TASK_STATUS_LABEL[st]}</option>`)
                          .join("")}
                      </select>
                    </div>
                   </div>`
                : ""
            }
            <div style="display:flex;gap:8px;">
              <button class="btn btn-sm btn-primary" data-action="save-edit" data-cand-id="${c.id}">保存</button>
              <button class="btn btn-sm" data-action="cancel-edit" data-cand-id="${c.id}">取消</button>
            </div>
          `
          : `
            <h3 class="candidate-title">${esc(c.title)}</h3>
            <p class="candidate-content">${esc(c.content)}</p>
            ${
              c.owner || c.due_date
                ? `<div style="font-size:12px;color:var(--text-muted);margin-bottom:8px;">
                    ${c.owner ? `负责人：<strong>${esc(c.owner)}</strong>` : ""}
                    ${c.due_date ? `<span style="margin-left:12px;">截止：<strong>${esc(c.due_date)}</strong></span>` : ""}
                   </div>`
                : ""
            }
          `
      }

      <div class="citation-bar">
        <div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:75%;color:var(--text-muted);">
          原文摘录：「${esc(c.source_quote || "无")}」
        </div>
        <div style="display:flex;gap:4px;">
          ${
            segIds.length > 0
              ? segIds.map((id) => `<button class="citation-link" title="定位到原文第 ${id} 段">[S${id}]</button>`).join("")
              : `<span style="color:var(--danger);font-size:11px;">无定位段落</span>`
          }
        </div>
      </div>

      ${
        !isConfirmed && !isEditing
          ? `<div class="candidate-actions">
              <button class="btn btn-sm ${c.review_status === "accepted" ? "btn-success" : ""}" data-action="accept" data-cand-id="${c.id}">
                ${c.review_status === "accepted" ? "✓ 已采纳" : "采纳"}
              </button>
              <button class="btn btn-sm" data-action="edit" data-cand-id="${c.id}">编辑</button>
              <button class="btn btn-sm ${c.review_status === "ignored" ? "btn-danger-ghost" : ""}" data-action="ignore" data-cand-id="${c.id}">
                ${c.review_status === "ignored" ? "已忽略" : "忽略"}
              </button>
              ${
                c.review_status !== "pending"
                  ? `<button class="btn btn-sm btn-ghost" data-action="reset" data-cand-id="${c.id}">重置</button>`
                  : ""
              }
             </div>`
          : ""
      }
    </div>
  `;
}

function highlightTranscriptSegments(segIds) {
  document.querySelectorAll(".segment-row.highlighted").forEach((el) => el.classList.remove("highlighted"));
  if (!segIds || segIds.length === 0) return;
  let firstEl = null;
  segIds.forEach((id) => {
    const row = document.getElementById(`seg-row-${id}`);
    if (row) {
      row.classList.add("highlighted");
      if (!firstEl) firstEl = row;
    }
  });
  if (firstEl) {
    firstEl.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

function openImportModal(projectId, existingMeetings, onCreated) {
  const nextSeq = existingMeetings.length + 1;
  const lastMeeting = existingMeetings[existingMeetings.length - 1];

  openModal(`
    <div class="modal-header">
      <h3 style="margin:0;font-size:16px;">新建会议 / 导入转写稿</h3>
      <button id="modal-close-x" class="btn btn-ghost btn-sm">✕</button>
    </div>
    <div class="modal-body">
      <div class="form-group">
        <label class="form-label" for="imp-title">会议标题</label>
        <input id="imp-title" class="input-control" value="第 ${nextSeq} 场技术评审会" />
      </div>
      <div class="form-group">
        <label class="form-label" for="imp-type">会议关系</label>
        <select id="imp-type" class="select-control" style="width:100%;">
          <option value="new_meeting">同一项目新会议</option>
          ${lastMeeting ? `<option value="continue_previous">延续上一场会议（#${lastMeeting.sequence_num} ${esc(lastMeeting.title)}）</option>` : ""}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">导入方式：上传 .txt/.md 文件 或 直接粘贴转写文本</label>
        <input id="imp-file" type="file" accept=".txt,.md" class="input-control" style="margin-bottom:8px;" />
        <textarea id="imp-text" class="textarea-control" rows="10" placeholder="支持常见格式，例如：&#10;[00:01:12] 张三: 我们决定第一阶段先采用同步 HTTP 调用风控服务。&#10;[00:03:40] 李四: 我来负责本周五前输出压测脚本并完成基准测试。"></textarea>
      </div>
    </div>
    <div class="modal-footer">
      <button id="modal-cancel" class="btn">取消</button>
      <button id="modal-submit-import" class="btn btn-primary">导入并执行 AI 分析</button>
    </div>
  `);

  document.getElementById("modal-close-x").onclick = closeModal;
  document.getElementById("modal-cancel").onclick = closeModal;

  document.getElementById("modal-submit-import").onclick = async () => {
    const title = document.getElementById("imp-title").value.trim();
    const meetingType = document.getElementById("imp-type").value;
    const fileInput = document.getElementById("imp-file");
    const rawText = document.getElementById("imp-text").value.trim();
    const submitBtn = document.getElementById("modal-submit-import");

    if (!title) {
      showToast("请填写会议标题", "error");
      return;
    }
    const file = fileInput.files && fileInput.files[0];
    if (!file && !rawText) {
      showToast("请粘贴转写文本或选择 .txt/.md 文件", "error");
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "导入与 AI 分析中...";
    try {
      let created;
      if (file) {
        const fd = new FormData();
        fd.append("title", title);
        fd.append("meeting_type", meetingType);
        if (meetingType === "continue_previous" && lastMeeting) {
          fd.append("parent_meeting_id", String(lastMeeting.id));
        }
        fd.append("auto_analyze", "true");
        fd.append("file", file);
        created = await api.createMeetingUpload(projectId, fd);
      } else {
        created = await api.createMeetingText(projectId, {
          title,
          meeting_type: meetingType,
          parent_meeting_id: meetingType === "continue_previous" && lastMeeting ? lastMeeting.id : null,
          raw_transcript: rawText,
          auto_analyze: true,
        });
      }
      closeModal();
      showToast("会议导入并分析完成，请审核候选项", "success");
      await onCreated(created);
    } catch (err) {
      showToast(err.message, "error");
      submitBtn.disabled = false;
      submitBtn.textContent = "导入并执行 AI 分析";
    }
  };
}
