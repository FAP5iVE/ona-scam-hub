import { expect, it } from "vitest";
import type { z } from "zod";
import { ApiError } from "@/lib/api/errors";
import { AppealCreate, AppealStart } from "@/lib/schemas/appeal";
import {
  OtpVerify,
  Phone,
  Refresh,
  Session,
  SignIn,
  User,
} from "@/lib/schemas/auth";
import {
  Health,
  IdPath,
  PageQuery,
  TagQuery,
  Timestamp,
} from "@/lib/schemas/common";
import {
  IdentifierInput,
  LookupResponse,
  Flag,
} from "@/lib/schemas/identifier";
import {
  MerchantCreate,
  MerchantUpdate,
  SlugPath,
} from "@/lib/schemas/merchant";
import {
  AuditQuery,
  ChangeRole,
  Decision,
  Note,
  QueueClaimRequest,
  QueueReleaseRequest,
} from "@/lib/schemas/moderation";
import { ReportCreate } from "@/lib/schemas/report";
import { ReviewCreate, ReviewReply } from "@/lib/schemas/review";

const phone = "+265000000001";
const identifier = { type: "phone", value: phone };
const code = "012345";
const note = "Synthetic check";
const slug = "demo-shop";
const claim_token = "00000000-0000-4000-8000-000000000001";
const requests: [string, z.ZodType, object, object][] = [
  [
    "path ID",
    IdPath,
    { id: "9223372036854775807" },
    { id: "9223372036854775808" },
  ],
  ["page", PageQuery, { cursor: "next", limit: 50 }, { limit: 51 }],
  ["tag filter", TagQuery, { kind: "scam" }, { kind: "unknown" }],
  ["lookup", IdentifierInput, identifier, { type: "phone", value: " " }],
  [
    "report",
    ReportCreate,
    { identifier, tag_ids: ["1"], channel: "sms" },
    { identifier, tag_ids: ["1", "1"], channel: "sms" },
  ],
  [
    "credentials",
    SignIn,
    { phone, password: "synthetic" },
    { phone, password: "" },
  ],
  ["phone", Phone, { phone }, { phone: "" }],
  ["OTP", OtpVerify, { code }, { code: "12345" }],
  ["refresh", Refresh, { refresh_token: "synthetic" }, { refresh_token: "" }],
  [
    "appeal start",
    AppealStart,
    { identifier },
    { identifier: { type: "website", value: "example.test" } },
  ],
  [
    "appeal",
    AppealCreate,
    { identifier, code, reason: note },
    { identifier, code, reason: " " },
  ],
  ["merchant path", SlugPath, { slug }, { slug: "bad--slug" }],
  ["merchant", MerchantCreate, { slug, name: note }, { slug, name: " " }],
  ["merchant patch", MerchantUpdate, { description: "" }, {}],
  [
    "review",
    ReviewCreate,
    { rating: 5, tag_ids: ["2"] },
    { rating: 0, tag_ids: ["2"] },
  ],
  ["reply", ReviewReply, { text: note }, { text: " " }],
  ["claim", QueueClaimRequest, { kind: "report" }, { kind: "unknown" }],
  [
    "release",
    QueueReleaseRequest,
    { kind: "report", id: "1", claim_token },
    { kind: "report", id: 1, claim_token },
  ],
  ["note", Note, { note }, { note: "x".repeat(1001) }],
  [
    "decision",
    Decision,
    { note, decision: "accept", claim_token },
    { note, decision: "maybe", claim_token },
  ],
  ["role", ChangeRole, { role: "reporter" }, { role: "public" }],
  [
    "audit filters",
    AuditQuery,
    { actor_id: "1", action: "update" },
    { actor_id: "01" },
  ],
];
it.each(requests)(
  "%s accepts only the documented fields",
  (label, schema, valid, invalid) => {
    expect(schema.parse(valid), label).toStrictEqual(valid);
    expect(schema.safeParse(invalid).success).toBe(false);
    expect(schema.safeParse({ ...valid, unexpected: true }).success).toBe(
      false,
    );
  },
);

