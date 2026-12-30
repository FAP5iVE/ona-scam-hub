import type { NextRequest } from "next/server";
import { approvedRoute } from "@/lib/api/routes";
import { fetchApi, requestId } from "@/lib/api/server";
import { errorStatus } from "@/lib/schemas/common";

export const maxDuration = 100;

async function proxy(request: NextRequest) {
  const id = requestId(request.headers);
  const headers = new Headers({
    "X-Request-ID": id,
    "Cache-Control": "no-store",
  });
  function refuse(
    code: "forbidden" | "not_found" | "validation_error" | "unavailable",
  ) {
    return Response.json(
      {
        error: {
          code,
          message: "Request could not be completed.",
          request_id: id,
        },
      },
      { status: errorStatus[code], headers },
    );
  }
  const { method, nextUrl } = request;
  const path = nextUrl.pathname.slice("/api/proxy".length);
  if (!approvedRoute(method, path, nextUrl.searchParams))
    return refuse("not_found");

  // Next can supply an empty stream for a bodyless POST on the wire.
  const body =
    request.headers.get("Content-Length") === "0" ? null : request.body;
  if (method !== "GET") {
    // A direct NEXT_PUBLIC_ lookup is frozen by Next at build time.
    const { NEXT_PUBLIC_SITE_URL: site } = process.env;
    if (!site || request.headers.get("Origin") !== site)
      return refuse("forbidden");
    if (
      body &&
      request.headers
        .get("Content-Type")
        ?.split(";")[0]
        ?.trim()
        .toLowerCase() !== "application/json"
    ) {
      return refuse("validation_error");
    }
  }

  try {
    const response = await fetchApi(path + nextUrl.search, {
      method,
      requestId: id,
      accessToken: request.cookies.get("ona_at")?.value,
      incoming: request.headers,
      body,
      signal: request.signal,
    });
    for (const name of ["X-Request-ID", "Content-Type", "Retry-After"]) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(response.body, { status: response.status, headers });
  } catch {
    return refuse("unavailable");
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH };
