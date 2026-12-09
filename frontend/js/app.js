/**
 * TeamFlow Main SPA Controller
 */

import { api } from "./api.js";
import { closeModal, esc, openModal, showToast } from "./utils.js";
import { renderBriefingPage } from "./views/briefing.js";
import { renderMemoryPage } from "./views/memory.js";
import { renderReviewPage } from "./views/review.js";

const state = {
  projects: [],
  currentProjectId: null,
  currentTab: "review", // review | memory | briefing
  currentMeetingId: null,
  currentBriefingId: null,
  reviewFilter: "all",
  editingCandidateId: null,
  editingBriefingSection: null,
  modeInfo: { mode: "mock", has_api_key: false, model: "" },
};

async function init() {
  bindTopbarEvents();
  await Promise.all([refreshMode(), refreshProjects()]);
  renderCurrentView();
}

function bindTopbarEvents() {
  document.querySelectorAll(".nav-tab").forEach((tabBtn) => {
    tabBtn.addEventListener("click", () => {
      switchTab(tabBtn.dataset.tab);
    });
  });

  document.getElementById("project-select").addEventListener("change", (e) => {
    state.currentProjectId = Number(e.target.value);
    state.currentMeetingId = null;
    state.currentBriefingId = null;
    state.editingCandidateId = null;
    state.editingBriefingSection = null;
    renderProjectBanner();
    renderCurrentView();
  });

  document.getElementById("btn-new-project").addEventListener("click", openCreateProjectModal);

  document.getElementById("btn-toggle-mode").addEventListener("click", async () => {
    const nextMode = state.modeInfo.mode === "mock" ? "live" : "mock";
    try {
      state.modeInfo = await api.setMode(nextMode);
      renderModeIndicator();
      showToast(
        nextMode === "live"
          ? `已切换至 Live 大模型模式 (${state.modeInfo.model})`
          : "已切换至 Mock 演示兜底模式",
        "success"
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

function switchTab(tabName) {
  state.currentTab = tabName;
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  renderCurrentView();
}

async function refreshMode() {
  try {
    state.modeInfo = await api.getMode();
    renderModeIndicator();
  } catch (err) {
    showToast(`获取运行模式失败: ${err.message}`, "error");
  }
}

function renderModeIndicator() {
  const pill = document.getElementById("mode-indicator");
  const label = document.getElementById("mode-label");
  const isLive = state.modeInfo.mode === "live";
  pill.className = `mode-pill ${isLive ? "mode-live" : "mode-mock"}`;
  label.textContent = isLive ? `Live 模式 (${state.modeInfo.model})` : "Mock 演示模式";
}

async function refreshProjects() {
  try {
    state.projects = await api.listProjects();
    if (state.projects.length > 0 && (!state.currentProjectId || !state.projects.some((p) => p.id === state.currentProjectId))) {
      state.currentProjectId = state.projects[0].id;
    }
    renderProjectSwitcher();
    renderProjectBanner();
  } catch (err) {
    showToast(`加载项目列表失败: ${err.message}`, "error");
  }
}

function renderProjectSwitcher() {
  const select = document.getElementById("project-select");
  select.innerHTML = state.projects
    .map((p) => `<option value="${p.id}" ${p.id === state.currentProjectId ? "selected" : ""}>${esc(p.name)}</option>`)
    .join("");
}

function renderProjectBanner() {
  const proj = state.projects.find((p) => p.id === state.currentProjectId);
  if (!proj) return;
  document.getElementById("project-title").textContent = proj.name;
  document.getElementById("project-stage-badge").textContent = proj.current_stage;
  document.getElementById("project-desc").textContent = proj.description || "暂无项目描述";
  document.getElementById("project-stats").innerHTML = `
    <div class="stat-chip"><div class="stat-chip-val">${proj.meeting_count}</div><div class="stat-chip-lbl">会议数</div></div>
    <div class="stat-chip"><div class="stat-chip-val">${proj.active_decision_count}</div><div class="stat-chip-lbl">有效决策</div></div>
    <div class="stat-chip"><div class="stat-chip-val">${proj.open_task_count}</div><div class="stat-chip-lbl">未完成任务</div></div>
    <div class="stat-chip"><div class="stat-chip-val">${proj.open_question_count}</div><div class="stat-chip-lbl">未决问题</div></div>
  `;
}

function renderCurrentView() {
  const main = document.getElementById("main-content");
  const callbacks = { refreshProjects, switchTab };
  if (state.currentTab === "review") {
    renderReviewPage(main, state, callbacks);
  } else if (state.currentTab === "memory") {
    renderMemoryPage(main, state, callbacks);
  } else if (state.currentTab === "briefing") {
    renderBriefingPage(main, state);
  }
}

function openCreateProjectModal() {
  openModal(`
    <div class="modal-header">
      <h3 style="margin:0;font-size:16px;">新建项目</h3>
      <button id="proj-modal-x" class="btn btn-ghost btn-sm">✕</button>
    </div>
    <div class="modal-body">
      <div class="form-group">
        <label class="form-label" for="np-name">项目名称</label>
        <input id="np-name" class="input-control" placeholder="例如：订单中心清结算升级" />
      </div>
      <div class="form-group">
        <label class="form-label" for="np-stage">当前阶段</label>
        <input id="np-stage" class="input-control" value="方案设计与立项期" />
      </div>
      <div class="form-group">
        <label class="form-label" for="np-desc">项目背景描述</label>
        <textarea id="np-desc" class="textarea-control" rows="3" placeholder="简述项目目标与涉及团队..."></textarea>
      </div>
    </div>
    <div class="modal-footer">
      <button id="proj-modal-cancel" class="btn">取消</button>
      <button id="proj-modal-save" class="btn btn-primary">创建项目</button>
    </div>
  `);

  document.getElementById("proj-modal-x").onclick = closeModal;
  document.getElementById("proj-modal-cancel").onclick = closeModal;
  document.getElementById("proj-modal-save").onclick = async () => {
    const name = document.getElementById("np-name").value.trim();
    if (!name) {
      showToast("请输入项目名称", "error");
      return;
    }
    try {
      const created = await api.createProject({
        name,
        current_stage: document.getElementById("np-stage").value.trim() || "进行中",
        description: document.getElementById("np-desc").value.trim(),
      });
      closeModal();
      state.currentProjectId = created.id;
      state.currentMeetingId = null;
      state.currentBriefingId = null;
      await refreshProjects();
      renderCurrentView();
      showToast(`已创建项目「${created.name}」`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };
}

init();
