export type Role = "MEDICAL_OFFICER" | "NURSE";

export interface PHC {
  id: string;
  code: string;
  name: string;
  district: string;
  state: string;
}

export interface User {
  id: string;
  employee_code: string;
  full_name: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  phc_ids: string[];
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  must_change_password: boolean;
  user: User;
}

export interface MeResponse {
  user: User;
  phcs: PHC[];
}

const API_BASE = "/api";
const REFRESH_KEY = "coldchain.refresh";

let accessToken: string | null = null;
let refreshToken: string | null = localStorage.getItem(REFRESH_KEY);

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function storeTokens(pair: TokenPair | null): void {
  if (pair) {
    accessToken = pair.access_token;
    refreshToken = pair.refresh_token;
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  } else {
    accessToken = null;
    refreshToken = null;
    localStorage.removeItem(REFRESH_KEY);
  }
}

export function hasStoredSession(): boolean {
  return refreshToken !== null;
}

async function readError(response: Response): Promise<ApiError> {
  let code = "REQUEST_FAILED";
  let message = "The request failed. Try again.";
  try {
    const body = (await response.json()) as { detail?: unknown };
    const detail = body.detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (detail && typeof detail === "object") {
      const shaped = detail as { code?: string; message?: string };
      code = shaped.code ?? code;
      message = shaped.message ?? message;
    }
  } catch {
    // Keep the default message when the body is not JSON.
  }
  return new ApiError(response.status, code, message);
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retry = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (response.status === 401 && retry && refreshToken) {
    try {
      await refreshSession();
      return await apiRequest<T>(path, options, false);
    } catch {
      storeTokens(null);
    }
  }

  if (!response.ok) {
    throw await readError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function login(employeeCode: string, password: string): Promise<TokenPair> {
  const pair = await apiRequest<TokenPair>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ employee_code: employeeCode, password }) },
    false,
  );
  storeTokens(pair);
  return pair;
}

export async function refreshSession(): Promise<TokenPair> {
  if (!refreshToken) {
    throw new ApiError(401, "NO_SESSION", "Sign in again.");
  }
  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!response.ok) {
    throw await readError(response);
  }
  const pair = (await response.json()) as TokenPair;
  storeTokens(pair);
  return pair;
}

export async function logout(): Promise<void> {
  const token = refreshToken;
  try {
    if (token) {
      await apiRequest<void>("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: token }),
      });
    }
  } catch {
    // The local session is cleared even when the server call fails.
  } finally {
    storeTokens(null);
  }
}

export async function changePassword(current: string, next: string): Promise<TokenPair> {
  const pair = await apiRequest<TokenPair>("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: current, new_password: next }),
  });
  storeTokens(pair);
  return pair;
}

export async function fetchMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>("/auth/me");
}
