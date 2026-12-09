/**
 * Page 3: 会前简报生成页 (Pre-meeting Briefing & Context Snapshot)
 */

import { api } from "../api.js";
import { esc, formatTime, showToast } from "../utils.js";

const SECTION_ORDER = [
  "background_recap",
  "active_decisions",
  "task_progress",
  "open_questions",
  "recommended_agenda",
  "sources",
];

export async function renderBriefingPage(container, state) {
  const projectId = state.currentProjectId;
  if (!projectId) {
    container.innerHTML = `<div class="empty-state"><h3>暂无项目</h3></div>`;
    return;
  }

  let meetings = [];
  let briefings = [];
  try {
    [meetings, briefings] = await Promise.all([api.listMeetings(projectId), api.listBriefings(projectId)]);
  } catch (err) {
    container.innerHTML = `<div class="empty-state"><h3>加载简报数据失败</h3><p>${esc(err.message)}</p></div>`;
    return;
  }

  const confirmedMeetings = meetings.filter((m) => m.status === "confirmed");
  if (briefings.length > 0 && (!state.currentBriefingId || !briefings.some((b) => b.id === state.currentBriefingId))) {
    state.currentBriefingId = briefings[0].id;
  }
  const activeBriefing = briefings.find((b) => b.id === state.currentBriefingId) || null;
  const defaultNextSeq = meetings.length + 1;

  container.innerHTML = `
    <div class="briefing-layout">
      <!-- Left Config Panel -->
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">会前上下文配置</h2>
        </div>
        <div class="card-body">
          <div class="form-group">
            <label class="form-label" for="bf-title">即将召开的会议名称</label>
            <input id="bf-title" class="input-control" value="${esc(activeBriefing ? activeBriefing.target_meeting_title : `第 ${defaultNextSeq} 场架构对齐会`)}" />
          </div>
          <div class="form-group">
            <label class="form-label" for="bf-topic">本次会议核心议题（用于相关性聚焦）</label>
            <input id="bf-topic" class="input-control" value="${esc(activeBriefing ? activeBriefing.target_topic : "同步遗留风险与确认下阶段技术方案")}" />
          </div>
          <div class="form-group">
            <label class="form-label">纳入历史会议范围（已确认 ${confirmedMeetings.length} 场）</label>
            <div id="bf-meeting-checks" style="display:flex;flex-direction:column;gap:6px;max-height:160px;overflow-y:auto;padding:8px;border:1px solid var(--border);border-radius:6px;background:var(--surface-muted);">
              ${
                confirmedMeetings.length === 0
                  ? `<span style="font-size:12px;color:var(--text-muted);">暂无已确认会议，仍可生成初始简报。</span>`
                  : confirmedMeetings
                      .map((m) => {
                        const checked =
                          !activeBriefing ||
                          (activeBriefing.snapshot.included_meeting_ids || []).includes(m.id);
                        return `
                          <label style="display:flex;align-items:center;gap:6px;font-size:12.5px;cursor:pointer;">
                            <input type="checkbox" class="bf-meeting-cb" value="${m.id}" ${checked ? "checked" : ""} />
                            <span>#${m.sequence_num} ${esc(m.title)}</span>
                          </label>
                        `;
                      })
                      .join("")
              }
            </div>
          </div>
          <div class="form-group">
            <label style="display:flex;align-items:center;gap:6px;font-size:12.5px;cursor:pointer;">
              <input type="checkbox" id="bf-include-raw" ${activeBriefing && activeBriefing.snapshot.include_raw_transcript ? "checked" : ""} />
              <span>同时加载原始会议转写片段（Layer 4）</span>
            </label>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <button id="btn-gen-briefing" class="btn btn-primary" style="width:100%;">生成新会前简报</button>
            ${
              activeBriefing
                ? `<button id="btn-regen-briefing" class="btn" style="width:100%;">重新生成（保留已锁定/编辑板块）</button>`
                : ""
            }
          </div>

          ${
            briefings.length > 0
              ? `<div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border);">
                  <div class="form-label">历史简报版本</div>
                  <div style="display:flex;flex-direction:column;gap:6px;">
                    ${briefings
                      .map(
                        (b) => `
                        <button class="btn btn-sm ${activeBriefing && b.id === activeBriefing.id ? "btn-primary" : ""}" data-bf-id="${b.id}" style="justify-content:space-between;">
                          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(b.target_meeting_title)}</span>
                          <span>v${b.version}</span>
                        </button>
                      `
                      )
                      .join("")}
                  </div>
                 </div>`
              : ""
          }
        </div>
      </div>

      <!-- Right Briefing Sections & Snapshot -->
      <div>
        ${
          !activeBriefing
            ? `<div class="empty-state">
                <h3>尚未生成会前简报</h3>
                <p>确认历史会议记忆后，点击左侧「生成新会前简报」，系统将基于四层项目记忆自动生成 6 大板块简报与 Context Snapshot。</p>
               </div>`
            : renderBriefingDetail(activeBriefing, state.editingBriefingSection)
        }
      </div>
    </div>
  `;

  // Switch briefing
  container.querySelectorAll("[data-bf-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.currentBriefingId = Number(btn.dataset.bfId);
      state.editingBriefingSection = null;
      renderBriefingPage(container, state);
    });
  });

  const collectConfig = () => {
    const title = document.getElementById("bf-title").value.trim() || `第 ${defaultNextSeq} 场会议`;
    const topic = document.getElementById("bf-topic").value.trim();
    const cbs = Array.from(document.querySelectorAll(".bf-meeting-cb"));
    const included_meeting_ids = cbs.length > 0 ? cbs.filter((c) => c.checked).map((c) => Number(c.value)) : null;
    const include_raw_transcript = document.getElementById("bf-include-raw").checked;
    return { target_meeting_title: title, target_topic: topic, included_meeting_ids, include_raw_transcript };
  };

  document.getElementById("btn-gen-briefing").addEventListener("click", async () => {
    const btn = document.getElementById("btn-gen-briefing");
    btn.disabled = true;
    btn.textContent = "生成简报中...";
    try {
      const created = await api.generateBriefing(projectId, collectConfig());
      state.currentBriefingId = created.id;
      state.editingBriefingSection = null;
      showToast("已生成会前简报与 Context Snapshot", "success");
      renderBriefingPage(container, state);
    } catch (err) {
      showToast(err.message, "error");
      btn.disabled = false;
      btn.textContent = "生成新会前简报";
    }
  });

  const regenBtn = document.getElementById("btn-regen-briefing");
  if (regenBtn && activeBriefing) {
    regenBtn.addEventListener("click", async () => {
      regenBtn.disabled = true;
      regenBtn.textContent = "重新生成中...";
      try {
        await api.regenerateBriefing(activeBriefing.id, collectConfig());
        state.editingBriefingSection = null;
        showToast("已重新生成简报（已锁定/手工编辑的板块保持原样）", "success");
        renderBriefingPage(container, state);
      } catch (err) {
        showToast(err.message, "error");
        regenBtn.disabled = false;
        regenBtn.textContent = "重新生成（保留已锁定/编辑板块）";
      }
    });
  }

  if (activeBriefing) {
    bindBriefingSectionActions(container, activeBriefing, state);
  }
}

