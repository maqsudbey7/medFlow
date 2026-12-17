let csrfToken = "";
export const setCsrfToken = (value: string) => { csrfToken = value; };

export const csrfHeader = (): Record<string, string> => ({ "X-CSRF-Token": csrfToken });

export class ApiError extends Error {
  constructor(public status: number, public code: string, public details: Record<string, unknown>) {
    super(code);
  }
}

export async function api<T = void>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "same-origin",
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(method === "GET" ? {} : { "X-CSRF-Token": csrfToken }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", {});
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/me" && path !== "/auth/login") {
      window.dispatchEvent(new Event("medflow:unauthorized"));
    }
    throw new ApiError(response.status, data?.error?.code ?? "internal_error", data?.error?.details ?? {});
  }
  return data as T;
}
