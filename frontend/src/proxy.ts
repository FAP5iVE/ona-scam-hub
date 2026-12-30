import { randomBytes } from "node:crypto";
import { type NextRequest, NextResponse } from "next/server";

const restrictedDocument = [
  "default-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join("; ");

export function proxy(request: NextRequest) {
  const isApi =
    request.nextUrl.pathname === "/api" ||
    request.nextUrl.pathname.startsWith("/api/");
  const response = isApi ? NextResponse.next() : applyPagePolicy(request);
  if (isApi)
    response.headers.set("Content-Security-Policy", restrictedDocument);

  const mode = process.env["APP_ENV"];
  if (mode === "demo" || mode === "prod")
    response.headers.set("Strict-Transport-Security", "max-age=31536000");
  return response;
}

function applyPagePolicy(request: NextRequest) {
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
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  headers.set("x-nonce", nonce);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static(?:/|$)|_next/image(?:/|$)|favicon\\.ico$).*)"],
};
