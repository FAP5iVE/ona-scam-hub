"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { MerchantSelf as Profile } from "@/lib/api/types";
import { merchantCopy, pages } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { MerchantSelf } from "@/lib/schemas/merchant";
import { MerchantFailure, MerchantWaiting } from "./MerchantFeedback";
import { MerchantPhoneForm } from "./MerchantPhoneForm";
import { BadgeLabel, MerchantPhoneStatus } from "./MerchantStatus";
import { ProfileForm } from "./ProfileForm";
import { VerificationForm } from "./VerificationForm";

type View = "onboard" | "dashboard" | "verification";

const links = {
  onboard: "/merchant/onboard",
  dashboard: "/merchant/dashboard",
  verification: "/merchant/verification",
} as const;

export function MerchantWorkspace({ view }: { view: View }) {
  const [ended, setEnded] = useState(false);
  useEffect(() => {
    const stop = () => setEnded(true);
    window.addEventListener(sessionEndedEvent, stop);
    return () => window.removeEventListener(sessionEndedEvent, stop);
  }, []);
  if (ended)
    return (
      <Link href={"/login?returnTo=" + encodeURIComponent(links[view])}>
        {pages.login.title}
      </Link>
    );
  return <MerchantView view={view} />;
}

function MerchantView({ view }: { view: View }) {
  const client = useQueryClient();
  const [cooldown, setCooldown] = useState<{ error: unknown; seconds: number }>(
    { error: null, seconds: 0 },
  );
  const heading = useRef<HTMLHeadingElement>(null);
  const stepTransition = useRef(false);
  const query = useQuery({
    queryKey: queryKeys.merchantsMine,
    queryFn: async ({ signal }) => {
      try {
        return await apiRequest("/merchants/me", MerchantSelf, { signal });
      } catch (error) {
        if (error instanceof ApiError && error.code === "not_found")
          return null;
        throw error;
      }
    },
    gcTime: 0,
    staleTime: 0,
  });
  const profile = query.data;
  const rateSeconds =
    query.error instanceof ApiError ? (query.error.retryAfterSeconds ?? 0) : 0;
  useEffect(() => {
    if (!rateSeconds) return;
    const deadline = Date.now() + rateSeconds * 1000;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setCooldown({ error: query.error, seconds: remaining });
      if (!remaining) window.clearInterval(timer);
    }, 250);
    return () => window.clearInterval(timer);
  }, [query.error, rateSeconds]);
  useEffect(() => {
    if (stepTransition.current) {
      heading.current?.focus();
      stepTransition.current = false;
    }
  }, [profile?.badge, profile?.slug, profile?.verification_status]);

  function update(next: Profile) {
    if (view === "onboard" || view === "verification")
      stepTransition.current = true;
    client.setQueryData(queryKeys.merchantsMine, next);
  }
  if (query.isPending) return <MerchantWaiting />;
  if (query.isError || profile === undefined) {
    const wait =
      cooldown.error === query.error ? cooldown.seconds : rateSeconds;
    return (
      <div className="grid gap-3">
        <MerchantFailure failure={query.error} seconds={wait} />
        <Button disabled={wait > 0} onClick={() => void query.refetch()}>
          {merchantCopy.retry}
        </Button>
      </div>
    );
  }
  if (profile === null) {
    if (view !== "onboard")
      return (
        <div className="grid gap-3">
          <p>{merchantCopy.noProfile}</p>
          <Link href={links.onboard}>{merchantCopy.onboard}</Link>
        </div>
      );
    return (
      <section className="grid gap-3">
        <h2 ref={heading} tabIndex={-1}>
          {merchantCopy.stepProfile}
        </h2>
        <ProfileForm onSaved={update} />
      </section>
    );
  }

  if (view === "dashboard") {
    return (
      <div className="grid gap-4">
        <BadgeLabel badge={profile.badge} />
        {profile.phone_status && (
          <MerchantPhoneStatus status={profile.phone_status} />
        )}
        <Link href={"/m/" + profile.slug}>{merchantCopy.publicPage}</Link>
        <Link href={links.verification}>
          {profile.badge === "none"
            ? merchantCopy.verifyBusinessPhone
            : merchantCopy.reviewLink}
        </Link>
        <section className="grid gap-3 border-t border-border pt-4">
          <h2>{merchantCopy.profile}</h2>
          <ProfileForm profile={profile} onSaved={update} />
        </section>
      </div>
    );
  }

  if (profile.badge === "none") {
    return (
      <section className="grid gap-3">
        <h2 ref={heading} tabIndex={-1}>
          {view === "onboard"
            ? merchantCopy.stepPhone
            : merchantCopy.verifyBusinessPhone}
        </h2>
        <MerchantPhoneForm onVerified={update} />
        <Link href={links.dashboard}>{merchantCopy.dashboard}</Link>
      </section>
    );
  }
  const verified = profile.verification_status === "accepted";
  const submitted = profile.verification_status === "pending";
  return (
    <section className="grid gap-3">
      <h2 ref={heading} tabIndex={-1}>
        {view === "onboard"
          ? merchantCopy.stepVerification
          : merchantCopy.verification}
      </h2>
      <BadgeLabel badge={profile.badge} />
      {profile.phone_status && (
        <MerchantPhoneStatus status={profile.phone_status} />
      )}
      {verified ? (
        <Alert>{merchantCopy.verificationAccepted}</Alert>
      ) : submitted ? (
        <Alert>{merchantCopy.verificationPending}</Alert>
      ) : (
        <>
          {profile.verification_status === "rejected" && (
            <Alert error>{merchantCopy.verificationRejected}</Alert>
          )}
          <VerificationForm
            onSubmitted={() => {
              update({ ...profile, verification_status: "pending" });
            }}
          />
          {view === "onboard" && (
            <Link href={links.dashboard}>{merchantCopy.skipVerification}</Link>
          )}
        </>
      )}
      {(verified || submitted || view === "verification") && (
        <Link href={links.dashboard}>{merchantCopy.dashboard}</Link>
      )}
    </section>
  );
}
