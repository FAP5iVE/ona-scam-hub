import { z } from "zod";
import { Role } from "./auth";
import { IdentifierType } from "./identifier";
import { ReportChannel } from "./report";
import { Id, page, PageQuery, textUpTo, Timestamp } from "./common";

export const QueueKind = z.enum([
  "report",
  "appeal",
  "merchant_verification",
  "review_comment",
]);
export const QueueClaimRequest = z.strictObject({ kind: QueueKind });
export const QueueCount = QueueClaimRequest.extend({
  available: z.int().nonnegative(),
});
export const QueueCounts = z.strictObject({ counts: z.array(QueueCount) });
export const ClaimToken = z
  .string()
  .regex(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  );
export const QueueReleaseRequest = QueueClaimRequest.extend({
  id: Id,
  claim_token: ClaimToken,
});
const identifier = {
  identifier_id: Id,
  identifier_type: IdentifierType,
  identifier_value: z.string(),
};
const merchant = { merchant_slug: z.string(), merchant_name: z.string() };
const tag_labels = z.array(z.string());
export const ClaimDetails = z.discriminatedUnion("kind", [
  z.strictObject({
    kind: z.literal("report"),
    ...identifier,
    channel: ReportChannel,
    tag_labels,
    description: z.string().nullable(),
    brand: z.string().nullable(),
    created_at: Timestamp,
  }),
  z.strictObject({
    kind: z.literal("appeal"),
    ...identifier,
    prior_status: z.enum([
      "UNKNOWN",
      "PENDING_REVIEW",
      "HIGH_RISK",
      "DELISTED",
    ]),
    reason: z.string(),
    created_at: Timestamp,
  }),
  z.strictObject({
    kind: z.literal("merchant_verification"),
    ...merchant,
    note: z.string(),
    submitted_at: Timestamp,
  }),
  z.strictObject({
    kind: z.literal("review_comment"),
    ...merchant,
    rating: z.int().min(1).max(5),
    tag_labels,
    comment: z.string(),
    created_at: Timestamp,
  }),
]);
export const QueueClaim = QueueReleaseRequest.extend({
  claim_expires_at: Timestamp,
  summary: z.string().min(1),
  details: ClaimDetails,
}).refine((claim) => claim.kind === claim.details.kind);
export const Note = z.strictObject({ note: textUpTo(1000).regex(/\S/) });
export const Decision = Note.extend({
  decision: z.enum(["accept", "reject"]),
  claim_token: ClaimToken,
});
export const ChangeRole = z.strictObject({ role: Role });
export const Analytics = z.strictObject({
  reports: z.int().nonnegative(),
  high_risk: z.int().nonnegative(),
  open_appeals: z.int().nonnegative(),
  merchants: z.int().nonnegative(),
  trend: z
    .array(
      z.strictObject({
        date: z.iso.date(),
        reports: z.int().nonnegative(),
        high_risk: z.int().nonnegative(),
      }),
    )
    .length(7),
});
export const AuditQuery = PageQuery.extend({
  action: z.string().optional(),
  target_type: z.string().optional(),
  actor_id: Id.optional(),
});
export const AuditEvent = z.strictObject({
  id: Id,
  actor_id: Id.nullable(),
  action: z.string().min(1),
  target_type: z.string().min(1),
  target_id: Id,
  occurred_at: Timestamp,
  request_id: z.string().min(1).nullable(),
});
export const AuditPage = page(AuditEvent);
