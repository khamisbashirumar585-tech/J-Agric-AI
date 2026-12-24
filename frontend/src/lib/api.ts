const TOKEN_KEY = "jagric_access_token";

const DEV_FALLBACK = "http://127.0.0.1:8000";
export const API_URL_STORAGE_KEY = "jagric_api_url";

function savedApiUrl(): string {
  try {
    return (localStorage.getItem(API_URL_STORAGE_KEY) ?? "").trim();
  } catch {
    return "";
  }
}

// Order: address saved on the /status page (lets a single-file site be pointed at its API
// without rebuilding), then the VITE_API_URL build setting.
const configuredUrl = savedApiUrl() || ((import.meta.env.VITE_API_URL as string | undefined) ?? "").trim();
// In development we fall back to the local API. A production build never guesses:
// without VITE_API_URL the site still loads, but shows that it is not connected to a server.
export const API_URL = (configuredUrl || (import.meta.env.DEV ? DEV_FALLBACK : "")).replace(/\/+$/, "");
export const API_CONFIGURED = API_URL !== "";
export const NOT_CONFIGURED_MESSAGE =
  "This website is not connected to its server yet. The site owner must set the API address (open the System check page) or set VITE_API_URL and redeploy.";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    /* storage can be blocked (private mode); the session then lasts until reload only */
  }
  memoryToken = token;
}

export function clearToken(): void {
  memoryToken = null;
  try {
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

let memoryToken: string | null = null;
const currentToken = () => memoryToken ?? getToken();

type SessionListener = () => void;
const sessionExpiredListeners = new Set<SessionListener>();
export function onSessionExpired(listener: SessionListener): () => void {
  sessionExpiredListeners.add(listener);
  return () => sessionExpiredListeners.delete(listener);
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type ValidationItem = { loc?: Array<string | number>; msg?: string };

function readableDetail(detail: unknown, status: number): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const parts = (detail as ValidationItem[])
      .map((item) => {
        const field = item.loc?.filter((part) => part !== "body" && typeof part === "string").join(" ");
        const message = (item.msg ?? "is not valid").replace(/^Value error, /, "");
        return field ? `${field.replace(/_/g, " ")}: ${message}` : message;
      })
      .filter(Boolean);
    if (parts.length) return parts.join(". ");
  }
  if (status === 429) return "Too many requests. Please wait a minute and try again.";
  if (status === 401) return "Your session has ended. Please sign in again.";
  if (status === 403) return "You do not have permission to do that.";
  if (status === 404) return "We could not find what you asked for.";
  if (status >= 500) return "The service had a problem. Please try again shortly.";
  return "The request could not be completed.";
}

async function parseError(response: Response): Promise<ApiError> {
  let detail: unknown;
  try {
    detail = (await response.json())?.detail;
  } catch {
    detail = undefined;
  }
  return new ApiError(readableDetail(detail, response.status), response.status);
}

async function send(path: string, init: RequestInit = {}, auth = true): Promise<Response> {
  if (!API_CONFIGURED) throw new ApiError(NOT_CONFIGURED_MESSAGE, 0);
  const headers = new Headers(init.headers);
  const token = currentToken();
  if (auth && token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Cannot reach the server. Check your internet connection and try again.", 0);
  }
  if (!response.ok) {
    const error = await parseError(response);
    if (response.status === 401 && token) {
      clearToken();
      sessionExpiredListeners.forEach((listener) => listener());
    }
    throw error;
  }
  return response;
}

function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

async function readJson<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  get: async <T>(path: string): Promise<T> => readJson<T>(await send(path)),
  post: async <T>(path: string, body?: unknown): Promise<T> => readJson<T>(await send(path, jsonInit("POST", body))),
  put: async <T>(path: string, body?: unknown): Promise<T> => readJson<T>(await send(path, jsonInit("PUT", body))),
  patch: async <T>(path: string, body?: unknown): Promise<T> => readJson<T>(await send(path, jsonInit("PATCH", body))),
  del: async <T>(path: string): Promise<T> => readJson<T>(await send(path, { method: "DELETE" })),
  /** Public endpoints: never attach a token and never treat 401 as an expired session. */
  publicGet: async <T>(path: string): Promise<T> => readJson<T>(await send(path, {}, false)),
  /** GET that also returns the X-Total-Count header used for pagination. */
  getPage: async <T>(path: string): Promise<{ items: T[]; total: number }> => {
    const response = await send(path);
    const items = (await response.json()) as T[];
    const header = Number(response.headers.get("X-Total-Count"));
    return { items, total: Number.isFinite(header) && header > 0 ? header : items.length };
  },
  upload: async <T>(path: string, file: File): Promise<T> => {
    const form = new FormData();
    form.append("file", file);
    return readJson<T>(await send(path, { method: "POST", body: form }));
  },
};

/** Download an authenticated file and hand it to the browser. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const response = await send(path);
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = match?.[1] ?? fallbackName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Open an authenticated image/PDF in a new tab. */
export async function openFile(path: string): Promise<void> {
  const response = await send(path);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank", "noopener");
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export function errorMessage(caught: unknown, fallback = "Something went wrong. Please try again."): string {
  return caught instanceof Error && caught.message ? caught.message : fallback;
}
