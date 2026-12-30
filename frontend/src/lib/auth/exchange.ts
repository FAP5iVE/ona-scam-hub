import "server-only";
import { type NextRequest, NextResponse } from "next/server";
import { fetchSession, requestId } from "@/lib/api/server";
import { clearSessionCookies, setSessionCookies } from "@/lib/auth/cookies";
import { Session, SignIn } from "@/lib/schemas/auth";
import { ErrorEnvelope, errorStatus } from "@/lib/schemas/common";
import { authCopy, copy } from "@/lib/copy";

function remaining(token: string) {
  const parts = token.split(".");
  if (parts.length !== 3 || !parts[1]) throw new Error("Invalid session");
  const payload: unknown = JSON.parse(
    Buffer.from(parts[1], "base64url").toString("utf8"),
  );
  if (
    typeof payload !== "object" ||
    payload === null ||
    !("exp" in payload) ||
    typeof payload.exp !== "number" ||
    !Number.isSafeInteger(payload.exp)
  )
    throw new Error("Invalid session expiry");
  return payload.exp - Math.ceil(Date.now() / 1000);
}

export function sessionRoute(operation: "login" | "register" | "logout") {
  return async (request: NextRequest) => {
    const id = requestId(request.headers);
    const headers = { "X-Request-ID": id, "Cache-Control": "no-store" };
    const refuse = (code: keyof typeof errorStatus, retryAfter?: string) =>
      NextResponse.json(
        {
          error: {
            code,
            message: operation === "login" ? authCopy.loginFailed : copy.error,
            request_id: id,
          },
        },
        {
          status: errorStatus[code],
          headers: retryAfter
            ? { ...headers, "Retry-After": retryAfter }
            : headers,
        },
      );
    const { NEXT_PUBLIC_SITE_URL: site } = process.env;
    if (!site || request.headers.get("Origin") !== site)
      return refuse("forbidden");

    const send = async (body: unknown) =>
      fetchSession(operation, {
        requestId: id,
        incoming: request.headers,
        body: new Response(JSON.stringify(body)).body,
        signal: request.signal,
      });
    if (operation === "logout") {
      const token = request.cookies.get("ona_rt")?.value;
      const response = new NextResponse(null, { status: 204, headers });
      if (token) {
        // Local sign-out still succeeds when revocation cannot reach the API.
        await send({ refresh_token: token }).catch(() => undefined);
      }
      clearSessionCookies(response.cookies);
      return response;
    }

    if (
      request.headers
        .get("Content-Type")
        ?.split(";")[0]
        ?.trim()
        .toLowerCase() !== "application/json"
    )
      return refuse("validation_error");
    const input = SignIn.safeParse(await request.json().catch(() => null));
    if (!input.success) return refuse("validation_error");

    try {
      const upstream = await send(input.data);
      if (!upstream.ok) {
        const parsed = ErrorEnvelope.safeParse(await upstream.json());
        if (!parsed.success) return refuse("unavailable");
        const code = parsed.data.error.code;
        if (errorStatus[code] !== upstream.status) return refuse("unavailable");
        const wait = upstream.headers.get("Retry-After");
        return refuse(
          code,
          code === "rate_limited" && wait && /^[0-9]+$/.test(wait)
            ? wait
            : undefined,
        );
      }
      const status = operation === "register" ? 201 : 200;
      if (upstream.status !== status)
        throw new Error("Unexpected session status");
      const session = Session.parse(await upstream.json());
      const response = NextResponse.json(session.user, { status, headers });
      setSessionCookies(response.cookies, {
        access_token: session.access_token,
        refresh_token: session.refresh_token,
        accessSeconds: remaining(session.access_token),
        refreshSeconds: remaining(session.refresh_token),
      });
      return response;
    } catch {
      return refuse("unavailable");
    }
  };
}
