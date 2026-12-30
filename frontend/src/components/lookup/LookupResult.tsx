import { StatusBanner } from "@/components/status/StatusBanner";
import { Alert, Skeleton } from "@/components/ui/Feedback";
import { ApiError } from "@/lib/api/errors";
import type { LookupResponse } from "@/lib/api/types";
import { copy, lookup, publicCopy } from "@/lib/copy";

export function LookupResult({
  response,
  error,
  pending,
  slow,
  remaining,
}: {
  response: LookupResponse | undefined;
  error: Error | null;
  pending: boolean;
  slow: boolean;
  remaining: number;
}) {
  if (pending)
    return (
      <div className="grid gap-3">
        <Skeleton />
        {slow && <Alert>{copy.cold}</Alert>}
      </div>
    );
  if (response) return <StatusBanner lookup={response} />;
  if (!error) return null;

  const isLimited = error instanceof ApiError && error.code === "rate_limited";
  const requestId =
    error instanceof ApiError && /^[a-zA-Z0-9_-]{1,80}$/.test(error.requestId)
      ? error.requestId
      : undefined;
  return (
    <Alert error {...(requestId ? { requestId } : {})}>
      {isLimited ? publicCopy.rate_limit : copy.error}
      {remaining > 0 && <p aria-live="off">{lookup.retryIn(remaining)}</p>}
    </Alert>
  );
}
