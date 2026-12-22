import { ErrorEnvelope, errorStatus } from "../schemas/common";
import type {
  ErrorCode,
  ErrorDetails,
  ErrorEnvelope as Envelope,
} from "./types";

export class ApiError extends Error {
  readonly code: ErrorCode;
  readonly requestId: string;
  readonly details: ErrorDetails | undefined;

  private constructor(
    readonly status: number,
    error: Envelope["error"],
    readonly retryAfterSeconds: number | undefined,
  ) {
    super(error.message);
    this.name = "ApiError";
    this.code = error.code;
    this.requestId = error.request_id;
    this.details = error.details;
  }

  /** Malformed responses cannot supply user-visible text or trigger a retry. */
  static fromResponse(
    status: number,
    body: unknown,
    retryAfter?: string | null,
  ): Error {
    const parsed = ErrorEnvelope.safeParse(body);
    if (!parsed.success || errorStatus[parsed.data.error.code] !== status) {
      return new Error("Unexpected API response");
    }
    let delay: number | undefined;
    if (status === 429) {
      if (
        !retryAfter ||
        !/^[0-9]+$/.test(retryAfter) ||
        !Number.isSafeInteger(Number(retryAfter))
      ) {
        return new Error("Unexpected API response");
      }
      delay = Number(retryAfter);
    }
    return new ApiError(status, parsed.data.error, delay);
  }
}
