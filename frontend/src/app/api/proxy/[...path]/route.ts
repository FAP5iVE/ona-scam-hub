import { type NextRequest, NextResponse } from "next/server";
import { clearSessionCookies, setSessionCookies } from "@/lib/auth/cookies";
import { authRejected, refreshSession } from "@/lib/auth/session";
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
    code:
      | "forbidden"
      | "not_found"
      | "validation_error"
      | "unavailable"
      | "auth_invalid",
  ) {
    return NextResponse.json(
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

  const protectedOperation =
    method === "GET"
      ? !(
          /^\/(health|ready|tags|brands|feed\/recent-flags)$/.test(path) ||
          /^\/merchants\/(?!me(?:\/|$))[a-z0-9-]+(?:\/reviews)?$/.test(path)
        )
      : path !== "/lookup" && path !== "/auth/otp/request";
  const accessToken = request.cookies.get("ona_at")?.value;
  const refreshToken = protectedOperation
    ? request.cookies.get("ona_rt")?.value
    : undefined;
  const replay = body && refreshToken ? request.clone().body : null;
  const context = {
    method,
    requestId: id,
    incoming: request.headers,
    signal: request.signal,
  };
  let rotated: Awaited<ReturnType<typeof refreshSession>> | undefined;
  let clear = false;
  function failSession(response: NextResponse) {
    clearSessionCookies(response.cookies);
    response.headers.set("X-Ona-Session", "ended");
    return response;
  }

  try {
    let response = await fetchApi(path + nextUrl.search, {
      ...context,
      accessToken,
      body: body ? request.body : null,
    });
    if (protectedOperation && (await authRejected(response))) {
      if (refreshToken) {
        void response.body?.cancel().catch(() => undefined);
        clear = true;
        rotated = await refreshSession(refreshToken, context);
        clear = false;
        response = await fetchApi(path + nextUrl.search, {
          ...context,
          accessToken: rotated.access_token,
          body: replay,
        });
        if (await authRejected(response)) clear = true;
      } else if (accessToken) {
        clear = true;
      }
    }
    if (clear) {
      void response.body?.cancel().catch(() => undefined);
      return failSession(refuse("auth_invalid"));
    }
    for (const name of ["X-Request-ID", "Content-Type", "Retry-After"]) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    const forwarded = new NextResponse(response.body, {
      status: response.status,
      headers,
    });
    if (rotated) setSessionCookies(forwarded.cookies, rotated);
    return forwarded;
  } catch {
    if (clear) return failSession(refuse("auth_invalid"));
    const unavailable = refuse("unavailable");
    if (rotated) {
      try {
        setSessionCookies(unavailable.cookies, rotated);
      } catch {
        return failSession(refuse("auth_invalid"));
      }
    }
    return unavailable;
  } finally {
    if (replay && !replay.locked) void replay.cancel().catch(() => undefined);
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH };
