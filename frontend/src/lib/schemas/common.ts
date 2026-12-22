import { z } from "zod";

export const Id = z
  .string()
  .max(19)
  .regex(/^[1-9][0-9]*$/)
  .refine((id) => id.length < 19 || id <= "9223372036854775807");
export const IdPath = z.strictObject({ id: Id });
export const Timestamp = z.iso
  .datetime({ offset: true })
  .regex(/:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)$/);
export const Cursor = z.string().min(1);
export const PageQuery = z.strictObject({
  cursor: Cursor.optional(),
  limit: z.int().min(1).max(50).optional(),
});

export function page<T extends z.ZodType>(entry: T) {
  return z.strictObject({
    items: z.array(entry),
    next_cursor: Cursor.nullable(),
  });
}

// OpenAPI counts Unicode code points, while String.length counts UTF-16 units.
export function textUpTo(limit: number) {
  return z.string().refine((value) => Array.from(value).length <= limit);
}

const HealthStartup = z.strictObject({ status: z.literal("ok") });
export const Health = z.union([
  HealthStartup,
  HealthStartup.extend({
    database: z.enum(["up", "down"]),
    migration_version: z.int().positive().nullable(),
  }),
]);
export const Readiness = z.strictObject({ status: z.literal("ready") });
export const Accepted = z.strictObject({ status: z.literal("accepted") });
export const Pending = z.strictObject({ status: z.literal("pending") });

export const TagKind = z.enum(["scam", "review"]);
export const TagQuery = z.strictObject({ kind: TagKind.optional() });
export const Tag = z.strictObject({
  id: Id,
  kind: TagKind,
  code: z.string().min(1),
  label: z.string().min(1),
});
export const TagIds = z
  .array(Id)
  .min(1)
  .refine((ids) => new Set(ids).size === ids.length);
export const TagList = z.strictObject({ items: z.array(Tag) });
export const Brand = z.strictObject({ id: Id, name: z.string().min(1) });
export const BrandList = z.strictObject({ items: z.array(Brand) });

export const errorStatus = {
  invalid_cursor: 400,
  auth_invalid: 401,
  invalid_credentials: 401,
  token_invalid: 401,
  forbidden: 403,
  unverified_phone: 403,
  self_report: 403,
  own_shop: 403,
  not_found: 404,
  not_listed: 404,
  conflict: 409,
  duplicate_phone: 409,
  duplicate_report: 409,
  slug_taken: 409,
  duplicate_review: 409,
  claim_conflict: 409,
  appeal_open: 409,
  verification_pending: 409,
  appeal_cooldown: 409,
  validation_error: 422,
  otp_wrong: 422,
  otp_expired: 422,
  otp_locked: 422,
  rate_limited: 429,
  daily_limit: 429,
  internal_error: 500,
  unavailable: 503,
} as const;
export const ErrorCode = z.enum(
  Object.keys(errorStatus) as (keyof typeof errorStatus)[],
);
const hint = z.string().regex(/^[a-z][a-z0-9_]{0,63}$/);
export const ErrorDetails = z.strictObject({
  field: hint.optional(),
  reason: hint.optional(),
});
export const ErrorEnvelope = z.strictObject({
  error: z.strictObject({
    code: ErrorCode,
    message: z.string().min(1),
    request_id: z.string().min(1),
    details: ErrorDetails.optional(),
  }),
});
