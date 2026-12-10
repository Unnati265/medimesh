const TOKEN_KEY = "medimesh_token";
const USER_KEY = "medimesh_user";

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const apiClient = {
  getStoredToken: () => localStorage.getItem(TOKEN_KEY),
  setStoredSession: (token: string, userJson: string) => {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, userJson);
  },
  clearStoredSession: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
  getStoredUserRaw: () => localStorage.getItem(USER_KEY),
};

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setStoredSession(token: string, userJson: string): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, userJson);
}
export function clearStoredSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUserRaw(): string | null {
  return localStorage.getItem(USER_KEY);
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const baseUrl = import.meta.env.VITE_API_BASE || "";
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${baseUrl}${path}`, { ...options, headers });
  const text = await res.text();
  let parsed: any = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!res.ok) {
    if (res.status === 401 && !path.includes("/api/auth/login")) {
      clearStoredSession();
    }
    const errObj = parsed?.error;
    throw new ApiError(
      res.status,
      errObj?.code || "HTTP_ERROR",
      errObj?.message || `Request failed (${res.status})`,
      errObj?.details
    );
  }

  return parsed as T;
}
