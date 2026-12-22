import { z } from "zod";
import { Role } from "./auth";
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
export const QueueReleaseRequest = QueueClaimRequest.extend({ id: Id });
export const QueueClaim = QueueReleaseRequest.extend({
  claim_expires_at: Timestamp,
  summary: z.string().min(1),
});
export const Note = z.strictObject({ note: textUpTo(1000).regex(/\S/) });
export const Decision = Note.extend({ decision: z.enum(["accept", "reject"]) });
export const ChangeRole = z.strictObject({ role: Role });
export const Analytics = z.strictObject({
  reports: z.int().nonnegative(),
  high_risk: z.int().nonnegative(),
  open_appeals: z.int().nonnegative(),
  merchants: z.int().nonnegative(),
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
