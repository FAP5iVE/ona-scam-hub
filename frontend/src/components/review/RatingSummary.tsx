import type { Merchant } from "@/lib/api/types";
import { merchantPublicCopy } from "@/lib/copy";

const rating = new Intl.NumberFormat("en-MW", { maximumFractionDigits: 2 });

export function RatingSummary({
  summary,
}: {
  summary: Merchant["rating_summary"];
}) {
  if (summary.average_rating === null) return null;
  return (
    <div className="grid gap-1">
      <p className="text-lead font-semibold">
        {merchantPublicCopy.ratingValue(rating.format(summary.average_rating))}
      </p>
      <p>{merchantPublicCopy.ratingCount(summary.review_count)}</p>
    </div>
  );
}
