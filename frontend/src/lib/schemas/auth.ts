import { z } from "zod";
import { Id } from "./common";

export const Role = z.enum(["reporter", "merchant", "moderator", "admin"]);
export const User = z.strictObject({
  id: Id,
  role: Role,
  phone_verified: z.boolean(),
});
export const Phone = z.strictObject({ phone: z.string().min(1) });
export const SignIn = Phone.extend({ password: z.string().min(1) });
export const OtpCode = z.string().regex(/^[0-9]{6}$/);
export const OtpVerify = z.strictObject({ code: OtpCode });
export const Refresh = z.strictObject({ refresh_token: z.string().min(1) });

// Only the trusted server consumes this shape. Browser session responses use User.
export const Session = Refresh.extend({
  user: User,
  access_token: z.string().min(1),
  token_type: z.literal("bearer"),
});
