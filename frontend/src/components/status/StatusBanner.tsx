import Link from "next/link";
import { Icon } from "@/components/icons/Icon";
import type { LookupResponse } from "@/lib/api/types";
import { copy } from "@/lib/copy";
import { TagChip } from "./TagChip";

const tones = {
  UNKNOWN: "border-unknown-line bg-unknown-bg text-unknown",
  PENDING_REVIEW: "border-review-line bg-review-bg text-review",
  HIGH_RISK: "border-risk-line bg-risk-bg text-risk",
  UNDER_APPEAL: "border-appeal-line bg-appeal-bg text-appeal",
};

const icons = {
  UNKNOWN: "info",
  PENDING_REVIEW: "clock",
  HIGH_RISK: "warning",
  UNDER_APPEAL: "clock",
} as const;

const flaggedDate = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Africa/Blantyre",
});

export function StatusBanner({ lookup }: { lookup: LookupResponse }) {
  const { status, links } = lookup;
  return (
    <div className={`space-y-3 rounded-control border-2 p-4 ${tones[status]}`}>
      <p role="status" className="flex gap-2 text-lead font-semibold">
        <Icon name={icons[status]} />
        {lookup.message}
      </p>
      <p className="text-text">{copy.caution}</p>
      {lookup.status === "HIGH_RISK" && (
        <>
          {lookup.tags.length > 0 && (
            <ul className="flex flex-wrap gap-2">
              {lookup.tags.map((tag) => (
                <li key={tag.id}>
                  <TagChip tag={tag} />
                </li>
              ))}
            </ul>
          )}
          <p className="text-secondary">
            {copy.lastFlagged}{" "}
            <time dateTime={lookup.last_flagged_at}>
              {flaggedDate.format(new Date(lookup.last_flagged_at))}
            </time>
          </p>
        </>
      )}
      <div className="flex flex-wrap gap-x-4">
        <Link href={links.how_it_works}>{copy.howItWorks}</Link>
        {lookup.appeal_available && links.appeal === "/appeal" && (
          <Link href={links.appeal}>{copy.appeal}</Link>
        )}
      </div>
    </div>
  );
}
