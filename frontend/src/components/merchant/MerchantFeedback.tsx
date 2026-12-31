"use client";

import { useEffect, useRef, useState } from "react";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { ApiError } from "@/lib/api/errors";
import { authCopy, copy, lookup, merchantCopy, publicCopy } from "@/lib/copy";

export function MerchantWaiting() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), 4000);
    return () => window.clearTimeout(timer);
  }, []);
  return (
    <div className="grid gap-2" aria-busy="true">
      <Spinner />
      <Skeleton />
      {slow && <p role="status">{copy.cold}</p>}
    </div>
  );
}

export function merchantErrorMessage(failure: unknown, conflict: string) {
  if (!(failure instanceof ApiError)) return copy.error;
  const messages = {
    slug_taken: merchantCopy.slugTaken,
    conflict,
    unverified_phone: merchantCopy.accountPhone,
    not_found: merchantCopy.missing,
    otp_wrong: authCopy.otp_wrong,
    otp_expired: authCopy.otp_expired,
    otp_locked: authCopy.otp_locked,
    rate_limited: publicCopy.rate_limit,
    verification_pending: merchantCopy.verificationPending,
  };
  return Object.hasOwn(messages, failure.code)
    ? messages[failure.code as keyof typeof messages]
    : copy.error;
}

export function MerchantFailure({
  failure,
  conflict = merchantCopy.profileConflict,
  seconds = 0,
  ref,
}: {
  failure: unknown;
  conflict?: string;
  seconds?: number;
  ref?: React.Ref<HTMLDivElement>;
}) {
  const id =
    failure instanceof ApiError && /^[\w-]{1,64}$/.test(failure.requestId)
      ? failure.requestId
      : undefined;
  return (
    <Alert error {...(ref ? { ref } : {})} {...(id ? { requestId: id } : {})}>
      <p>{merchantErrorMessage(failure, conflict)}</p>
      {seconds > 0 && <p>{lookup.retryIn(seconds)}</p>}
    </Alert>
  );
}

export function useMerchantRequest() {
  const running = useRef<AbortController | null>(null);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  const [deadline, setDeadline] = useState(0);
  const [seconds, setSeconds] = useState(0);
  useEffect(() => () => running.current?.abort(), []);
  useEffect(() => {
    if (!deadline) return;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setSeconds(remaining);
      if (!remaining) window.clearInterval(timer);
    }, 250);
    return () => window.clearInterval(timer);
  }, [deadline]);

  function cooldown(wait: number) {
    setSeconds(wait);
    setDeadline(Date.now() + wait * 1000);
  }

  async function run<T>(
    submit: (signal: AbortSignal) => Promise<T>,
    success: (value: T) => void,
  ) {
    if (running.current || seconds) return;
    const controller = new AbortController();
    running.current = controller;
    setPending(true);
    setFailure(null);
    try {
      const value = await submit(controller.signal);
      if (!controller.signal.aborted) success(value);
    } catch (error) {
      if (!controller.signal.aborted) {
        setFailure(error);
        if (error instanceof ApiError && error.retryAfterSeconds !== undefined)
          cooldown(error.retryAfterSeconds);
      }
    } finally {
      if (!controller.signal.aborted) {
        running.current = null;
        setPending(false);
      }
    }
  }

  return {
    run,
    pending,
    failure,
    seconds,
    clearFailure: () => setFailure(null),
    cooldown,
  };
}
