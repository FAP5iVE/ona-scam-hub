import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { expect, it } from "vitest";
import { z } from "zod";
import { ApiError } from "@/lib/api/errors";
import { Appeal, AppealPage } from "@/lib/schemas/appeal";
import { Session, User } from "@/lib/schemas/auth";
import {
  Accepted,
  BrandList,
  ErrorEnvelope,
  Health,
  Pending,
  Readiness,
  TagList,
} from "@/lib/schemas/common";
import { FlagPage, LookupResponse } from "@/lib/schemas/identifier";
import { Merchant, MerchantSelf } from "@/lib/schemas/merchant";
import {
  Analytics,
  AuditPage,
  QueueClaim,
  QueueCounts,
} from "@/lib/schemas/moderation";
import { Report, ReportPage } from "@/lib/schemas/report";
import { Review, ReviewPage } from "@/lib/schemas/review";

const schemas: Record<string, z.ZodType> = {
  Health,
  Readiness,
  Lookup: LookupResponse,
  TagList,
  BrandList,
  FlagPage,
  Report,
  ReportPage,
  User,
  Session,
  Accepted,
  QueueCounts,
  QueueClaim,
  Appeal,
  AppealPage,
  Merchant,
  MerchantSelf,
  Pending,
  Review,
  ReviewPage,
  Analytics,
  AuditPage,
};
const contracts = join(process.cwd(), "..", "contracts");
const readJson = (path: string): unknown =>
  JSON.parse(readFileSync(path, "utf8"));
const errorCodes = z.object({
  properties: z.object({
    error: z.object({
      properties: z.object({ code: z.object({ enum: z.array(z.string()) }) }),
    }),
  }),
});
const reference = z.object({ $ref: z.string() });
const responseType = z.union([
  reference,
  z.object({ allOf: z.tuple([reference, errorCodes]) }),
]);
const response = z.object({
  content: z
    .object({ "application/json": z.object({ schema: responseType }) })
    .optional(),
});
const operation = z.object({
  operationId: z.string(),
  "x-roles": z.array(z.string()),
  responses: z.record(z.string(), response),
});
const paths = z
  .object({ paths: z.record(z.string(), z.record(z.string(), operation)) })
  .parse(readJson(join(contracts, "openapi.v1.yaml"))).paths;
const declaredOperations = Object.values(paths).flatMap((path) =>
  Object.values(path),
);
const operations = new Map(
  declaredOperations.map((op) => [op.operationId, op.responses]),
);
const privacyOperations = new Set([
  ...declaredOperations
    .filter((op) => op["x-roles"].includes("public"))
    .map((op) => op.operationId),
  "createReport",
  "myReports",
  "retractReport",
]);
const backendSessions = new Set(["register", "login", "refresh"]);
const sessionTokens = new Set(["access_token", "refresh_token"]);
const privateFields = new Set([
  "claim_token",
  "contact",
  "contact_details",
  "email",
  "identifier_id",
  "identifier_value",
  "lookup_key",
  "normalized_value",
  "otp",
  "password",
  "password_hash",
  "phone",
  "phone_normalized",
  "reporter_id",
  "reviewer_id",
]);
const fullSyntheticPhone = /\+265000000\d{3}(?!\d)/;

function checkPrivateFields(
  body: unknown,
  operationId: string,
  allowSessionTokens = backendSessions.has(operationId),
): void {
  if (typeof body === "string") {
    expect(fullSyntheticPhone.test(body), operationId).toBe(false);
  }
  if (typeof body !== "object" || body === null) return;
  for (const [name, value] of Object.entries(body)) {
    expect(privateFields.has(name), operationId).toBe(false);
    if (!allowSessionTokens) {
      expect(sessionTokens.has(name), operationId).toBe(false);
    }
    checkPrivateFields(value, operationId, false);
  }
}

