import { z } from "zod";
import { Id, page, Tag, TagIds, textUpTo, Timestamp } from "./common";

const rating = z.int().min(1).max(5);
const comment = textUpTo(280).optional();
export const ReviewCreate = z.strictObject({
  rating,
  tag_ids: TagIds,
  comment,
});
export const ReviewReply = z.strictObject({ text: textUpTo(280).regex(/\S/) });
export const Review = z.strictObject({
  id: Id,
  rating,
  tags: z.array(Tag.extend({ kind: z.literal("review") })).min(1),
  created_at: Timestamp,
  comment,
  reply: ReviewReply.shape.text.optional(),
});
export const ReviewPage = page(Review);
