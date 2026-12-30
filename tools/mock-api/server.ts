import { readFileSync, readdirSync } from "node:fs";
import { createServer } from "node:http";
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

export function createMockApi() {
  return createServer((request, response) => {
    request.resume();
    const [path = "", query] = (request.url ?? "").split("?", 2);
    const route = routes.find(
      (entry) => entry.method === request.method && entry.path.test(path),
    );
    const name = request.headers["x-mock-case"] ?? "success";
    const fixture = typeof name === "string" && route?.cases.get(name);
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
      payload = { ...body, items: body.items.filter((tag) => tag.kind === kind) };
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
