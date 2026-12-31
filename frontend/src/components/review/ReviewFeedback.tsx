"use client";

import { Alert } from "@/components/ui/Feedback";
import { ApiError } from "@/lib/api/errors";
import { copy, lookup, publicCopy, reviewCopy } from "@/lib/copy";

export function ReviewFailure({
  failure,
  seconds,
  ref,
}: {
  failure: unknown;
  seconds: number;
  ref?: React.Ref<HTMLDivElement>;
}) {
  const api = failure instanceof ApiError ? failure : undefined;
  const message =
    api?.code === "duplicate_review"
      ? reviewCopy.duplicate
      : api?.code === "own_shop"
        ? reviewCopy.ownShop
        : api?.code === "conflict"
          ? reviewCopy.replyConflict
          : api?.code === "rate_limited"
            ? publicCopy.rate_limit
            : copy.error;
  const id =
    api && /^[\w-]{1,64}$/.test(api.requestId) ? api.requestId : undefined;
  return (
    <Alert error {...(id ? { requestId: id } : {})} {...(ref ? { ref } : {})}>
      <p>{message}</p>
      {seconds > 0 && <p>{lookup.retryIn(seconds)}</p>}
    </Alert>
  );
}
