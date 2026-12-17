import type {
  AuthTokenResponse,
  AuthUser,
  LoginPayload,
  ProfileUpdatePayload,
  RegisterPayload,
} from "@/types/auth";

let inMemoryAccessToken: string | null = null;
let inFlightRefresh: Promise<AuthTokenResponse | null> | null = null;

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export function clearAccessToken(): void {
  inMemoryAccessToken = null;
}

async function parseJsonError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as {
      detail?: string | Array<{ msg?: string }>;
      error?: { message?: string };
    };
    if (typeof payload?.detail === "string" && payload.detail.trim()) {
      return payload.detail;
    }
    if (Array.isArray(payload?.detail) && payload.detail[0]?.msg) {
      return payload.detail[0].msg;
    }
    if (
      typeof payload?.error?.message === "string" &&
      payload.error.message.trim()
    ) {
      return payload.error.message;
    }
  } catch {
    // Ignore non-JSON body
  }
  return `Authentication failed (HTTP ${response.status}).`;
}

export async function registerUser(
  payload: RegisterPayload
): Promise<AuthTokenResponse> {
  const response = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseJsonError(response));
  }
  const data = (await response.json()) as AuthTokenResponse;
  setAccessToken(data.access_token);
  return data;
}

export async function loginUser(
  payload: LoginPayload
): Promise<AuthTokenResponse> {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseJsonError(response));
  }
  const data = (await response.json()) as AuthTokenResponse;
  setAccessToken(data.access_token);
  return data;
}

export async function refreshAccessToken(): Promise<AuthTokenResponse | null> {
  if (inFlightRefresh) {
    return inFlightRefresh;
  }

  inFlightRefresh = (async () => {
    try {
      const response = await fetch("/api/auth/refresh", {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        clearAccessToken();
        return null;
      }
      const data = (await response.json()) as AuthTokenResponse;
      setAccessToken(data.access_token);
      return data;
    } catch {
      clearAccessToken();
      return null;
    } finally {
      inFlightRefresh = null;
    }
  })();

  return inFlightRefresh;
}

export async function logoutUser(): Promise<void> {
  try {
    await fetch("/api/auth/logout", {
      method: "POST",
      credentials: "include",
    });
  } finally {
    clearAccessToken();
  }
}

export async function fetchCurrentUser(): Promise<AuthUser> {
  const token = getAccessToken();
  const response = await fetch("/api/auth/me", {
    method: "GET",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(await parseJsonError(response));
  }
  return (await response.json()) as AuthUser;
}

export async function updateCurrentUserProfile(
  payload: ProfileUpdatePayload
): Promise<AuthUser> {
  let token = getAccessToken();
  let response = await fetch("/api/auth/me", {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  if (response.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      token = refreshed.access_token;
      response = await fetch("/api/auth/me", {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        credentials: "include",
        body: JSON.stringify(payload),
      });
    }
  }

  if (!response.ok) {
    throw new Error(await parseJsonError(response));
  }
  return (await response.json()) as AuthUser;
}