function renderBriefingDetail(b, editingKey) {
  const snap = b.snapshot;
  return `
    <div class="card" style="margin-bottom:14px;">
      <div class="card-header">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <h2 class="card-title">${esc(b.target_meeting_title)}</h2>
          <span class="badge badge-purple">v${b.version}</span>
          <span class="badge ${b.status === "confirmed" ? "badge-success" : "badge-warning"}">
            ${b.status === "confirmed" ? "✓ 已确认快照" : "草稿可编辑"}
          </span>
          <span class="badge badge-neutral">${b.generation_mode === "live" ? "Live LLM" : "Smart Mock"}</span>
        </div>
        <div>
          ${
            b.status !== "confirmed"
              ? `<button id="btn-confirm-briefing" class="btn btn-success btn-sm">确认简报并保存 Context Snapshot</button>`
              : `<span style="font-size:12px;color:var(--text-muted);">确认于 ${formatTime(b.confirmed_at)}</span>`
          }
        </div>
      </div>
      <div class="card-body" style="background:var(--surface-muted);font-size:12.5px;color:var(--text-secondary);">
        <strong>Context Snapshot 溯源元数据：</strong>
        纳入会议 ID: [${(snap.included_meeting_ids || []).join(", ") || "无"}] ·
        有效决策 ID: [${(snap.active_decision_ids || []).join(", ") || "无"}] ·
        未完成任务 ID: [${(snap.task_ids || []).join(", ") || "无"}] ·
        未决问题 ID: [${(snap.question_ids || []).join(", ") || "无"}] ·
        加载原文: ${snap.include_raw_transcript ? "是" : "否"}
      </div>
    </div>

    ${SECTION_ORDER.map((key) => {
      const sec = b.sections[key];
      if (!sec) return "";
      const isEditing = editingKey === key;
      return `
        <div class="section-card ${sec.locked ? "is-locked" : ""}">
          <div class="section-card-head">
            <div style="display:flex;align-items:center;gap:8px;">
              <strong>${esc(sec.title)}</strong>
              ${sec.locked ? `<span class="badge badge-warning">🔒 已锁定</span>` : ""}
              ${sec.user_edited ? `<span class="badge badge-primary">✎ 人工已编辑</span>` : ""}
            </div>
            <div style="display:flex;gap:6px;">
              <button class="btn btn-sm" data-sec-lock="${key}" data-locked="${sec.locked}">
                ${sec.locked ? "解锁" : "锁定保护"}
              </button>
              ${
                isEditing
                  ? `<button class="btn btn-sm btn-primary" data-sec-save="${key}">保存</button>
                     <button class="btn btn-sm" data-sec-cancel="${key}">取消</button>`
                  : `<button class="btn btn-sm" data-sec-edit="${key}">编辑</button>`
              }
            </div>
          </div>
          <div class="section-card-body">
            ${
              isEditing
                ? `<textarea id="sec-textarea-${key}" class="textarea-control" rows="5">${esc(sec.content)}</textarea>`
                : esc(sec.content)
            }
          </div>
        </div>
      `;
    }).join("")}
  `;
}

