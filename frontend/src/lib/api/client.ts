import type { z } from "zod";
import { getQueryClient } from "@/lib/query/provider";
import { ApiError } from "./errors";
import { approvedRoute } from "./routes";

export const sessionEndedEvent = "ona-session-ended";

type BrowserRequest = {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  signal?: AbortSignal;
};

export async function apiRequest<T>(
  path: string,
  schema: z.ZodType<T>,
  options: BrowserRequest = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const [pathname, query] = path.split("?", 2);
  if (
    !pathname ||
    path.includes("#") ||
    !approvedRoute(method, pathname, new URLSearchParams(query))
  ) {
    throw new Error("Invalid API request");
  }
  const response = await fetch("/api/proxy" + path, {
    method,
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    signal: options.signal ?? null,
    ...(options.body === undefined
      ? {}
      : {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(options.body),
        }),
  });
  if (
    response.headers.get("X-Ona-Session") === "ended" &&
    typeof window !== "undefined"
  ) {
    getQueryClient().clear();
    window.dispatchEvent(new Event(sessionEndedEvent));
  }
  let payload: unknown;
  if (response.status !== 204) {
    try {
      payload = await response.json();
    } catch {
      throw new Error("Unexpected API response");
    }
  }
  if (!response.ok) {
    throw ApiError.fromResponse(
      response.status,
      payload,
      response.headers.get("Retry-After"),
    );
  }
  const parsed = schema.safeParse(payload);
  if (!parsed.success) throw new Error("Unexpected API response");
  return parsed.data;
}
