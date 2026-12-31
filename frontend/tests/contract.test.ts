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
  responses: z.record(z.string(), response),
});
const paths = z
  .object({ paths: z.record(z.string(), z.record(z.string(), operation)) })
  .parse(readJson(join(contracts, "openapi.v1.yaml"))).paths;
const operations = new Map(
  Object.values(paths)
    .flatMap((path) => Object.values(path))
    .map((op) => [op.operationId, op.responses]),
);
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
