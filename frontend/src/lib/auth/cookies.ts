import "server-only";
import type { NextResponse } from "next/server";

type CookieJar = NextResponse["cookies"];
type Tokens = {
  access_token: string;
  refresh_token: string;
  accessSeconds: number;
  refreshSeconds: number;
};

function flags(maxAge: number) {
  const mode = process.env["APP_ENV"];
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    secure: mode !== "test" && mode !== "dev",
    maxAge,
  };
}

function lifetime(
  seconds: number,
  setting: string | undefined,
  fallback: number,
  unit: number,
) {
  const cap = Number(setting || fallback);
  if (
    !Number.isSafeInteger(cap) ||
    cap <= 0 ||
    !Number.isSafeInteger(seconds) ||
    seconds <= 0
  ) {
    throw new Error("Invalid session lifetime");
  }
  return Math.min(seconds, cap * unit);
}

export function setSessionCookies(jar: CookieJar, tokens: Tokens) {
  const access = lifetime(
    tokens.accessSeconds,
    process.env["ACCESS_TOKEN_TTL_MINUTES"],
    15,
    60,
  );
  const refresh = lifetime(
    tokens.refreshSeconds,
    process.env["REFRESH_TOKEN_TTL_DAYS"],
    14,
    86400,
  );
  jar.set("ona_at", tokens.access_token, flags(access));
  jar.set("ona_rt", tokens.refresh_token, flags(refresh));
}

export function clearSessionCookies(jar: CookieJar) {
  jar.set("ona_at", "", flags(0));
  jar.set("ona_rt", "", flags(0));
}
