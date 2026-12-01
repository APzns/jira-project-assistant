/* ---------- API Fetch Client ---------- */

import { API_BASE } from "./state.js";

// Authentication uses an HttpOnly session cookie set by POST /auth/login. The browser attaches
// it automatically to same-origin requests, so no credentials are stored or sent from JS.
// A 401 means the session is missing/expired: send the user to the login page.

function redirectToLogin() {
  if (location.pathname === "/login") return;
  const next = location.pathname + location.search + location.hash;
  location.assign("/login?next=" + encodeURIComponent(next));
}

export async function fetchWithTimeout(url, options = {}, timeoutMs = 45000) {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, { credentials: "same-origin", ...options, headers: { ...(options.headers || {}) }, signal: controller.signal });
    if (response.status === 401) redirectToLogin();
    return response;
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error(`Request timed out after ${timeoutMs / 1000}s`);
    }
    throw error;
  } finally {
    clearTimeout(id);
  }
}

export async function fetchAssessment(mode = "real", forceRefresh = false, projectKey = null) {
  let endpoint = forceRefresh ? `${API_BASE}/assess?mode=${mode}` : `${API_BASE}/assess/latest?mode=${mode}`;
  if (projectKey && projectKey !== "ALL") {
    endpoint += `&project_key=${encodeURIComponent(projectKey)}`;
  }
  const resp = await fetchWithTimeout(endpoint, {}, 60000);
  if (!resp.ok) {
    throw new Error(`HTTP error ${resp.status}`);
  }
  return await resp.json();
}

export async function fetchStatsSummary(mode = "real", projectKey = null) {
  let endpoint = `${API_BASE}/stats/summary?mode=${mode}`;
  if (projectKey && projectKey !== "ALL") {
    endpoint += `&project_key=${encodeURIComponent(projectKey)}`;
  }
  const resp = await fetchWithTimeout(endpoint, {}, 30000);
  if (!resp.ok) {
    throw new Error(`HTTP error ${resp.status}`);
  }
  return await resp.json();
}

export async function fetchTeams() {
  const resp = await fetchWithTimeout(`${API_BASE}/stats/teams`, {}, 15000);
  if (!resp.ok) return [];
  return await resp.json();
}

export async function fetchProjects(includeArchived = false) {
  const resp = await fetchWithTimeout(`${API_BASE}/projects?include_archived=${includeArchived}`, {}, 15000);
  if (!resp.ok) {
    throw new Error(`HTTP error ${resp.status}`);
  }
  return await resp.json();
}

export async function postAsk(question) {
  const resp = await fetchWithTimeout(`${API_BASE}/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  }, 90000);
  if (!resp.ok) {
    throw new Error(`HTTP error ${resp.status}`);
  }
  return await resp.json();
}

export async function fetchCurrentUser() {
  const resp = await fetchWithTimeout(`${API_BASE}/me`, {}, 15000);
  if (!resp.ok) return null;
  return await resp.json();
}

export async function logout() {
  try {
    await fetchWithTimeout(`${API_BASE}/auth/logout`, { method: "POST" }, 15000);
  } finally {
    location.assign("/login");
  }
}
