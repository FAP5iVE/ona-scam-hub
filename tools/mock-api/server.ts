import { randomUUID } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { createServer, type IncomingMessage } from "node:http";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const contracts = fileURLToPath(new URL("../../contracts/", import.meta.url));
const contract: {
  paths: Record<string, Record<string, { operationId: string }>>;
} = JSON.parse(readFileSync(join(contracts, "openapi.v1.yaml"), "utf8"));

type Fixture = {
  status: number;
  headers: Record<string, string>;
  body?: {
    error?: { request_id: string };
    items?: { kind?: string }[];
  };
};

// The URL and case selector only index loaded fixtures. Neither is a file path.
const routes = Object.entries(contract.paths).flatMap(([path, operations]) =>
  Object.entries(operations).map(([method, { operationId }]) => {
    const directory = join(contracts, "fixtures", operationId);
    const cases = new Map<string, Fixture>();
    for (const file of readdirSync(directory)) {
      if (!file.endsWith(".json")) continue;
      cases.set(
        file.slice(0, -5),
        JSON.parse(readFileSync(join(directory, file), "utf8")),
      );
    }
    const pattern = path
      .replace("{id}", "[1-9][0-9]{0,18}")
      .replace("{slug}", "[a-z0-9-]{3,48}");
    return {
      operationId,
      method: method.toUpperCase(),
      path: new RegExp("^/api/v1" + pattern + "$"),
      cases,
    };
  }),
);

function mockToken(seconds: number) {
  const payload = Buffer.from(
    JSON.stringify({ exp: Math.floor(Date.now() / 1000) + seconds }),
  ).toString("base64url");
  return "eyJhbGciOiJub25lIn0." + payload + ".mock-only";
}

async function requestBody(request: IncomingMessage) {
  let raw = "";
  for await (const chunk of request) {
    raw += chunk;
    if (raw.length > 4096) throw new Error("Mock request too large");
  }
  return raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
}

export function createMockApi() {
  type Claim = { moderator: string; token: string };
  const legacyClaims = new Map<string, Claim>();
  const waveFiveClaims = new Map<string, Claim>();
  const queueIds: Record<string, string[]> = {
    report: ["22", "23"],
    appeal: ["24"],
    merchant_verification: ["25"],
    review_comment: ["26"],
  };
  return createServer(async (request, response) => {
    const [path = "", query] = (request.url ?? "").split("?", 2);
    const route = routes.find(
      (entry) => entry.method === request.method && entry.path.test(path),
    );
    const name = request.headers["x-mock-case"] ?? "success";
    const waveFiveModerator = name === "wave-five-moderator";
    const claims = waveFiveModerator ? waveFiveClaims : legacyClaims;
    const moderator = waveFiveModerator
      ? "34"
      : name === "moderator-one"
        ? "31"
        : name === "moderator-two"
          ? "32"
          : null;
    const user = moderator
      ? { id: moderator, role: "moderator", phone_verified: true }
      : name === "merchant"
        ? { id: "22", role: "merchant", phone_verified: true }
        : name === "administrator"
          ? { id: "33", role: "admin", phone_verified: true }
          : null;
    const fixture =
      typeof name === "string" &&
      route?.cases.get(user ? "success" : name);
    if (user && route && fixture) {
      const send = (status: number, body?: unknown) => {
        response.writeHead(status, {
          ...fixture.headers,
          "Cache-Control": "no-store",
        });
        response.end(status === 204 ? undefined : JSON.stringify(body));
      };

      if (route.operationId === "login") {
        request.resume();
        send(200, {
          user,
          token_type: "bearer",
          access_token: mockToken(900),
          refresh_token: mockToken(1209600),
        });
        return;
      }
      if (route.operationId === "me") {
        request.resume();
        send(200, user);
        return;
      }
      if (moderator && route.operationId === "queueCounts") {
        request.resume();
        send(200, {
          counts: Object.entries(queueIds).map(([kind, ids]) => ({
            kind,
            available: ids.filter((id) => !claims.has(id)).length,
          })),
        });
        return;
      }
      if (moderator && route.operationId === "claimQueue") {
        try {
          const body = await requestBody(request);
          const kind = String(body["kind"]);
          const ids = Object.hasOwn(queueIds, kind)
            ? queueIds[kind]
            : undefined;
          const id = ids?.find((item) => !claims.has(item));
          if (!id) {
            send(204);
            return;
          }
          const token = randomUUID();
          claims.set(id, { moderator, token });
          send(200, {
            ...route.cases.get(
              kind === "report" ? "success" : "success_" + kind,
            )?.body,
            kind,
            id,
            claim_token: token,
            claim_expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
            summary: "Synthetic " + kind.replaceAll("_", " ") + " " + id,
          });
        } catch {
          send(400, {
            error: {
              code: "validation_error",
              message: "Invalid mock request",
              request_id: "mock-claim",
            },
          });
        }
        return;
      }
      if (
        moderator &&
        (route.operationId === "releaseQueue" ||
          [
            "decideReport",
            "decideAppeal",
            "decideMerchantVerification",
            "decideReview",
          ].includes(route.operationId))
      ) {
        try {
          const body = await requestBody(request);
          const id =
            route.operationId === "releaseQueue"
              ? String(body["id"])
              : path.split("/").at(-2)!;
          if (
            claims.get(id)?.moderator !== moderator ||
            claims.get(id)?.token !== body["claim_token"]
          ) {
            send(409, {
              error: {
                code: "claim_conflict",
                message: "Claim no longer available",
                request_id: "mock-conflict",
              },
            });
            return;
          }
          claims.delete(id);
          send(204);
        } catch {
          send(400, {
            error: {
              code: "validation_error",
              message: "Invalid mock request",
              request_id: "mock-release",
            },
          });
        }
        return;
      }
    }
    request.resume();
    if (!fixture) {
      response.writeHead(404).end();
      return;
    }
    const { status, headers, body } = fixture;
    const supplied = request.headers["x-request-id"];
    const id =
      typeof supplied === "string" && /^[\w-]{1,64}$/.test(supplied)
        ? supplied
        : headers["X-Request-ID"]!;
    response.writeHead(status, { ...headers, "X-Request-ID": id });
    const kind = new URLSearchParams(query).get("kind");
    let payload = body;
    if (body?.error) {
      payload = { error: { ...body.error, request_id: id } };
    } else if (route?.operationId === "listTags" && kind && body?.items) {
      payload = {
        ...body,
        items: body.items.filter((tag) => tag.kind === kind),
      };
    }
    const session =
      status < 300 &&
      route &&
      ["register", "login", "refresh"].includes(route.operationId)
        ? {
            ...payload,
            access_token: mockToken(900),
            refresh_token: mockToken(1209600),
          }
        : payload;
    response.end(status === 204 ? undefined : JSON.stringify(session));
  });
}

if (import.meta.main) {
  createMockApi().listen(Number(process.argv[2] ?? "4010"), "127.0.0.1");
}
