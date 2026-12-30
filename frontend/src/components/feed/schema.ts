import { z } from "zod";
import { FlagPage } from "@/lib/schemas/identifier";

export const FeedResponse = FlagPage.extend({
  next_cursor: z
    .string()
    .regex(/^[a-zA-Z0-9_-]+$/)
    .nullable(),
});
export type FeedPage = z.infer<typeof FeedResponse>;
