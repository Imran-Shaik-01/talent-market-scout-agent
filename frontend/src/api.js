// Talks to the FastAPI backend. Every function returns the "run view" JSON.
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Cannot reach the server. Check that the backend is running.");
  }
  let data = null;
  try {
    data = await response.json();
  } catch {
    // not JSON, handled below
  }
  if (!response.ok) {
    const detail = data && data.detail;
    const message = typeof detail === "string" ? detail : "Something went wrong. Please try again.";
    throw new Error(message);
  }
  return data;
}

export const startRun = (body) =>
  request("/api/runs", { method: "POST", body: JSON.stringify(body) });

export const getRun = (id, after = 0) => request(`/api/runs/${id}?after=${after}`);

export const resumeRun = (id, body) =>
  request(`/api/runs/${id}/resume`, { method: "POST", body: JSON.stringify(body) });

export const downloadUrl = (id, kind) => `${API_URL}/api/runs/${id}/brief.${kind}`;
