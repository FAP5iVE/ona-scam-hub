import { z } from "zod";
import { Id, page, textUpTo, Timestamp } from "./common";
import { OtpCode } from "./auth";
import { IdentifierInput, MaskedIdentifier } from "./identifier";

export const AppealStart = z.strictObject({
  identifier: IdentifierInput.extend({ type: z.literal("phone") }),
});
export const AppealCreate = AppealStart.extend({
  code: OtpCode,
  reason: textUpTo(1000).regex(/\S/),
});
export const Appeal = z.strictObject({
  id: Id,
  status: z.enum(["open", "accepted", "rejected", "withdrawn"]),
  masked_identifier: MaskedIdentifier,
  created_at: Timestamp,
});
export const AppealPage = page(Appeal);
