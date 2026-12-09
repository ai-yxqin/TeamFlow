/**
 * Page 2: 项目记忆看板 (Project Memory Board)
 */

import { api } from "../api.js";
import { esc, formatTime, showToast, TASK_STATUS_LABEL } from "../utils.js";

export async function renderMemoryPage(container, state, callbacks) {
  const projectId = state.currentProjectId;
  if (!projectId) {
    container.innerHTML = `<div class="empty-state"><h3>暂无项目</h3></div>`;
    return;
  }

  let memory;
  try {
    memory = await api.getProjectMemory(projectId);
  } catch (err) {
    container.innerHTML = `<div class="empty-state"><h3>加载项目记忆失败</h3><p>${esc(err.message)}</p></div>`;
    return;
  }

  const activeDecisions = memory.decisions.filter((d) => d.status === "active");
  const supersededDecisions = memory.decisions.filter((d) => d.status !== "active");
  const unfinishedTasks = memory.tasks.filter((t) => ["todo", "in_progress", "blocked"].includes(t.status));
  const finishedTasks = memory.tasks.filter((t) => ["completed", "cancelled"].includes(t.status));
  const openQuestions = memory.open_questions.filter((q) => q.status === "open");
  const resolvedQuestions = memory.open_questions.filter((q) => q.status === "resolved");

  container.innerHTML = `
    <div class="memory-grid">
      <!-- Left: Decision Evolution Timeline -->
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">决策版本演进时间轴</h2>
          <div style="display:flex;gap:6px;">
            <span class="badge badge-success">有效 ${activeDecisions.length}</span>
            <span class="badge badge-neutral">已替代 ${supersededDecisions.length}</span>
          </div>
        </div>
        <div class="card-body">
          ${
            memory.decisions.length === 0
              ? `<div style="text-align:center;color:var(--text-muted);padding:28px;">
                  暂无正式决策记忆。请先在「会后审核台」导入会议并确认入库。
                 </div>`
              : memory.decisions.map((d) => renderDecisionTimelineItem(d)).join("")
          }
        </div>
      </div>

      <!-- Right: Tasks & Open Questions -->
      <div style="display:flex;flex-direction:column;gap:16px;">
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">项目任务追踪</h2>
            <span style="font-size:12px;color:var(--text-muted);">未完成 ${unfinishedTasks.length} · 已完成 ${finishedTasks.length}</span>
          </div>
          <div class="card-body">
            ${
              memory.tasks.length === 0
                ? `<div style="text-align:center;color:var(--text-muted);padding:20px;">暂无任务记录。</div>`
                : memory.tasks
                    .map(
                      (t) => `
                  <div class="task-row">
                    <div style="flex:1;">
                      <div style="font-weight:600;${t.status === "completed" ? "text-decoration:line-through;color:var(--text-muted);" : ""}">
                        ${esc(t.title)}
                      </div>
                      <div style="font-size:12px;color:var(--text-muted);margin-top:3px;">
                        负责人：${esc(t.owner || "待认领")}
                        ${t.due_date ? ` · 截止：${esc(t.due_date)}` : ""}
                        · 更新自《${esc(t.last_updated_meeting_title)}》
                      </div>
                    </div>
                    <select class="select-control task-status-select" data-task-id="${t.id}" style="width:110px;">
                      ${["todo", "in_progress", "blocked", "completed", "cancelled"]
                        .map((st) => `<option value="${st}" ${t.status === st ? "selected" : ""}>${TASK_STATUS_LABEL[st]}</option>`)
                        .join("")}
                    </select>
                  </div>
                `
                    )
                    .join("")
            }
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">未决问题与结论追踪</h2>
            <span style="font-size:12px;color:var(--text-muted);">待解决 ${openQuestions.length} · 已解决 ${resolvedQuestions.length}</span>
          </div>
          <div class="card-body">
            ${
              memory.open_questions.length === 0
                ? `<div style="text-align:center;color:var(--text-muted);padding:20px;">暂无未决问题记录。</div>`
                : memory.open_questions
                    .map(
                      (q) => `
                  <div class="task-row">
                    <div>
                      <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
                        <span class="badge ${q.status === "open" ? "badge-warning" : "badge-success"}">${q.status === "open" ? "待解决" : "已解决"}</span>
                        <strong>${esc(q.question)}</strong>
                      </div>
                      <div style="font-size:12px;color:var(--text-secondary);">
                        ${esc(q.resolution || q.context || "")}
                      </div>
                      <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px;">
                        来源：《${esc(q.source_meeting_title)}》
                      </div>
                    </div>
                  </div>
                `
                    )
                    .join("")
            }
          </div>
        </div>
      </div>
    </div>
  `;

  container.querySelectorAll(".task-status-select").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const taskId = Number(sel.dataset.taskId);
      try {
        await api.updateTaskStatus(projectId, taskId, sel.value);
        showToast("任务状态已更新", "success");
        await callbacks.refreshProjects();
        renderMemoryPage(container, state, callbacks);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

function renderDecisionTimelineItem(d) {
  const isSuperseded = d.status === "superseded";
  const segStr = (d.source_segment_ids || []).map((id) => `[S${id}]`).join(" ");
  return `
    <div class="timeline-item ${isSuperseded ? "superseded" : ""}">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="badge ${isSuperseded ? "badge-neutral" : "badge-success"}">${isSuperseded ? "已替代 superseded" : "有效 active"}</span>
          <span class="badge badge-purple">v${d.version}</span>
          <span style="font-size:12px;color:var(--text-muted);">ID #${d.id}</span>
        </div>
        <span style="font-size:11.5px;color:var(--text-muted);">${formatTime(d.confirmed_at)}</span>
      </div>
      <div class="timeline-title" style="font-weight:700;font-size:14px;margin-bottom:4px;">${esc(d.title)}</div>
      <div style="font-size:13px;color:var(--text-secondary);margin-bottom:8px;">${esc(d.content)}</div>
      <div style="font-size:12px;color:var(--text-muted);background:var(--surface-muted);padding:6px 10px;border-radius:6px;">
        来源：第 ${d.source_meeting_seq} 场《${esc(d.source_meeting_title)}》 ${esc(segStr)}
        ${d.source_quote ? `· 「${esc(d.source_quote)}」` : ""}
        ${d.supersedes_decision_id ? `<br/>替代旧决策：#${d.supersedes_decision_id}` : ""}
        ${d.superseded_by_decision_id ? `<br/>已被新决策 #${d.superseded_by_decision_id} 替代` : ""}
      </div>
    </div>
  `;
}
