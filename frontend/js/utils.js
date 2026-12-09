/**
 * Shared UI helpers, HTML escaping, and toast notifications.
 */

export function esc(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type === "success" ? "toast-success" : type === "error" ? "toast-error" : ""}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3400);
}

export function openModal(html) {
  const root = document.getElementById("modal-root");
  root.innerHTML = `<div class="modal-panel">${html}</div>`;
  root.classList.remove("hidden");
  root.onclick = (e) => {
    if (e.target === root) closeModal();
  };
}

export function closeModal() {
  const root = document.getElementById("modal-root");
  root.classList.add("hidden");
  root.innerHTML = "";
}

export function formatTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const TASK_STATUS_LABEL = {
  todo: "待办",
  in_progress: "进行中",
  blocked: "已阻塞",
  completed: "已完成",
  cancelled: "已取消",
};

export const MEETING_STATUS_BADGE = {
  draft: { text: "草稿未分析", cls: "badge-neutral" },
  analyzed: { text: "待人工审核", cls: "badge-warning" },
  confirmed: { text: "已确认入库", cls: "badge-success" },
};
