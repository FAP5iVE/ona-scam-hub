import { z } from "zod";
import { Id, page, TagIds, textUpTo, Timestamp } from "./common";
import { IdentifierInput, MaskedIdentifier } from "./identifier";

export const ReportChannel = z.enum([
  "mobile_money",
  "call",
  "sms",
  "social",
  "website",
  "other",
]);
export const ReportCreate = z.strictObject({
  identifier: IdentifierInput,
  tag_ids: TagIds,
  channel: ReportChannel,
  brand_id: Id.optional(),
  description: textUpTo(1000).optional(),
});
export const Report = z.strictObject({
  id: Id,
  status: z.enum(["open", "accepted", "rejected", "retracted", "superseded"]),
  masked_identifier: MaskedIdentifier,
  created_at: Timestamp,
});
export const ReportPage = page(Report);
