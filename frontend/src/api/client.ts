function normalizeApiBase(rawValue?: string): string {
  const cleaned = (rawValue ?? "").trim().replace(/\/+$/, "");
  if (!cleaned) return "/api/v1";
  if (cleaned.startsWith("http://") || cleaned.startsWith("https://")) {
    return cleaned.endsWith("/api/v1") ? cleaned : `${cleaned}/api/v1`;
  }
  return cleaned;
}

const API_BASE = normalizeApiBase(import.meta.env.VITE_API_BASE_URL);
export const AUTH_TOKEN_KEY = "buildwise_access_token";
export const AUTH_UNAUTHORIZED_EVENT = "buildwise:unauthorized";

function notifyUnauthorized(): void {
  setStoredToken(null);
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_UNAUTHORIZED_EVENT));
  }
}

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
  } else {
    localStorage.removeItem(AUTH_TOKEN_KEY);
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers);

  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const payload = await response.json();
      if (typeof payload?.detail === "string") {
        detail = payload.detail;
      } else if (Array.isArray(payload?.errors) && payload.errors.length > 0) {
        detail = payload.errors[0]?.msg ?? detail;
      }
      code = payload?.code;
    } catch {
      // Non-JSON error body
    }
    if (response.status === 401) {
      notifyUnauthorized();
    }
    throw new ApiError(detail, response.status, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function downloadAuthenticatedBlob(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(`${API_BASE}${path}`, { headers });
  if (!response.ok) {
    if (response.status === 401) {
      notifyUnauthorized();
    }
    throw new ApiError("Failed to download report", response.status);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export function getApiBaseUrl(): string {
  return API_BASE;
}

export function resolveApiUrl(pathOrApiUrl: string): string {
  if (pathOrApiUrl.startsWith("http://") || pathOrApiUrl.startsWith("https://")) {
    return pathOrApiUrl;
  }
  if (pathOrApiUrl.startsWith("/api/v1/")) {
    return `${API_BASE}${pathOrApiUrl.slice("/api/v1".length)}`;
  }
  return `${API_BASE}${pathOrApiUrl.startsWith("/") ? pathOrApiUrl : `/${pathOrApiUrl}`}`;
}
