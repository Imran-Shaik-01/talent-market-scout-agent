// Shared client for backend requests and run-file downloads.
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);

async function authenticatedFetch(url, options = {}) {
  const headers = { ...options.headers };
  let token = sessionStorage.getItem("api_access_token") || "";
  if (token) headers["X-API-Token"] = token;
  let response = await fetch(url, { ...options, headers });
  if (response.status === 401 && !token) {
    token = window.prompt("Enter the API access token:");
    if (token) {
      sessionStorage.setItem("api_access_token", token);
      response = await fetch(url, {
        ...options,
        headers: { ...headers, "X-API-Token": token },
      });
    }
  }
  return response;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await authenticatedFetch(`${API_URL}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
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

export async function downloadFile(id, kind, filename) {
  const response = await authenticatedFetch(`${API_URL}/api/runs/${id}/${kind}`);
  if (!response.ok) throw new Error("Could not download this file.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
