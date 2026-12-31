import type { z } from "zod";
import type * as auth from "../schemas/auth";
import type * as appeal from "../schemas/appeal";
import type * as common from "../schemas/common";
import type * as identifier from "../schemas/identifier";
import type * as merchant from "../schemas/merchant";
import type * as moderation from "../schemas/moderation";
import type * as report from "../schemas/report";
import type * as review from "../schemas/review";

export type Id = z.infer<typeof common.Id>;
export type IdPath = z.infer<typeof common.IdPath>;
export type Timestamp = z.infer<typeof common.Timestamp>;
export type Cursor = z.infer<typeof common.Cursor>;
export type PageQuery = z.infer<typeof common.PageQuery>;
export type Health = z.infer<typeof common.Health>;
export type Readiness = z.infer<typeof common.Readiness>;
export type Accepted = z.infer<typeof common.Accepted>;
export type Pending = z.infer<typeof common.Pending>;
export type Tag = z.infer<typeof common.Tag>;
export type TagKind = z.infer<typeof common.TagKind>;
export type TagQuery = z.infer<typeof common.TagQuery>;
export type TagList = z.infer<typeof common.TagList>;
export type Brand = z.infer<typeof common.Brand>;
export type BrandList = z.infer<typeof common.BrandList>;
export type ErrorCode = z.infer<typeof common.ErrorCode>;
export type ErrorEnvelope = z.infer<typeof common.ErrorEnvelope>;
export type ErrorDetails = z.infer<typeof common.ErrorDetails>;

export type IdentifierType = z.infer<typeof identifier.IdentifierType>;
export type IdentifierInput = z.infer<typeof identifier.IdentifierInput>;
export type PublicStatus = z.infer<typeof identifier.PublicStatus>;
export type LookupResponse = z.infer<typeof identifier.LookupResponse>;
export type Flag = z.infer<typeof identifier.Flag>;
export type FlagPage = z.infer<typeof identifier.FlagPage>;

export type ReportCreate = z.infer<typeof report.ReportCreate>;
export type ReportChannel = z.infer<typeof report.ReportChannel>;
export type Report = z.infer<typeof report.Report>;
export type ReportPage = z.infer<typeof report.ReportPage>;

export type Role = z.infer<typeof auth.Role>;
export type User = z.infer<typeof auth.User>;
export type Phone = z.infer<typeof auth.Phone>;
export type SignIn = z.infer<typeof auth.SignIn>;
export type OtpVerify = z.infer<typeof auth.OtpVerify>;
export type Refresh = z.infer<typeof auth.Refresh>;
export type Session = z.infer<typeof auth.Session>;

export type AppealStart = z.infer<typeof appeal.AppealStart>;
export type AppealCreate = z.infer<typeof appeal.AppealCreate>;
export type Appeal = z.infer<typeof appeal.Appeal>;
export type AppealPage = z.infer<typeof appeal.AppealPage>;

export type Slug = z.infer<typeof merchant.Slug>;
export type SlugPath = z.infer<typeof merchant.SlugPath>;
export type MerchantCreate = z.infer<typeof merchant.MerchantCreate>;
export type MerchantUpdate = z.infer<typeof merchant.MerchantUpdate>;
export type Merchant = z.infer<typeof merchant.Merchant>;
export type MerchantSelf = z.infer<typeof merchant.MerchantSelf>;

export type ReviewCreate = z.infer<typeof review.ReviewCreate>;
export type ReviewReply = z.infer<typeof review.ReviewReply>;
export type Review = z.infer<typeof review.Review>;
export type ReviewPage = z.infer<typeof review.ReviewPage>;

export type QueueKind = z.infer<typeof moderation.QueueKind>;
export type QueueCount = z.infer<typeof moderation.QueueCount>;
export type QueueCounts = z.infer<typeof moderation.QueueCounts>;
export type QueueClaimRequest = z.infer<typeof moderation.QueueClaimRequest>;
export type QueueReleaseRequest = z.infer<
  typeof moderation.QueueReleaseRequest
>;
export type QueueClaim = z.infer<typeof moderation.QueueClaim>;
export type Note = z.infer<typeof moderation.Note>;
export type Decision = z.infer<typeof moderation.Decision>;
export type ChangeRole = z.infer<typeof moderation.ChangeRole>;
export type Analytics = z.infer<typeof moderation.Analytics>;
export type AuditQuery = z.infer<typeof moderation.AuditQuery>;
export type AuditEvent = z.infer<typeof moderation.AuditEvent>;
export type AuditPage = z.infer<typeof moderation.AuditPage>;
