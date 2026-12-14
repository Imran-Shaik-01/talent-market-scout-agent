// Shared client for backend requests and run-file downloads.
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);

let requestTokenHandler = null;

export function setRequestTokenHandler(handler) {
  requestTokenHandler = handler;
}

async function authenticatedFetch(url, options = {}) {
  const headers = { ...options.headers };
  let token = "";
  try {
    token = sessionStorage.getItem("api_access_token") || "";
  } catch {
    // The request can still proceed without a previously saved token.
  }
  if (token) headers["X-API-Token"] = token;
  let response = await fetch(url, { ...options, headers });
  if (response.status === 401) {
    try {
      sessionStorage.removeItem("api_access_token");
    } catch {
      // The token requester will still get a chance to provide a replacement.
    }
    token = requestTokenHandler ? await requestTokenHandler() : "";
    if (!token) {
      const error = new Error("An API access token is required to continue.");
      error.name = "AuthCancelledError";
      throw error;
    }
    try {
      sessionStorage.setItem("api_access_token", token);
    } catch {
      // Send this request with the token even when session storage is unavailable.
    }
    response = await fetch(url, {
      ...options,
      headers: { ...headers, "X-API-Token": token },
    });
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
  } catch (error) {
    if (error?.name === "AuthCancelledError") throw error;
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
