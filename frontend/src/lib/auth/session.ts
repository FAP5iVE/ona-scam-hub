import "server-only";
import { fetchApi, fetchSession } from "@/lib/api/server";
import { Session, User } from "@/lib/schemas/auth";
import { ErrorEnvelope } from "@/lib/schemas/common";

type Context = { requestId: string; incoming: Headers; signal: AbortSignal };

export function remaining(token: string) {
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

export async function authRejected(response: Response) {
  if (response.status !== 401) return false;
  const error = ErrorEnvelope.safeParse(
    await response
      .clone()
      .json()
      .catch(() => null),
  );
  return error.success && error.data.error.code === "auth_invalid";
}

export async function getSession(accessToken: string, context: Context) {
  const response = await fetchApi("/auth/me", { ...context, accessToken });
  if (response.status === 200)
    return { user: User.parse(await response.json()), expired: false };
  const expired = await authRejected(response);
  void response.body?.cancel().catch(() => undefined);
  return { user: null, expired };
}

async function rotate(refreshToken: string, context: Context) {
  const response = await fetchSession("refresh", {
    requestId: context.requestId,
    incoming: context.incoming,
    body: new Response(JSON.stringify({ refresh_token: refreshToken })).body,
  });
  if (response.status !== 200) {
    void response.body?.cancel().catch(() => undefined);
    throw new Error("Session unavailable");
  }
  const session = Session.parse(await response.json());
  const accessSeconds = remaining(session.access_token);
  const refreshSeconds = remaining(session.refresh_token);
  if (accessSeconds <= 0 || refreshSeconds <= 0)
    throw new Error("Session unavailable");
  return { ...session, accessSeconds, refreshSeconds };
}

const rotations = new Map<string, ReturnType<typeof rotate>>();

export function refreshSession(refreshToken: string, context: Context) {
  const pending = rotations.get(refreshToken);
  if (pending) return pending;
  // Overlapping requests in this process share the single-use rotation.
  const rotation = rotate(refreshToken, context).finally(() =>
    rotations.delete(refreshToken),
  );
  rotations.set(refreshToken, rotation);
  return rotation;
}
