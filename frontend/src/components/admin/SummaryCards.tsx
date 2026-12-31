import { Card } from "@/components/ui/Feedback";
import type { Analytics } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";

export const measures = [
  "reports",
  "high_risk",
  "open_appeals",
  "merchants",
] as const;

export function SummaryCards({ summary }: { summary: Analytics }) {
  return (
    <Card>
      <dl className="grid gap-3 sm:grid-cols-2">
        {measures.map((measure) => (
          <div key={measure} className="border-b border-rule py-2">
            <dt className="text-secondary">{adminCopy[measure]}</dt>
            <dd className="text-section font-semibold">{summary[measure]}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
