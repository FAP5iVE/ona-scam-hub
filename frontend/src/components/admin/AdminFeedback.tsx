"use client";

import { type Ref, useEffect, useState } from "react";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { ApiError } from "@/lib/api/errors";
import { adminCopy, copy, lookup, publicCopy } from "@/lib/copy";

export function useAdminRetry(failure: unknown): number {
  const wait =
    failure instanceof ApiError ? (failure.retryAfterSeconds ?? 0) : 0;
  const [timer, setTimer] = useState<{ failure: unknown; seconds: number }>({
    failure: null,
    seconds: 0,
  });
  useEffect(() => {
    if (!wait) return;
    const deadline = Date.now() + wait * 1000;
    const handle = window.setInterval(() => {
      const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setTimer({ failure, seconds });
      if (!seconds) window.clearInterval(handle);
    }, 250);
    return () => window.clearInterval(handle);
  }, [failure, wait]);
  return timer.failure === failure ? timer.seconds : wait;
}

export function AdminError({
  failure,
  wait = 0,
  ref,
}: {
  failure: unknown;
  wait?: number;
  ref?: Ref<HTMLDivElement>;
}) {
  const code = failure instanceof ApiError ? failure.code : undefined;
  const requestId =
    failure instanceof ApiError && /^[\w-]{1,64}$/.test(failure.requestId)
      ? failure.requestId
      : undefined;
  const messages = {
    invalid_cursor: adminCopy.invalidCursor,
    forbidden: adminCopy.administratorOnly,
    conflict: adminCopy.roleConflict,
    not_found: adminCopy.missingAccount,
    validation_error: adminCopy.invalidRequest,
    rate_limited: publicCopy.rate_limit,
  };
  const message =
    code && Object.hasOwn(messages, code)
      ? messages[code as keyof typeof messages]
      : copy.error;
  return (
    <Alert
      error
      {...(ref ? { ref } : {})}
      {...(requestId ? { requestId } : {})}
    >
      <p>{message}</p>
      {wait > 0 && <p>{lookup.retryIn(wait)}</p>}
    </Alert>
  );
}

export function AdminWaiting() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const handle = window.setTimeout(() => setSlow(true), 4000);
    return () => window.clearTimeout(handle);
  }, []);
  return (
    <div className="grid gap-2" aria-busy="true">
      <Spinner />
      <Skeleton />
      {slow && <p role="status">{copy.cold}</p>}
    </div>
  );
}
