import { Alert } from "@/components/ui/Feedback";
import { copy, publicCopy } from "@/lib/copy";

export function FeedError({
  code,
  requestId,
}: {
  code?: string | undefined;
  requestId?: string | undefined;
}) {
  const reference =
    requestId && /^[\w-]{1,64}$/.test(requestId) ? requestId : undefined;
  return (
    <Alert error {...(reference ? { requestId: reference } : {})}>
      {code === "rate_limited" ? publicCopy.rate_limit : copy.error}
    </Alert>
  );
}