const fixtures = join(contracts, "fixtures");
const fixture = z.strictObject({
  status: z.int(),
  headers: z.record(z.string(), z.string()),
  body: z.unknown(),
});
const cases = readdirSync(fixtures, { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .flatMap(({ name: operationId }) =>
    readdirSync(join(fixtures, operationId))
      .filter((file) => file.endsWith(".json"))
      .map((file) => ({
        operationId,
        file,
        ...fixture.parse(readJson(join(fixtures, operationId, file))),
      })),
  );

it("has a fixture for each declared success status", () => {
  expect(new Set(cases.map((row) => row.operationId))).toEqual(
    new Set(operations.keys()),
  );
  for (const [operationId, responses] of operations) {
    for (const code of Object.keys(responses).filter((status) =>
      status.startsWith("2"),
    )) {
      expect(
        cases.some(
          (row) =>
            row.operationId === operationId && row.status === Number(code),
        ),
        operationId,
      ).toBe(true);
    }
  }
});

it.each(cases)(
  "$operationId/$file matches its declared response",
  ({ operationId, status, headers, body }) => {
    if (privacyOperations.has(operationId))
      checkPrivateFields(body, operationId);
    const declared = operations.get(operationId)?.[status];
    expect(declared).toBeDefined();
    if (status === 204) {
      expect(body).toBeNull();
      expect(declared?.content).toBeUndefined();
      return;
    }
    const shape = declared?.content?.["application/json"].schema;
    if (status >= 400) {
      if (!shape || !("allOf" in shape))
        throw new Error("Missing error schema for " + operationId);
      const failure = ApiError.fromResponse(
        status,
        body,
        headers["Retry-After"],
      );
      expect(failure).toBeInstanceOf(ApiError);
      if (!(failure instanceof ApiError)) throw failure;
      expect(shape.allOf[0].$ref).toBe("#/components/schemas/ErrorEnvelope");
      expect(shape.allOf[1].properties.error.properties.code.enum).toContain(
        failure.code,
      );
      expect(failure.status).toBe(status);
      expect(failure.requestId).toBe(headers["X-Request-ID"]);
      expect(body).toEqual({
        error: {
          code: failure.code,
          message: failure.message,
          request_id: failure.requestId,
          details: failure.details,
        },
      });
      expect(failure.retryAfterSeconds).toBe(
        status === 429 ? Number(headers["Retry-After"]) : undefined,
      );
      return;
    }
    const ref = shape && "$ref" in shape ? shape.$ref : undefined;
    const schema = schemas[ref?.split("/").at(-1) ?? ""];
    if (!schema) throw new Error("No success schema for " + operationId);
    expect(schema.parse(body)).toStrictEqual(body);
    expect(
      schema.safeParse({ ...Object(body), normalized_value: "private" })
        .success,
    ).toBe(false);
  },
);

const capturePath = process.env["ONA_QA04_CAPTURE"];
if (capturePath) {
  const captured = z
    .array(
      fixture.pick({ status: true, body: true }).extend({
        operationId: z.string(),
        case: z.string(),
        requestId: z.string().nullable(),
      }),
    )
    .parse(readJson(capturePath));

  it("covers every frozen operation and declared success status over real HTTP", () => {
    expect(new Set(captured.map((row) => row.operationId))).toEqual(
      new Set(operations.keys()),
    );
    expect(
      new Set(
        captured.map(({ operationId, status }) => operationId + "/" + status),
      ),
    ).toEqual(
      new Set(
        cases
          .filter(
            ({ status, operationId }) =>
              status < 300 ||
              (operationId === "readEvidence" && status === 404),
          )
          .map(({ operationId, status }) => operationId + "/" + status),
      ),
    );
  });

  function checkShape(actual: unknown, sample: unknown, at: string): void {
    if (Array.isArray(actual) && Array.isArray(sample)) {
      if (sample.length > 0) expect(actual.length, at).toBeGreaterThan(0);
      for (const member of actual) {
        if (sample.length > 0) checkShape(member, sample[0], at + "[]");
      }
      return;
    }
    const object = z.record(z.string(), z.unknown());
    const left = object.safeParse(actual);
    const right = object.safeParse(sample);
    if (left.success && right.success) {
      for (const [name, value] of Object.entries(left.data)) {
        expect(Object.hasOwn(right.data, name), at + "." + name).toBe(true);
        checkShape(value, right.data[name], at + "." + name);
      }
      return;
    }
    expect(actual === null ? "null" : typeof actual, at).toBe(
      sample === null ? "null" : typeof sample,
    );
  }

  it.each(captured)(
    "real $operationId/$case matches strict schema and fixture shape",
    ({ operationId, case: variant, status, body, requestId }) => {
      if (privacyOperations.has(operationId))
        checkPrivateFields(body, operationId);
      const sample = cases.find(
        (row) =>
          row.operationId === operationId && row.file === variant + ".json",
      );
      expect(sample?.status).toBe(status);
      expect(typeof requestId).toBe("string");
      if (status === 204) {
        expect(body).toBeNull();
        return;
      }
      const declared =
        operations.get(operationId)?.[status]?.content?.["application/json"]
          .schema;
      if (status >= 400) {
        const error = ErrorEnvelope.safeParse(body);
        expect(error.success).toBe(true);
        if (!error.success || !declared || !("allOf" in declared))
          throw new Error("Unexpected error response");
        expect(error.data.error.request_id === requestId).toBe(true);
        expect(
          declared.allOf[1].properties.error.properties.code.enum,
        ).toContain(error.data.error.code);
        const fixtureError = ErrorEnvelope.parse(sample?.body);
        expect(error.data.error.code).toBe(fixtureError.error.code);
      } else {
        const ref = declared && "$ref" in declared ? declared.$ref : undefined;
        const schema = schemas[ref?.split("/").at(-1) ?? ""];
        if (!schema)
          throw new Error("Missing live response schema for " + operationId);
        expect(schema.safeParse(body).success).toBe(true);
      }
      if (operationId === "lookup" || operationId === "claimQueue") {
        const key = operationId === "lookup" ? "status" : "kind";
        const record = z.record(z.string(), z.unknown());
        expect(record.parse(body)[key]).toBe(record.parse(sample?.body)[key]);
      }
      checkShape(body, sample?.body, operationId);
    },
  );
}
