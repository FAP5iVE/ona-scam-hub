import { Icon } from "@/components/icons/Icon";
import { Badge } from "@/components/ui/Feedback";
import type { Merchant, PublicStatus } from "@/lib/api/types";
import { copy, merchantCopy, publicCopy } from "@/lib/copy";

const statusTones = {
  UNKNOWN: "border-unknown-line bg-unknown-bg text-unknown",
  PENDING_REVIEW: "border-review-line bg-review-bg text-review",
  HIGH_RISK: "border-risk-line bg-risk-bg text-risk",
  UNDER_APPEAL: "border-appeal-line bg-appeal-bg text-appeal",
};
const statusIcons = {
  UNKNOWN: "info",
  PENDING_REVIEW: "clock",
  HIGH_RISK: "warning",
  UNDER_APPEAL: "clock",
} as const;

export function MerchantPhoneStatus({ status }: { status: PublicStatus }) {
  return (
    <div
      className={`grid gap-2 rounded-control border-2 p-3 ${statusTones[status]}`}
    >
      <h2 className="text-body">{merchantCopy.phoneStatus}</h2>
      <p className="flex gap-2 font-semibold">
        <Icon name={statusIcons[status]} />
        {publicCopy[status]}
      </p>
      <p className="text-text">{copy.caution}</p>
    </div>
  );
}

export function BadgeLabel({ badge }: { badge: Merchant["badge"] }) {
  return (
    <div className="grid justify-items-start gap-1">
      <Badge verified={badge !== "none"}>{merchantCopy.badge[badge]}</Badge>
      <p className="text-secondary">{merchantCopy.badgeCaution}</p>
    </div>
  );
}
