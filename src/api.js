// Single place that talks to the Django API.
// - attaches the access token
// - refreshes it once when it expires, then retries the request
// - turns every failure into an ApiError with a readable message

export const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");

const STORAGE_KEY = "bloodbank.auth";

export const tokenStore = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
    } catch {
      return null;
    }
  },
  set(tokens) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
  },
  clear() {
    localStorage.removeItem(STORAGE_KEY);
  },
};

export class ApiError extends Error {
  constructor(message, status = 0, errors = {}, code = "") {
    super(message);
    this.status = status;
    this.errors = errors; // { field: ["message"] }
    this.code = code; // e.g. "email_not_verified", "donor_not_eligible"
  }
}

let refreshInFlight = null;

async function refreshAccessToken() {
  const tokens = tokenStore.get();
  if (!tokens?.refresh) return false;
  // Share one refresh between parallel requests.
  refreshInFlight ??= fetch(`${API_URL}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async (res) => {
      if (!res.ok) return false;
      const data = await res.json();
      tokenStore.set({ access: data.access, refresh: data.refresh || tokens.refresh });
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

async function parseBody(res) {
  if (res.status === 204) return null;
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return { detail: text.slice(0, 200) };
  }
}

export async function api(path, { method = "GET", body, auth = true, signal, _retried = false } = {}) {
  const headers = { Accept: "application/json" };
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";

  const tokens = tokenStore.get();
  if (auth && tokens?.access) headers.Authorization = `Bearer ${tokens.access}`;

  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      signal,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError("Can't reach the server. Check your connection and that the API is running.");
  }

  if (res.status === 401 && auth && tokens?.refresh && !_retried) {
    if (await refreshAccessToken()) {
      return api(path, { method, body, auth, signal, _retried: true });
    }
    tokenStore.clear();
    window.dispatchEvent(new Event("auth:expired"));
  }

  const data = await parseBody(res);
  if (!res.ok) {
    const message =
      data?.detail ||
      (res.status >= 500 ? "Something went wrong on the server. Please try again." : `Request failed (${res.status}).`);
    throw new ApiError(message, res.status, data?.errors || {}, data?.code || "");
  }
  return data;
}

// Helpers -------------------------------------------------------------------

export const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"];

export function formatDate(value, withTime = false) {
  if (!value) return "—";
  const d = new Date(value);
  return withTime
    ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : d.toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function buildQuery(params) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== "" && v !== undefined && v !== null && v !== false) q.set(k, v);
  });
  const s = q.toString();
  return s ? `?${s}` : "";
}