it("counts Unicode characters without rewriting the submitted text", () => {
  const value = "𝔸".repeat(512);
  expect(IdentifierInput.parse({ ...identifier, value }).value).toBe(value);
  for (const invalid of [value + "a", "a\n"]) {
    expect(
      IdentifierInput.safeParse({ ...identifier, value: invalid }).success,
    ).toBe(false);
  }
});

it("accepts UTC only and requires the database fields together", () => {
  expect(Timestamp.safeParse("2026-12-20T09:00:00.001+00:00").success).toBe(
    true,
  );
  expect(Timestamp.safeParse("2026-12-20T09:00:00+01:00").success).toBe(false);
  expect(
    Health.safeParse({
      status: "ok",
      database: "down",
      migration_version: null,
    }).success,
  ).toBe(true);
  expect(Health.safeParse({ status: "ok", database: "down" }).success).toBe(
    false,
  );
});

const links = { how_it_works: "/how-it-works" };
const lookup = { message: "Synthetic", appeal_available: false, links };
const history = {
  report_count: 3,
  tags: [],
  last_flagged_at: "2026-12-20T09:00:00Z",
};
it.each(["UNKNOWN", "PENDING_REVIEW", "UNDER_APPEAL"])(
  "%s never discloses history",
  (status) => {
    for (const [key, value] of Object.entries(history)) {
      expect(
        LookupResponse.safeParse({ ...lookup, status, [key]: value }).success,
      ).toBe(false);
    }
  },
);

it("requires HIGH_RISK history and rejects nested private fields or unsafe links", () => {
  const status = "HIGH_RISK";
  expect(LookupResponse.safeParse({ ...lookup, status }).success).toBe(false);
  const high = { ...lookup, status, ...history };
  const tag = {
    id: "1",
    kind: "scam",
    code: "payment_request",
    label: "Payment request",
  };
  expect(
    LookupResponse.safeParse({
      ...high,
      tags: [{ ...tag, normalized_value: "private" }],
    }).success,
  ).toBe(false);
  for (const invalid of [
    { ...links, normalized_value: "private" },
    { ...links, appeal: "//example.test" },
  ]) {
    expect(LookupResponse.safeParse({ ...high, links: invalid }).success).toBe(
      false,
    );
  }
});

it("keeps bearer sessions separate from browser summaries", () => {
  const user = { id: "1", role: "reporter", phone_verified: false };
  expect(User.safeParse(user).success).toBe(true);
  expect(Session.safeParse(user).success).toBe(false);
  expect(User.safeParse({ ...user, access_token: "synthetic" }).success).toBe(
    false,
  );
});

const validation = {
  code: "validation_error",
  message: "Check the field",
  request_id: "mock-request",
};
it("preserves only validation hints and whole seconds", () => {
  const details = { field: "value", reason: "invalid_phone" };
  expect(
    ApiError.fromResponse(422, { error: { ...validation, details } }),
  ).toMatchObject({ details });
  const limited = { error: { ...validation, code: "daily_limit" } };
  expect(ApiError.fromResponse(429, limited, "0")).toMatchObject({
    retryAfterSeconds: 0,
  });
  for (const delay of [null, "", "1.5", "-1", "60s", "9007199254740992"]) {
    const failure = ApiError.fromResponse(429, limited, delay);
    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({
      code: "daily_limit",
      status: 429,
      requestId: validation.request_id,
      retryAfterSeconds: undefined,
    });
  }
});

it("treats unknown codes, mismatched statuses and nested private details as generic failures", () => {
  for (const error of [
    { ...validation, code: "duplicate_report" },
    { ...validation, code: "unknown" },
    { ...validation, details: { field: "value", normalized_value: "private" } },
    { ...validation, details: { reason: phone } },
  ]) {
    const failure = ApiError.fromResponse(422, { error });
    expect(failure).not.toBeInstanceOf(ApiError);
    expect(failure.message).not.toContain(validation.message);
  }
});
it("rejects a raw phone even in a declared feed field", () => {
  const entry = { ...history, type: "phone", status: "HIGH_RISK" };
  expect(
    Flag.safeParse({ ...entry, masked_identifier: "+265 ******01" }).success,
  ).toBe(true);
  expect(Flag.safeParse({ ...entry, masked_identifier: phone }).success).toBe(
    false,
  );
});
