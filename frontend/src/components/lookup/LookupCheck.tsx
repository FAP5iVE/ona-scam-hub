"use client";

import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { IdentifierInput } from "@/lib/api/types";
import { LOOKUP_WAKE_MS, SECOND_MS } from "@/lib/constants";
import { copy, publicCopy } from "@/lib/copy";
import { secondsRemaining } from "@/lib/format";
import { LookupResponse } from "@/lib/schemas/identifier";
import { LookupForm } from "./LookupForm";
import { LookupResult } from "./LookupResult";

const pinnedLookup = LookupResponse.refine(
  (response) => response.message === publicCopy[response.status],
);

export function LookupCheck() {
  const nextIdentifier = useRef<IdentifierInput | null>(null);
  const checking = useRef(false);
  const [showResult, setShowResult] = useState(false);
  const [slow, setSlow] = useState(false);
  const [deadline, setDeadline] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const { data, error, isPending, mutate, reset } = useMutation({
    mutationFn: () => {
      const identifier = nextIdentifier.current;
      nextIdentifier.current = null;
      if (!identifier) throw new Error("Lookup form has no submission");
      return apiRequest("/lookup", pinnedLookup, {
        method: "POST",
        body: identifier,
      });
    },
    networkMode: "always",
    onError: (failure) => {
      const delay =
        failure instanceof ApiError ? failure.retryAfterSeconds : undefined;
      if (delay && Number.isSafeInteger(Date.now() + delay * SECOND_MS)) {
        setDeadline(Date.now() + delay * SECOND_MS);
        setRemaining(delay);
      }
    },
    onSettled: () => {
      checking.current = false;
    },
  });

  useEffect(() => {
    if (!isPending) return;
    const timeout = window.setTimeout(() => setSlow(true), LOOKUP_WAKE_MS);
    return () => window.clearTimeout(timeout);
  }, [isPending]);

  useEffect(() => {
    if (!deadline) return;
    const timer = window.setInterval(() => {
      const seconds = secondsRemaining(deadline, Date.now());
      setRemaining(seconds);
      if (seconds === 0) window.clearInterval(timer);
    }, SECOND_MS);
    return () => window.clearInterval(timer);
  }, [deadline]);

  const response = showResult ? data : undefined;
  return (
    <div className="grid gap-4">
      {!response && <p>{copy.caution}</p>}
      <LookupForm
        onEdit={() => {
          setShowResult(false);
          if (data) reset();
        }}
        pending={isPending}
        blocked={remaining > 0}
        onCheck={(identifier) => {
          if (checking.current || secondsRemaining(deadline, Date.now()) > 0)
            return;
          checking.current = true;
          setShowResult(true);
          setSlow(false);
          setDeadline(0);
          setRemaining(0);
          nextIdentifier.current = identifier;
          mutate();
        }}
      />
      <LookupResult
        response={response}
        error={error}
        pending={isPending}
        slow={slow}
        remaining={remaining}
      />
    </div>
  );
}
