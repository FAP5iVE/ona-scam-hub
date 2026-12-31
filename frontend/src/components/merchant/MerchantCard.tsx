import { RatingSummary } from "@/components/review/RatingSummary";
import { Card } from "@/components/ui/Feedback";
import type { Merchant } from "@/lib/api/types";
import { BadgeLabel, MerchantPhoneStatus } from "./MerchantStatus";
import { CopyProfileLink } from "./CopyProfileLink";

export function MerchantCard({ profile }: { profile: Merchant }) {
  return (
    <div className="grid min-w-0 gap-4">
      <Card>
        <div className="grid gap-3">
          <h1 className="wrap-anywhere">{profile.name}</h1>
          <BadgeLabel badge={profile.badge} />
          <RatingSummary summary={profile.rating_summary} />
          {profile.description && (
            <p className="wrap-anywhere">{profile.description}</p>
          )}
        </div>
      </Card>
      {profile.phone_status && (
        <MerchantPhoneStatus status={profile.phone_status} />
      )}
      <CopyProfileLink slug={profile.slug} />
    </div>
  );
}
