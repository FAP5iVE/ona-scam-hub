import { randomBytes } from "node:crypto";
import { type NextRequest, NextResponse } from "next/server";
import { requestId } from "@/lib/api/server";
import { clearSessionCookies, setSessionCookies } from "@/lib/auth/cookies";
import { rolesFor } from "@/lib/auth/routes";
import { getSession, refreshSession } from "@/lib/auth/session";

const restrictedDocument = [
  "default-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join("; ");

export async function proxy(request: NextRequest) {
  const isApi =
    request.nextUrl.pathname === "/api" ||
    request.nextUrl.pathname.startsWith("/api/");
  const response = isApi ? NextResponse.next() : await pageResponse(request);
  if (isApi)
    response.headers.set("Content-Security-Policy", restrictedDocument);

  const mode = process.env["APP_ENV"];
  if (mode === "demo" || mode === "prod")
    response.headers.set("Strict-Transport-Security", "max-age=31536000");
  return response;
}

async function pageResponse(request: NextRequest) {
  const roles = rolesFor(request.nextUrl.pathname);
  const accessToken = request.cookies.get("ona_at")?.value;
  const refreshToken = request.cookies.get("ona_rt")?.value;
  const context = {
    requestId: requestId(request.headers),
    incoming: request.headers,
    signal: request.signal,
  };
  let session = null;
  let rotated: Awaited<ReturnType<typeof refreshSession>> | undefined;
  let clear = false;
  let attemptingRotation = false;
  try {
    const checked = accessToken ? await getSession(accessToken, context) : null;
    session = checked?.user ?? null;
    if (
      !session &&
      roles &&
      refreshToken &&
      (!accessToken || checked?.expired)
    ) {
      attemptingRotation = true;
      rotated = await refreshSession(refreshToken, context);
      session = rotated.user;
    } else if (accessToken && checked?.expired && !refreshToken) {
      clear = true;
    }
  } catch {
    clear = attemptingRotation;
  }

  const incoming = new Headers(request.headers);
  incoming.delete("x-ona-role");
  incoming.delete("x-ona-user-id");
  if (session) {
    incoming.set("x-ona-role", session.role);
    incoming.set("x-ona-user-id", session.id);
  }

  let response = applyPagePolicy(incoming);
  if (roles && (!session || !roles.includes(session.role))) {
    const { NEXT_PUBLIC_SITE_URL: configured } = process.env;
    const destination = new URL(
      session ? "/" : "/login",
      configured ?? request.nextUrl.origin,
    );
    if (!session)
      destination.searchParams.set("returnTo", request.nextUrl.pathname);
    const redirect = NextResponse.redirect(destination);
    const policy = response.headers.get("Content-Security-Policy");
    if (policy) redirect.headers.set("Content-Security-Policy", policy);
    response = redirect;
  }
  if (rotated) {
    try {
      setSessionCookies(response.cookies, rotated);
    } catch {
      const { NEXT_PUBLIC_SITE_URL: configured } = process.env;
      const login = new URL("/login", configured ?? request.nextUrl.origin);
      if (roles) login.searchParams.set("returnTo", request.nextUrl.pathname);
      const policy = response.headers.get("Content-Security-Policy");
      response = NextResponse.redirect(login);
      if (policy) response.headers.set("Content-Security-Policy", policy);
      clearSessionCookies(response.cookies);
    }
  } else if (clear) {
    clearSessionCookies(response.cookies);
  }
  return response;
}

function applyPagePolicy(incoming: Headers) {
  const nonce = randomBytes(16).toString("base64");
  const scriptDev =
    process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : "";
  const policy = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "' 'strict-dynamic'" + scriptDev,
    "style-src 'self' 'nonce-" + nonce + "'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  // The renderer reads the request policy. The browser enforces the response policy.
  const headers = new Headers(incoming);
  headers.set("Content-Security-Policy", policy);
  headers.set("x-nonce", nonce);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static(?:/|$)|_next/image(?:/|$)|favicon\\.ico$).*)"],
};
