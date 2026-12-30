import "server-only";
import { isIP } from "node:net";
import { approvedRoute } from "./routes";

const wakeTimeout = 90_000;

export function requestId(headers: Headers) {
  const supplied = headers.get("X-Request-ID");
  return supplied && /^[\w-]{1,64}$/.test(supplied)
    ? supplied
    : crypto.randomUUID();
}

type Upstream = {
  method?: string;
  requestId: string;
  accessToken?: string | undefined;
  incoming?: Headers;
  body?: ReadableStream<Uint8Array> | null;
  signal?: AbortSignal;
};

type SessionOperation = "login" | "register" | "logout" | "refresh";

export function fetchSession(operation: SessionOperation, options: Upstream) {
  return fetchUpstream(
    "/auth/" + operation,
    { ...options, method: "POST" },
    true,
  );
}

export function fetchApi(path: string, options: Upstream) {
  return fetchUpstream(path, options, false);
}

function fetchUpstream(path: string, options: Upstream, session: boolean) {
  const origin = new URL(process.env["API_BASE_URL"] ?? "");
  const method = options.method ?? "GET";
  const url = new URL("/api/v1" + path, origin);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(origin.hostname);
  if (
    (origin.protocol !== "https:" && !(local && origin.protocol === "http:")) ||
    origin.pathname !== "/" ||
    origin.search ||
    origin.hash ||
    origin.username ||
    origin.password ||
    (!session &&
      !approvedRoute(method, path.split("?", 1)[0] ?? "", url.searchParams))
  )
    throw new Error("Invalid backend request");

  const headers = new Headers({ "X-Request-ID": options.requestId });
  if (options.body) headers.set("Content-Type", "application/json");
  if (options.accessToken)
    headers.set("Authorization", "Bearer " + options.accessToken);

  // Vercel overwrites this header at ingress. A local HTTP client can forge it.
  const address = options.incoming?.get("x-vercel-forwarded-for");
  if (process.env["VERCEL"] === "1" && address && isIP(address)) {
    const secret = process.env["PROXY_SHARED_SECRET"];
    if (!secret) throw new Error("Proxy authentication is missing");
    headers.set("X-Forwarded-For", address);
    headers.set("X-Proxy-Auth", secret);
  }
  const fixture = options.incoming?.get("X-Mock-Case");
  if (local && process.env["APP_ENV"] === "test" && fixture)
    headers.set("X-Mock-Case", fixture);

  const timeout = AbortSignal.timeout(wakeTimeout);
  const init: RequestInit & { duplex: "half" } = {
    method,
    headers,
    body: options.body ?? null,
    duplex: "half",
    cache: "no-store",
    redirect: "error",
    signal: options.signal
      ? AbortSignal.any([options.signal, timeout])
      : timeout,
  };
  return fetch(url, init);
}