function bindBriefingSectionActions(container, briefing, state) {
  const confirmBtn = document.getElementById("btn-confirm-briefing");
  if (confirmBtn) {
    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      try {
        await api.confirmBriefing(briefing.id);
        showToast("已确认会前简报并固化 Context Snapshot", "success");
        renderBriefingPage(container, state);
      } catch (err) {
        showToast(err.message, "error");
        confirmBtn.disabled = false;
      }
    });
  }

  container.querySelectorAll("[data-sec-lock]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.secLock;
      const currentlyLocked = btn.dataset.locked === "true";
      try {
        await api.updateBriefing(briefing.id, { sections: { [key]: { locked: !currentlyLocked } } });
        showToast(!currentlyLocked ? "已锁定该板块（重生成时将被保留）" : "已解除锁定", "success");
        renderBriefingPage(container, state);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  container.querySelectorAll("[data-sec-edit]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingBriefingSection = btn.dataset.secEdit;
      renderBriefingPage(container, state);
    });
  });

  container.querySelectorAll("[data-sec-cancel]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingBriefingSection = null;
      renderBriefingPage(container, state);
    });
  });

  container.querySelectorAll("[data-sec-save]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.secSave;
      const content = document.getElementById(`sec-textarea-${key}`).value;
      try {
        await api.updateBriefing(briefing.id, { sections: { [key]: { content } } });
        state.editingBriefingSection = null;
        showToast("已保存板块内容（重生成时将保留人工修改）", "success");
        renderBriefingPage(container, state);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}
