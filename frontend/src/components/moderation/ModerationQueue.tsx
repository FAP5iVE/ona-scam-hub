"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { z } from "zod";
import { Button } from "@/components/ui/Actions";
import { Alert, Skeleton } from "@/components/ui/Feedback";
import { FormField, Select } from "@/components/ui/Fields";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { Decision, QueueClaim, QueueKind } from "@/lib/api/types";
import { copy, moderationCopy, pages, publicCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import {
  QueueClaim as ClaimSchema,
  QueueCounts,
  QueueKind as KindSchema,
} from "@/lib/schemas/moderation";
import { ClaimPanel } from "./ClaimPanel";

const decisionPaths: Record<QueueKind, string> = {
  report: "/mod/reports/",
  appeal: "/mod/appeals/",
  merchant_verification: "/mod/merchant-verifications/",
  review_comment: "/mod/reviews/",
};

export function ModerationQueue() {
  const cache = useQueryClient();
  const [kind, setKind] = useState<QueueKind>("report");
  const [claim, setClaim] = useState<QueueClaim>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [failure, setFailure] = useState("");
  const [sessionEnded, setSessionEnded] = useState(false);
  const alive = useRef(true);
  const error = useRef<HTMLDivElement>(null);
  const noticeRef = useRef<HTMLDivElement>(null);

  const counts = useQuery({
    queryKey: queryKeys.moderationCounts,
    queryFn: ({ signal }) =>
      apiRequest("/mod/queue/counts", QueueCounts, { signal }),
    enabled: !sessionEnded,
    refetchInterval: 10_000,
    gcTime: 10_000,
  });
  useEffect(() => {
    alive.current = true;
    const end = () => {
      alive.current = false;
      setSessionEnded(true);
      setClaim(undefined);
      setNotice("");
      setFailure("");
    };
    window.addEventListener(sessionEndedEvent, end);
    return () => {
      alive.current = false;
      window.removeEventListener(sessionEndedEvent, end);
    };
  }, []);
  useEffect(() => {
    if (!claim) return;
    const timer = window.setTimeout(
      () => {
        setClaim(undefined);
        setFailure(moderationCopy.expired);
        void cache.invalidateQueries({ queryKey: queryKeys.moderationCounts });
      },
      Math.max(0, Date.parse(claim.claim_expires_at) - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [claim, cache]);
  useEffect(() => {
    if (failure) error.current?.focus();
  }, [failure]);

  useEffect(() => {
    if (notice) noticeRef.current?.focus();
  }, [notice]);

  function handleFailure(problem: unknown) {
    if (problem instanceof ApiError && problem.code === "claim_conflict") {
      setClaim(undefined);
      setFailure(moderationCopy.conflict);
    } else {
      setFailure(
        problem instanceof ApiError && problem.code === "rate_limited"
          ? publicCopy.rate_limit
          : copy.error,
      );
    }
  }

  async function claimNext() {
    if (busy || claim) return;
    setBusy(true);
    setFailure("");
    setNotice("");
    try {
      const next = await apiRequest(
        "/mod/queue/claim",
        ClaimSchema.or(z.undefined()),
        {
          method: "POST",
          body: { kind },
        },
      );
      if (!alive.current) return;
      if (!next) setNotice(moderationCopy.empty);
      else if (next.kind !== kind) throw new Error("Unexpected queue kind");
      else if (Date.parse(next.claim_expires_at) <= Date.now())
        setFailure(moderationCopy.expired);
      else setClaim(next);
    } catch (problem) {
      if (alive.current) handleFailure(problem);
    } finally {
      if (alive.current) {
        setBusy(false);
        void cache.invalidateQueries({ queryKey: queryKeys.moderationCounts });
      }
    }
  }

  async function finish(decision?: Decision) {
    if (!claim || busy) return;
    const current = claim;
    if (Date.parse(current.claim_expires_at) <= Date.now()) {
      setClaim(undefined);
      setFailure(moderationCopy.expired);
      return;
    }
    setBusy(true);
    setFailure("");
    setNotice("");
    try {
      await apiRequest(
        decision
          ? decisionPaths[current.kind] + current.id + "/decision"
          : "/mod/queue/release",
        z.undefined(),
        {
          method: "POST",
          body: decision ?? {
            kind: current.kind,
            id: current.id,
            claim_token: current.claim_token,
          },
        },
      );
      if (!alive.current) return;
      setClaim(undefined);
      setNotice(decision ? moderationCopy.saved : moderationCopy.released);
    } catch (problem) {
      if (alive.current) handleFailure(problem);
    } finally {
      if (alive.current) {
        setBusy(false);
        void cache.invalidateQueries({ queryKey: queryKeys.moderationCounts });
      }
    }
  }

  if (sessionEnded) return null;
  return (
    <section className="grid gap-4">
      <h2>{moderationCopy.counts}</h2>
      {counts.isPending && (
        <>
          <p role="status">{moderationCopy.loading}</p>
          <Skeleton />
        </>
      )}
      {counts.isError && (
        <>
          <Alert error>{copy.error}</Alert>
          <Button onClick={() => void counts.refetch()}>{pages.retry}</Button>
        </>
      )}
      {counts.data && (
        <ul className="divide-y divide-rule border-y border-rule">
          {counts.data.counts.map((count) => (
            <li key={count.kind} className="flex justify-between gap-2 py-2">
              <span>{moderationCopy.kinds[count.kind]}</span>
              <span className="font-semibold">{count.available}</span>
            </li>
          ))}
        </ul>
      )}
      {failure && (
        <Alert error ref={error}>
          {failure}
        </Alert>
      )}
      {notice && <Alert ref={noticeRef}>{notice}</Alert>}
      {claim ? (
        <ClaimPanel
          key={claim.claim_token}
          claim={claim}
          busy={busy}
          onDecision={(decision) => void finish(decision)}
          onRelease={() => void finish()}
        />
      ) : (
        <>
          <FormField id="queue-kind" label={moderationCopy.choose}>
            {(attributes) => (
              <Select
                {...attributes}
                value={kind}
                disabled={busy}
                onChange={(event) =>
                  setKind(KindSchema.parse(event.target.value))
                }
              >
                {KindSchema.options.map((option) => (
                  <option key={option} value={option}>
                    {moderationCopy.kinds[option]}
                  </option>
                ))}
              </Select>
            )}
          </FormField>
          <Button pending={busy} onClick={() => void claimNext()}>
            {moderationCopy.claim}
          </Button>
        </>
      )}
    </section>
  );
}
