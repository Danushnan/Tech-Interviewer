export const demoWorkspace = new URLSearchParams(window.location.search).get("demo") === "1";

export async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers = new Headers();
  if (demoWorkspace) headers.set("X-Prepwise-Demo", "1");
  if (body !== undefined && !(body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch("/api" + path, {
    method, headers, credentials: "same-origin",
    body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const detail = error?.detail;
    throw new Error(typeof detail === "string" ? detail : detail?.[0]?.msg ?? "The server could not complete this request. Please try again.");
  }
  return response.json();
}

export function learning<T>(path = "", method = "GET", body?: unknown) {
  return request<T>("/learning" + path, method, body);
}

export function displayDate(value: string, withYear = false) {
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short", day: "numeric", month: "short", ...(withYear ? { year: "numeric" } : {}),
  }).format(new Date(value.length === 10 ? value + "T12:00:00" : value));
}

export function formatTime(seconds: number) {
  return [Math.floor(seconds / 60), seconds % 60].map((part) => String(part).padStart(2, "0")).join(":");
}
