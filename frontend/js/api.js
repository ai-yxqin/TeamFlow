/**
 * TeamFlow REST API Client
 */

async function request(url, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = isFormData ? {} : { "Content-Type": "application/json", ...(options.headers || {}) };
  const resp = await fetch(url, { ...options, headers });

  let data = null;
  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await resp.json();
  } else {
    data = await resp.text();
  }

  if (!resp.ok) {
    const message = (data && data.detail) || (typeof data === "string" && data) || `请求失败 (${resp.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  // System
  getMode: () => request("/api/system/mode"),
  setMode: (mode) => request("/api/system/mode", { method: "POST", body: JSON.stringify({ mode }) }),

  // Projects & Memory
  listProjects: () => request("/api/projects"),
  createProject: (payload) => request("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProjectMemory: (projectId) => request(`/api/projects/${projectId}/memory`),
  updateTaskStatus: (projectId, taskId, status) =>
    request(`/api/projects/${projectId}/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  // Meetings & Review
  listMeetings: (projectId) => request(`/api/projects/${projectId}/meetings`),
  createMeetingText: (projectId, payload) =>
    request(`/api/projects/${projectId}/meetings`, { method: "POST", body: JSON.stringify(payload) }),
  createMeetingUpload: (projectId, formData) =>
    request(`/api/projects/${projectId}/meetings/upload`, { method: "POST", body: formData }),
  getMeeting: (meetingId) => request(`/api/meetings/${meetingId}`),
  analyzeMeeting: (meetingId) => request(`/api/meetings/${meetingId}/analyze`, { method: "POST" }),
  updateCandidate: (meetingId, candidateId, payload) =>
    request(`/api/meetings/${meetingId}/candidates/${candidateId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  confirmMeeting: (meetingId, payload = {}) =>
    request(`/api/meetings/${meetingId}/confirm`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reopenMeeting: (meetingId) =>
    request(`/api/meetings/${meetingId}/reopen`, {
      method: "POST",
    }),

  // Briefings
  listBriefings: (projectId) => request(`/api/projects/${projectId}/briefings`),
  generateBriefing: (projectId, payload) =>
    request(`/api/projects/${projectId}/briefings/generate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateBriefing: (briefingId, payload) =>
    request(`/api/briefings/${briefingId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  regenerateBriefing: (briefingId, payload = {}) =>
    request(`/api/briefings/${briefingId}/regenerate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  confirmBriefing: (briefingId) => request(`/api/briefings/${briefingId}/confirm`, { method: "POST" }),
};
