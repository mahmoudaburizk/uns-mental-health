// Thin fetch wrapper for the Uns API. Turns errors into ApiError.
// The login token lives in an httpOnly cookie set by the server: page scripts never see it,
// so an injected script (XSS) cannot steal it. The browser sends it with every /api request.

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : `HTTP ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

// Older versions kept the token in localStorage; remove any copy left behind.
try {
  localStorage.removeItem("uns_token");
} catch {
  /* storage blocked: nothing to clean */
}

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

export async function api(path, { method = "GET", body, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network");
  }
  if (res.status === 401 && auth) onUnauthorized();
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? null);
  return data;
}
